#!/usr/bin/env python3
"""
WingBound — Procedural SFX & Ambience Draft Synthesizer (T-014, T-033)

Generates original, license-clean WAV drafts using pure Python standard-library
DSP synthesis (no external samples, no downloads, no third-party dependencies).
Deterministic seeds ensure bit-for-bit reproducible output.

Usage:
    python art/audio/synthesize_sfx.py

Output:
    - 12 short SFX drafts: mono 44.1 kHz 16-bit PCM WAV, peak -1.5 dBFS (< 3.0 s)
    - 3 seamless quiet ambience loops: mono 22.05 kHz 16-bit PCM WAV, 22.0 s,
      peak -12.0 dBFS, under 1 MB (970,244 B), equal-power overlap-add wrapped
"""

from __future__ import annotations

import math
import os
import random
import struct
import wave
from typing import Callable, List, Tuple

SAMPLE_RATE = 44100
AMBIENCE_SAMPLE_RATE = 22050
AMBIENCE_DURATION_S = 22.0
AMBIENCE_XFADE_S = 2.5
TARGET_PEAK_DBFS = -1.5
TARGET_PEAK_LINEAR = 10.0 ** (TARGET_PEAK_DBFS / 20.0)
AMBIENCE_PEAK_DBFS = -12.0
AMBIENCE_PEAK_LINEAR = 10.0 ** (AMBIENCE_PEAK_DBFS / 20.0)
MAX_DURATION_S = 3.0
MAX_LOOP_BYTES = 1_000_000
TWO_PI = 2.0 * math.pi


# ---------------------------------------------------------------------------
# Core DSP utilities
# ---------------------------------------------------------------------------

def clamp(x: float, lo: float = -1.0, hi: float = 1.0) -> float:
    return lo if x < lo else (hi if x > hi else x)


def soft_clip(x: float, drive: float = 1.0) -> float:
    if drive <= 0.0:
        return x
    return math.tanh(x * drive) / math.tanh(drive)


def exp_decay(t: float, tau: float) -> float:
    if t < 0.0 or tau <= 0.0:
        return 0.0
    return math.exp(-t / tau)


def ad_env(t: float, attack: float, decay: float) -> float:
    if t < 0.0:
        return 0.0
    if attack > 0.0 and t < attack:
        return t / attack
    return math.exp(-(t - attack) / max(decay, 1e-6))


def dc_block(samples: List[float], cutoff_hz: float = 20.0, sr: int = SAMPLE_RATE) -> List[float]:
    """First-order high-pass filter to remove DC offset."""
    r = math.exp(-TWO_PI * cutoff_hz / sr)
    out = [0.0] * len(samples)
    prev_x = 0.0
    prev_y = 0.0
    for i, x in enumerate(samples):
        y = x - prev_x + r * prev_y
        out[i] = y
        prev_x = x
        prev_y = y
    return out


def apply_edge_fades(samples: List[float], fade_in_ms: float = 2.0, fade_out_ms: float = 15.0) -> List[float]:
    """Apply smooth raised-cosine fades at start and end to prevent clicks."""
    n = len(samples)
    out = list(samples)
    fi = min(n, int(SAMPLE_RATE * fade_in_ms / 1000.0))
    fo = min(n, int(SAMPLE_RATE * fade_out_ms / 1000.0))
    for i in range(fi):
        g = 0.5 * (1.0 - math.cos(math.pi * i / max(fi, 1)))
        out[i] *= g
    for i in range(fo):
        idx = n - 1 - i
        g = 0.5 * (1.0 - math.cos(math.pi * i / max(fo, 1)))
        out[idx] *= g
    return out


def biquad_filter(
    samples: List[float],
    mode: str,
    freq_fn: Callable[[float], float],
    q: float = 0.707,
    sr: int = SAMPLE_RATE,
) -> List[float]:
    """Time-varying biquad filter ('lp', 'hp', 'bp'). Updates coefficients every 16 samples."""
    n = len(samples)
    out = [0.0] * n
    x1 = x2 = y1 = y2 = 0.0
    b0 = b1 = b2 = a1 = a2 = 0.0

    for i, x0 in enumerate(samples):
        if i % 16 == 0:
            t = i / sr
            f = clamp(freq_fn(t), 25.0, sr * 0.45)
            w0 = TWO_PI * f / sr
            cw = math.cos(w0)
            sw = math.sin(w0)
            alpha = sw / (2.0 * max(q, 0.1))

            if mode == "lp":
                nb0 = (1.0 - cw) * 0.5
                nb1 = 1.0 - cw
                nb2 = (1.0 - cw) * 0.5
            elif mode == "hp":
                nb0 = (1.0 + cw) * 0.5
                nb1 = -(1.0 + cw)
                nb2 = (1.0 + cw) * 0.5
            elif mode == "bp":
                nb0 = alpha
                nb1 = 0.0
                nb2 = -alpha
            else:
                raise ValueError(f"Unknown filter mode: {mode}")

            a0 = 1.0 + alpha
            na1 = -2.0 * cw
            na2 = 1.0 - alpha

            inv_a0 = 1.0 / a0
            b0 = nb0 * inv_a0
            b1 = nb1 * inv_a0
            b2 = nb2 * inv_a0
            a1 = na1 * inv_a0
            a2 = na2 * inv_a0

        y0 = b0 * x0 + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
        out[i] = y0
        x2, x1 = x1, x0
        y2, y1 = y1, y0

    return out


def white_noise(n: int, seed: int) -> List[float]:
    rng = random.Random(seed)
    return [rng.uniform(-1.0, 1.0) for _ in range(n)]


def pink_noise(n: int, seed: int) -> List[float]:
    """Paul Kellet's pink-noise approximation from deterministic white noise."""
    rng = random.Random(seed)
    b0 = b1 = b2 = b3 = b4 = b5 = b6 = 0.0
    out = [0.0] * n
    for i in range(n):
        w = rng.uniform(-1.0, 1.0)
        b0 = 0.99886 * b0 + w * 0.0555179
        b1 = 0.99332 * b1 + w * 0.0750759
        b2 = 0.96900 * b2 + w * 0.1538520
        b3 = 0.86650 * b3 + w * 0.3104856
        b4 = 0.55000 * b4 + w * 0.5329522
        b5 = -0.7616 * b5 - w * 0.0168980
        pink = b0 + b1 + b2 + b3 + b4 + b5 + b6 + w * 0.5362
        b6 = w * 0.115926
        out[i] = pink * 0.18
    return out


def normalize_peak(samples: List[float], target_linear: float = TARGET_PEAK_LINEAR) -> List[float]:
    peak = max((abs(s) for s in samples), default=0.0)
    if peak < 1e-9:
        return list(samples)
    scale = target_linear / peak
    return [s * scale for s in samples]


def finalize(samples: List[float], fade_in_ms: float = 2.0, fade_out_ms: float = 18.0) -> List[float]:
    s = dc_block(samples)
    s = apply_edge_fades(s, fade_in_ms=fade_in_ms, fade_out_ms=fade_out_ms)
    s = normalize_peak(s, TARGET_PEAK_LINEAR)
    return s


# ---------------------------------------------------------------------------
# 10 WingBound SFX Generators
# ---------------------------------------------------------------------------

def synth_parry() -> List[float]:
    """Sharp steel-on-steel transient + bright resonant metallic chime (~0.58 s)."""
    dur = 0.58
    n = int(SAMPLE_RATE * dur)
    noise = biquad_filter(white_noise(n, 101), "hp", lambda t: 2800.0, q=0.9)

    # Tuned musical chime partials (D6, A6, D7, F#7) + crisp metallic inharmonics
    chime_partials = [
        (1174.66, 0.55, 0.24),
        (1760.00, 0.45, 0.20),
        (2349.32, 0.38, 0.16),
        (2959.96, 0.24, 0.12),
        (1174.66 * 1.004, 0.22, 0.22),  # gentle shimmer beat
        (1760.00 * 0.997, 0.18, 0.19),
    ]
    metal_partials = [
        (830.0, 0.30, 0.055),
        (1642.0, 0.35, 0.045),
        (3210.0, 0.28, 0.032),
        (4890.0, 0.22, 0.020),
    ]

    out = [0.0] * n
    for i in range(n):
        t = i / SAMPLE_RATE
        # Initial steel clash click + FM bite
        fm_mod = 2.4 * exp_decay(t, 0.018) * math.sin(TWO_PI * 1940.0 * t)
        clash = 0.55 * exp_decay(t, 0.025) * math.sin(TWO_PI * 980.0 * t + fm_mod)
        transient = noise[i] * 0.95 * exp_decay(t, 0.014)

        chime = 0.0
        for freq, amp, tau in chime_partials:
            chime += amp * exp_decay(t, tau) * math.sin(TWO_PI * freq * t)

        metal = 0.0
        for freq, amp, tau in metal_partials:
            metal += amp * exp_decay(t, tau) * math.sin(TWO_PI * freq * t)

        # Subtle punchy body so it reads on mobile speakers
        body = 0.22 * exp_decay(t, 0.035) * math.sin(TWO_PI * (340.0 - 120.0 * min(t / 0.04, 1.0)) * t)
        out[i] = soft_clip(transient + clash + metal * 0.65 + chime * 0.72 + body, drive=1.25)

    return finalize(out, fade_in_ms=0.8, fade_out_ms=25.0)


def synth_block() -> List[float]:
    """Dull, damped metallic guard absorption + heavy posture thud (~0.28 s)."""
    dur = 0.28
    n = int(SAMPLE_RATE * dur)
    crunch = biquad_filter(white_noise(n, 202), "bp", lambda t: 750.0, q=1.4)

    # Low, damped metallic partials (deliberately muted vs parry)
    clank_partials = [
        (340.0, 0.45, 0.055),
        (518.0, 0.35, 0.042),
        (792.0, 0.24, 0.030),
        (1140.0, 0.14, 0.018),
    ]

    out = [0.0] * n
    phase = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        # Dull guard thud
        f_thud = 62.0 + 95.0 * exp_decay(t, 0.030)
        phase += TWO_PI * f_thud / SAMPLE_RATE
        thud = 0.85 * exp_decay(t, 0.075) * math.sin(phase)

        clank = 0.0
        for freq, amp, tau in clank_partials:
            clank += amp * exp_decay(t, tau) * math.sin(TWO_PI * freq * t)

        grit = crunch[i] * 0.75 * exp_decay(t, 0.035)
        out[i] = soft_clip(thud + clank * 0.55 + grit, drive=1.5)

    # Low-pass slightly to keep it clearly duller than a parry
    out = biquad_filter(out, "lp", lambda t: 2200.0, q=0.7)
    return finalize(out, fade_in_ms=1.0, fade_out_ms=18.0)


def synth_hit() -> List[float]:
    """Snappy light combat impact: crisp transient + tight body thump (~0.24 s)."""
    dur = 0.24
    n = int(SAMPLE_RATE * dur)
    snap_n = biquad_filter(white_noise(n, 303), "bp", lambda t: 1900.0, q=1.1)
    air_n = biquad_filter(pink_noise(n, 304), "bp", lambda t: 650.0, q=0.9)

    out = [0.0] * n
    phase = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        f_body = 70.0 + 145.0 * exp_decay(t, 0.022)
        phase += TWO_PI * f_body / SAMPLE_RATE
        body = 0.90 * exp_decay(t, 0.055) * math.sin(phase)

        snap = snap_n[i] * 1.15 * exp_decay(t, 0.014)
        smack = air_n[i] * 0.65 * exp_decay(t, 0.040)
        out[i] = soft_clip(body + snap + smack, drive=1.6)

    return finalize(out, fade_in_ms=0.8, fade_out_ms=15.0)


def synth_heavy_hit() -> List[float]:
    """Deep, weighty finisher / heavy impact with sub slam and crunch (~0.62 s)."""
    dur = 0.62
    n = int(SAMPLE_RATE * dur)
    crack_n = biquad_filter(white_noise(n, 404), "bp", lambda t: 1150.0 - 500.0 * min(t / 0.15, 1.0), q=1.0)
    rumble_n = biquad_filter(pink_noise(n, 405), "lp", lambda t: 320.0, q=0.8)

    out = [0.0] * n
    sub_phase = 0.0
    mid_phase = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        # Deep sub-bass slam
        f_sub = 38.0 + 92.0 * exp_decay(t, 0.045)
        sub_phase += TWO_PI * f_sub / SAMPLE_RATE
        sub = 1.05 * exp_decay(t, 0.18) * math.sin(sub_phase)

        # Mid punch
        f_mid = 110.0 + 180.0 * exp_decay(t, 0.025)
        mid_phase += TWO_PI * f_mid / SAMPLE_RATE
        mid = 0.65 * exp_decay(t, 0.09) * math.sin(mid_phase)

        # Double-hit crunch transient (initial contact + 18ms follow-through crack)
        c1 = exp_decay(t, 0.022)
        c2 = 0.75 * exp_decay(t - 0.018, 0.035) if t >= 0.018 else 0.0
        crack = crack_n[i] * 1.1 * (c1 + c2)

        # Heavy resonant boom tail
        boom = rumble_n[i] * 0.55 * exp_decay(t, 0.22)
        ring = 0.18 * exp_decay(t, 0.20) * (math.sin(TWO_PI * 196.0 * t) + 0.6 * math.sin(TWO_PI * 294.0 * t))

        out[i] = soft_clip(sub + mid + crack + boom + ring, drive=1.9)

    return finalize(out, fade_in_ms=1.0, fade_out_ms=30.0)


def synth_dash() -> List[float]:
    """Fast directional air-rip whoosh matching 0.34 s dash burst (~0.32 s)."""
    dur = 0.32
    n = int(SAMPLE_RATE * dur)
    src = pink_noise(n, 505)

    # Swept bandpass: rapid rise 300 -> 1700 Hz then fall -> 320 Hz
    def sweep_freq(t: float) -> float:
        if t < 0.07:
            u = t / 0.07
            return 300.0 + 1400.0 * (u * u)
        u = min((t - 0.07) / 0.25, 1.0)
        return 1700.0 * ((320.0 / 1700.0) ** u)

    whoosh = biquad_filter(src, "bp", sweep_freq, q=1.5)
    air_hi = biquad_filter(white_noise(n, 506), "hp", lambda t: 2200.0, q=0.8)

    out = [0.0] * n
    for i in range(n):
        t = i / SAMPLE_RATE
        env = ad_env(t, 0.045, 0.105)
        gust = whoosh[i] * 2.2 * env
        rip = air_hi[i] * 0.35 * ad_env(t, 0.025, 0.055)
        out[i] = soft_clip(gust + rip, drive=1.2)

    return finalize(out, fade_in_ms=3.0, fade_out_ms=25.0)


def synth_posture_break() -> List[float]:
    """Shattering guard + descending dissonant groan (~0.95 s)."""
    dur = 0.95
    n = int(SAMPLE_RATE * dur)
    shatter_n = biquad_filter(white_noise(n, 606), "hp", lambda t: 1800.0, q=0.8)

    # Staggered high metallic/crystalline shards
    shards = [
        (0.000, 2480.0, 0.35, 0.11),
        (0.015, 3620.0, 0.30, 0.09),
        (0.032, 1980.0, 0.32, 0.13),
        (0.055, 4390.0, 0.25, 0.08),
        (0.080, 2910.0, 0.22, 0.10),
        (0.110, 5120.0, 0.18, 0.07),
    ]

    out = [0.0] * n
    groan_phase = 0.0
    groan2_phase = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE

        # Descending heavy vulnerability groan (tritone dissonance)
        u = min(t / dur, 1.0)
        f1 = 235.0 * ((52.0 / 235.0) ** (u ** 0.75))
        f2 = f1 * 1.414  # tritone tension
        groan_phase += TWO_PI * f1 / SAMPLE_RATE
        groan2_phase += TWO_PI * f2 / SAMPLE_RATE
        fm = 0.8 * exp_decay(t, 0.35) * math.sin(groan2_phase)
        groan = 0.75 * ad_env(t, 0.015, 0.34) * (math.sin(groan_phase + fm) + 0.35 * math.sin(groan2_phase))

        # Initial impact snap + shard scatter
        burst = shatter_n[i] * 0.95 * exp_decay(t, 0.055)
        shard_sum = 0.0
        for t0, freq, amp, tau in shards:
            if t >= t0:
                dt = t - t0
                shard_sum += amp * exp_decay(dt, tau) * math.sin(TWO_PI * freq * dt)

        out[i] = soft_clip(groan + burst * 0.75 + shard_sum * 0.8, drive=1.5)

    return finalize(out, fade_in_ms=1.5, fade_out_ms=45.0)


def synth_wing_flap() -> List[float]:
    """Massive leathery dragon wing downstroke (~0.75 s)."""
    dur = 0.75
    n = int(SAMPLE_RATE * dur)
    air_src = pink_noise(n, 707)
    leather_src = white_noise(n, 708)

    # Low air-displacement whoosh peaking around 0.24 s
    def air_freq(t: float) -> float:
        peak = math.exp(-((t - 0.23) / 0.16) ** 2)
        return 95.0 + 290.0 * peak

    air = biquad_filter(air_src, "lp", air_freq, q=1.1)
    leather = biquad_filter(leather_src, "bp", lambda t: 520.0 + 260.0 * math.exp(-((t - 0.22) / 0.09) ** 2), q=1.6)

    out = [0.0] * n
    thump_phase = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE
        # Bell-shaped downstroke envelope
        stroke_env = math.exp(-((t - 0.24) / 0.16) ** 2) * (1.0 - math.exp(-t / 0.04))
        tail_env = 0.32 * math.exp(-((t - 0.50) / 0.15) ** 2)

        # Leathery membrane snap right at peak downward thrust
        snap_env = math.exp(-((t - 0.22) / 0.055) ** 2)

        # Deep sub wind pressure pulse
        f_sub = 48.0 + 38.0 * stroke_env
        thump_phase += TWO_PI * f_sub / SAMPLE_RATE
        sub_pulse = 0.45 * stroke_env * math.sin(thump_phase)

        sig = air[i] * 2.4 * (stroke_env + tail_env) + leather[i] * 0.95 * snap_env + sub_pulse
        out[i] = soft_clip(sig, drive=1.25)

    return finalize(out, fade_in_ms=8.0, fade_out_ms=45.0)


def synth_fire_breath() -> List[float]:
    """Dragon ignition pop + roaring turbulent flame jet + ember crackles (~1.85 s)."""
    dur = 1.85
    n = int(SAMPLE_RATE * dur)
    rng = random.Random(809)

    roar_lo = biquad_filter(pink_noise(n, 801), "bp", lambda t: 210.0 + 90.0 * math.sin(TWO_PI * 3.1 * t), q=0.9)
    roar_hi = biquad_filter(
        white_noise(n, 802),
        "bp",
        lambda t: 1550.0 + 480.0 * math.sin(TWO_PI * 5.7 * t) - 550.0 * max(0.0, (t - 1.25) / 0.6),
        q=0.85,
    )

    # Sparse ember crackle impulse train
    crackles = [0.0] * n
    for i in range(int(0.12 * SAMPLE_RATE), n - 100):
        if rng.random() < 0.00055:
            amp = rng.uniform(0.4, 1.0)
            for k in range(min(40, n - i)):
                crackles[i + k] += amp * math.exp(-k / 7.0) * rng.uniform(-1.0, 1.0)
    crackles = biquad_filter(crackles, "hp", lambda t: 3200.0, q=0.8)

    out = [0.0] * n
    ign_phase = 0.0
    for i in range(n):
        t = i / SAMPLE_RATE

        # Overall jet envelope: rapid ignite, sustained roar, smooth fade
        if t < 0.14:
            jet_env = (t / 0.14) ** 0.7
        elif t < 1.28:
            jet_env = 1.0
        else:
            jet_env = max(0.0, 1.0 - (t - 1.28) / (dur - 1.28)) ** 1.4

        # Turbulent flame churning modulation
        churn = 0.80 + 0.14 * math.sin(TWO_PI * 6.3 * t) + 0.08 * math.sin(TWO_PI * 11.1 * t + 0.9)

        # Ignition "fwoom" pressure thump
        f_ign = 44.0 + 75.0 * exp_decay(t, 0.08)
        ign_phase += TWO_PI * f_ign / SAMPLE_RATE
        ign = 0.85 * ad_env(t, 0.015, 0.12) * math.sin(ign_phase)

        sig = (
            ign
            + (roar_lo[i] * 2.1 + roar_hi[i] * 0.95) * jet_env * churn
            + crackles[i] * 0.55 * (0.35 + 0.65 * jet_env)
        )
        out[i] = soft_clip(sig, drive=1.45)

    return finalize(out, fade_in_ms=4.0, fade_out_ms=60.0)


def synth_bond_success() -> List[float]:
    """Heroic dragon-bond resonance + uplifting harmonic arpeggio shimmer (~2.15 s)."""
    dur = 2.15
    n = int(SAMPLE_RATE * dur)

    # Rising D-major heroic arpeggio notes: (start_s, freq_hz, amp, decay_s)
    notes = [
        (0.05, 293.66, 0.36, 0.95),  # D4
        (0.19, 440.00, 0.38, 0.95),  # A4
        (0.33, 587.33, 0.42, 1.05),  # D5
        (0.47, 739.99, 0.44, 1.15),  # F#5
        (0.62, 880.00, 0.48, 1.25),  # A5
        (0.76, 1174.66, 0.36, 1.20), # D6 sparkle
    ]

    out = [0.0] * n
    for i in range(n):
        t = i / SAMPLE_RATE

        # Warm dragon-heart horn/pad swell (D3 + A3)
        pad_env = ad_env(t, 0.25, 0.95) * (1.0 if t < 1.55 else max(0.0, 1.0 - (t - 1.55) / 0.60))
        pad = 0.0
        for base_f, w in ((146.83, 0.55), (220.00, 0.38)):
            # Rich warm brassy wave (fundamental + 2nd + 3rd harmonics, gentle detune)
            pad += w * (
                0.65 * math.sin(TWO_PI * base_f * t)
                + 0.25 * math.sin(TWO_PI * (base_f * 2.002) * t)
                + 0.10 * math.sin(TWO_PI * (base_f * 3.0) * t)
            )
        pad *= pad_env * 0.55

        # Bell-harp arpeggio with gentle shimmer
        arp = 0.0
        for t0, freq, amp, tau in notes:
            if t >= t0:
                dt = t - t0
                e = ad_env(dt, 0.008, tau)
                tone = (
                    0.70 * math.sin(TWO_PI * freq * dt)
                    + 0.22 * math.sin(TWO_PI * freq * 2.0 * dt) * exp_decay(dt, tau * 0.5)
                    + 0.12 * math.sin(TWO_PI * freq * 3.0 * dt) * exp_decay(dt, tau * 0.25)
                    + 0.15 * math.sin(TWO_PI * (freq * 1.003) * dt)
                )
                arp += amp * e * tone

        out[i] = soft_clip(pad + arp * 0.65, drive=1.15)

    out = biquad_filter(out, "lp", lambda t: 2400.0 + 3800.0 * min(t / 0.65, 1.0), q=0.7)
    return finalize(out, fade_in_ms=10.0, fade_out_ms=80.0)


def synth_quest_step() -> List[float]:
    """Clean, bright two-note UI objective chime (~0.68 s)."""
    dur = 0.68
    n = int(SAMPLE_RATE * dur)

    # Ascending fifth + gentle octave sparkle (A4 -> E5 + A5)
    tones = [
        (0.00, 440.00, 0.55, 0.26),   # A4
        (0.11, 659.25, 0.68, 0.36),   # E5
        (0.11, 1318.51, 0.18, 0.22),  # E6 soft shimmer
    ]

    out = [0.0] * n
    for i in range(n):
        t = i / SAMPLE_RATE
        val = 0.0
        for t0, freq, amp, tau in tones:
            if t >= t0:
                dt = t - t0
                env = ad_env(dt, 0.005, tau)
                val += amp * env * (
                    0.78 * math.sin(TWO_PI * freq * dt)
                    + 0.18 * math.sin(TWO_PI * freq * 2.0 * dt) * exp_decay(dt, tau * 0.45)
                    + 0.06 * math.sin(TWO_PI * freq * 3.0 * dt) * exp_decay(dt, tau * 0.2)
                )
        out[i] = val

    return finalize(out, fade_in_ms=2.0, fade_out_ms=30.0)


# ---------------------------------------------------------------------------
# T-033: Two Additional Parry Variants + Three Seamless Quiet Ambience Loops
# ---------------------------------------------------------------------------

def wrap_seamless_loop(
    samples: List[float],
    loop_s: float = AMBIENCE_DURATION_S,
    xfade_s: float = AMBIENCE_XFADE_S,
    sr: int = AMBIENCE_SAMPLE_RATE,
    target_linear: float = AMBIENCE_PEAK_LINEAR,
) -> List[float]:
    """Wrap a (loop_s + xfade_s) signal into a seamless loop_s clip via equal-power overlap-add."""
    n_loop = int(round(loop_s * sr))
    n_xfade = int(round(xfade_s * sr))
    assert len(samples) >= n_loop + n_xfade, "Input too short for overlap-add loop wrap"

    s = dc_block(samples, cutoff_hz=18.0, sr=sr)
    out = list(s[:n_loop])
    half_pi = math.pi * 0.5
    for i in range(n_xfade):
        u = i / n_xfade
        g_head = math.sin(half_pi * u)
        g_tail = math.cos(half_pi * u)
        out[i] = out[i] * g_head + s[n_loop + i] * g_tail

    # Remove any residual DC and normalize to quiet ambience target
    mean = sum(out) / len(out)
    out = [x - mean for x in out]
    out = normalize_peak(out, target_linear)
    return out


def synth_parry_2() -> List[float]:
    """Parry variant 2: crisp high-register glancing deflect (E6/B6/E7/G#7, ~0.54 s)."""
    dur = 0.54
    n = int(SAMPLE_RATE * dur)
    noise = biquad_filter(white_noise(n, 1101), "hp", lambda t: 3200.0, q=0.95)

    chime_partials = [
        (1318.51, 0.52, 0.21),  # E6
        (1975.53, 0.46, 0.17),  # B6
        (2637.02, 0.36, 0.14),  # E7
        (3322.44, 0.22, 0.10),  # G#7
        (1318.51 * 1.0035, 0.20, 0.19),
        (1975.53 * 0.9965, 0.18, 0.15),
    ]
    metal_partials = [
        (960.0, 0.28, 0.045),
        (1890.0, 0.34, 0.036),
        (3540.0, 0.30, 0.025),
        (5420.0, 0.24, 0.016),
    ]

    out = [0.0] * n
    for i in range(n):
        t = i / SAMPLE_RATE
        fm_mod = 2.6 * exp_decay(t, 0.014) * math.sin(TWO_PI * 2210.0 * t)
        clash = 0.52 * exp_decay(t, 0.020) * math.sin(TWO_PI * 1120.0 * t + fm_mod)
        transient = noise[i] * 1.05 * exp_decay(t, 0.011)

        chime = 0.0
        for freq, amp, tau in chime_partials:
            chime += amp * exp_decay(t, tau) * math.sin(TWO_PI * freq * t)

        metal = 0.0
        for freq, amp, tau in metal_partials:
            metal += amp * exp_decay(t, tau) * math.sin(TWO_PI * freq * t)

        body = 0.20 * exp_decay(t, 0.028) * math.sin(TWO_PI * (390.0 - 130.0 * min(t / 0.035, 1.0)) * t)
        out[i] = soft_clip(transient + clash + metal * 0.62 + chime * 0.74 + body, drive=1.25)

    return finalize(out, fade_in_ms=0.7, fade_out_ms=22.0)


def synth_parry_3() -> List[float]:
    """Parry variant 3: rich full-blade resonant bell clash (C#6/G#6/C#7/F7, ~0.62 s)."""
    dur = 0.62
    n = int(SAMPLE_RATE * dur)
    noise = biquad_filter(white_noise(n, 1202), "hp", lambda t: 2400.0, q=0.85)

    chime_partials = [
        (1108.73, 0.58, 0.27),  # C#6
        (1661.22, 0.46, 0.22),  # G#6
        (2217.46, 0.36, 0.18),  # C#7
        (2793.83, 0.24, 0.13),  # F7
        (1108.73 * 0.996, 0.24, 0.25),
        (1661.22 * 1.004, 0.18, 0.20),
    ]
    metal_partials = [
        (740.0, 0.34, 0.065),
        (1485.0, 0.32, 0.050),
        (2940.0, 0.26, 0.036),
        (4410.0, 0.20, 0.022),
    ]

    out = [0.0] * n
    for i in range(n):
        t = i / SAMPLE_RATE
        fm_mod = 2.2 * exp_decay(t, 0.022) * math.sin(TWO_PI * 1720.0 * t)
        clash = 0.60 * exp_decay(t, 0.030) * math.sin(TWO_PI * 860.0 * t + fm_mod)
        # Subtle 14 ms secondary blade-scrape zing
        scrape = 0.0
        if t >= 0.014:
            dt = t - 0.014
            scrape = 0.24 * exp_decay(dt, 0.018) * math.sin(TWO_PI * (2600.0 + 900.0 * dt / 0.02) * dt)
        transient = noise[i] * 0.90 * exp_decay(t, 0.016)

        chime = 0.0
        for freq, amp, tau in chime_partials:
            chime += amp * exp_decay(t, tau) * math.sin(TWO_PI * freq * t)

        metal = 0.0
        for freq, amp, tau in metal_partials:
            metal += amp * exp_decay(t, tau) * math.sin(TWO_PI * freq * t)

        body = 0.28 * exp_decay(t, 0.042) * math.sin(TWO_PI * (290.0 - 110.0 * min(t / 0.045, 1.0)) * t)
        out[i] = soft_clip(transient + clash + scrape + metal * 0.65 + chime * 0.72 + body, drive=1.3)

    return finalize(out, fade_in_ms=0.8, fade_out_ms=28.0)


def synth_ambience_bridge() -> List[float]:
    """Quiet seamless loop: canyon wind across the stone bridge (22.0 s @ 22.05 kHz)."""
    sr = AMBIENCE_SAMPLE_RATE
    total_s = AMBIENCE_DURATION_S + AMBIENCE_XFADE_S
    n = int(round(total_s * sr))

    # Periodic gust envelope frequencies aligned to AMBIENCE_DURATION_S for smooth energy
    w1 = TWO_PI / AMBIENCE_DURATION_S
    w2 = TWO_PI * 2.0 / AMBIENCE_DURATION_S
    w3 = TWO_PI * 3.0 / AMBIENCE_DURATION_S

    def gust_fn(t: float) -> float:
        return 0.55 + 0.24 * math.sin(w1 * t + 0.4) + 0.14 * math.sin(w2 * t + 1.9) + 0.07 * math.sin(w3 * t + 0.8)

    chasm_bed = biquad_filter(
        pink_noise(n, 2101),
        "lp",
        lambda t: 130.0 + 130.0 * gust_fn(t),
        q=0.85,
        sr=sr,
    )
    whistle = biquad_filter(
        pink_noise(n, 2102),
        "bp",
        lambda t: 360.0 + 220.0 * gust_fn(t),
        q=5.5,
        sr=sr,
    )
    upper_air = biquad_filter(
        white_noise(n, 2103),
        "bp",
        lambda t: 850.0 + 520.0 * gust_fn(t),
        q=1.2,
        sr=sr,
    )

    out = [0.0] * n
    for i in range(n):
        t = i / sr
        g = gust_fn(t)
        sig = (
            chasm_bed[i] * (1.25 + 0.55 * g)
            + whistle[i] * (0.55 * g * g)
            + upper_air[i] * (0.14 * g)
        )
        out[i] = soft_clip(sig, drive=1.05)

    return wrap_seamless_loop(out, sr=sr)


def _add_bird_chirp(
    buf: List[float],
    sr: int,
    t0: float,
    f_start: float,
    f_end: float,
    dur: float,
    amp: float,
    vib_hz: float = 0.0,
    vib_depth: float = 0.0,
) -> None:
    """Mix a soft, smooth woodland bird note into buf."""
    start_i = int(t0 * sr)
    count = int(dur * sr)
    n = len(buf)
    phase = 0.0
    for k in range(count):
        idx = start_i + k
        if idx >= n:
            break
        u = k / max(count - 1, 1)
        # Smooth sine-arch envelope (zero click)
        env = math.sin(math.pi * u) ** 1.4
        f = f_start + (f_end - f_start) * u
        if vib_hz > 0.0:
            f += vib_depth * math.sin(TWO_PI * vib_hz * (k / sr))
        phase += TWO_PI * f / sr
        buf[idx] += amp * env * (0.85 * math.sin(phase) + 0.15 * math.sin(2.0 * phase))


def synth_ambience_woods() -> List[float]:
    """Quiet seamless loop: forest birds and rustling leaves (22.0 s @ 22.05 kHz)."""
    sr = AMBIENCE_SAMPLE_RATE
    total_s = AMBIENCE_DURATION_S + AMBIENCE_XFADE_S
    n = int(round(total_s * sr))

    w1 = TWO_PI / AMBIENCE_DURATION_S
    w2 = TWO_PI * 2.0 / AMBIENCE_DURATION_S
    w3 = TWO_PI * 5.0 / AMBIENCE_DURATION_S

    def breeze_fn(t: float) -> float:
        return 0.50 + 0.25 * math.sin(w1 * t + 1.1) + 0.15 * math.sin(w2 * t + 0.3) + 0.10 * math.sin(w3 * t + 2.4)

    forest_air = biquad_filter(
        pink_noise(n, 2201),
        "bp",
        lambda t: 240.0 + 110.0 * breeze_fn(t),
        q=0.75,
        sr=sr,
    )
    leaves = biquad_filter(
        white_noise(n, 2202),
        "bp",
        lambda t: 1850.0 + 950.0 * breeze_fn(t),
        q=0.85,
        sr=sr,
    )

    out = [0.0] * n
    for i in range(n):
        t = i / sr
        b = breeze_fn(t)
        out[i] = forest_air[i] * (0.85 + 0.30 * b) + leaves[i] * (0.18 + 0.28 * b * b)

    # Woodland birds placed well inside the loop (away from the 0..2.5 s wrap seam)
    birds = [0.0] * n
    # Two-note sweet woodland whistles
    for t0, scale, vol in ((3.1, 1.00, 0.12), (9.6, 0.94, 0.10), (16.4, 1.06, 0.11)):
        _add_bird_chirp(birds, sr, t0, 2750.0 * scale, 3520.0 * scale, 0.16, vol)
        _add_bird_chirp(birds, sr, t0 + 0.21, 3380.0 * scale, 2860.0 * scale, 0.18, vol * 0.85)
        # Soft distant forest echo
        _add_bird_chirp(birds, sr, t0 + 0.34, 2750.0 * scale, 3520.0 * scale, 0.16, vol * 0.28)

    # Quick light 3-note warble trills
    for t0, base_f, vol in ((6.2, 3950.0, 0.085), (13.8, 4200.0, 0.075), (19.0, 3800.0, 0.080)):
        for k in range(3):
            _add_bird_chirp(
                birds, sr, t0 + k * 0.11, base_f, base_f * 1.12, 0.085, vol, vib_hz=32.0, vib_depth=140.0
            )

    # Distant mellow dove / wood-flute coos
    for t0, vol in ((4.9, 0.09), (12.1, 0.08), (18.1, 0.085)):
        _add_bird_chirp(birds, sr, t0, 960.0, 820.0, 0.34, vol)
        _add_bird_chirp(birds, sr, t0 + 0.42, 860.0, 790.0, 0.26, vol * 0.75)

    # Gently soften bird layer so it blends into the canopy
    birds = biquad_filter(birds, "lp", lambda t: 5600.0, q=0.7, sr=sr)
    for i in range(n):
        out[i] = soft_clip(out[i] + birds[i], drive=1.05)

    return wrap_seamless_loop(out, sr=sr)


def synth_ambience_outpost() -> List[float]:
    """Quiet seamless loop: low brooding wind and distant fire (22.0 s @ 22.05 kHz)."""
    sr = AMBIENCE_SAMPLE_RATE
    total_s = AMBIENCE_DURATION_S + AMBIENCE_XFADE_S
    n = int(round(total_s * sr))
    rng = random.Random(2309)

    w1 = TWO_PI / AMBIENCE_DURATION_S
    w2 = TWO_PI * 2.0 / AMBIENCE_DURATION_S

    def wind_fn(t: float) -> float:
        return 0.52 + 0.28 * math.sin(w1 * t + 0.7) + 0.16 * math.sin(w2 * t + 2.2)

    low_wind = biquad_filter(
        pink_noise(n, 2301),
        "bp",
        lambda t: 115.0 + 75.0 * wind_fn(t),
        q=0.9,
        sr=sr,
    )
    dark_whistle = biquad_filter(
        pink_noise(n, 2302),
        "bp",
        lambda t: 225.0 + 65.0 * wind_fn(t),
        q=4.0,
        sr=sr,
    )
    fire_rumble = biquad_filter(
        pink_noise(n, 2303),
        "bp",
        lambda t: 240.0 + 90.0 * math.sin(TWO_PI * 2.3 * t),
        q=0.95,
        sr=sr,
    )

    # Distant soft fire crackles/pops (sparse micro-bursts, muffled for distance)
    crackles = [0.0] * n
    for i in range(int(0.2 * sr), n - 60):
        if rng.random() < 0.00042:
            amp = rng.uniform(0.18, 0.55)
            for k in range(min(28, n - i)):
                crackles[i + k] += amp * math.exp(-k / 5.5) * rng.uniform(-1.0, 1.0)
    crackles = biquad_filter(crackles, "bp", lambda t: 2400.0, q=0.9, sr=sr)

    out = [0.0] * n
    for i in range(n):
        t = i / sr
        w = wind_fn(t)
        flicker = 0.72 + 0.18 * math.sin(TWO_PI * 4.1 * t) + 0.10 * math.sin(TWO_PI * 7.3 * t + 1.2)
        sig = (
            low_wind[i] * (1.15 + 0.45 * w)
            + dark_whistle[i] * (0.35 * w)
            + fire_rumble[i] * (0.72 * flicker)
            + crackles[i] * 0.48
        )
        out[i] = soft_clip(sig, drive=1.1)

    return wrap_seamless_loop(out, sr=sr)


# ---------------------------------------------------------------------------
# WAV I/O & Automated Verification
# ---------------------------------------------------------------------------

SFX_GENERATORS: List[Tuple[str, Callable[[], List[float]]]] = [
    ("parry.wav", synth_parry),
    ("parry_2.wav", synth_parry_2),
    ("parry_3.wav", synth_parry_3),
    ("block.wav", synth_block),
    ("hit.wav", synth_hit),
    ("heavy_hit.wav", synth_heavy_hit),
    ("dash.wav", synth_dash),
    ("posture_break.wav", synth_posture_break),
    ("wing_flap.wav", synth_wing_flap),
    ("fire_breath.wav", synth_fire_breath),
    ("bond_success.wav", synth_bond_success),
    ("quest_step.wav", synth_quest_step),
]

AMBIENCE_GENERATORS: List[Tuple[str, Callable[[], List[float]]]] = [
    ("ambience_bridge.wav", synth_ambience_bridge),
    ("ambience_woods.wav", synth_ambience_woods),
    ("ambience_outpost.wav", synth_ambience_outpost),
]


def write_wav(path: str, samples: List[float], sr: int = SAMPLE_RATE) -> None:
    pcm = [int(round(clamp(s, -1.0, 1.0) * 32767.0)) for s in samples]
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(struct.pack(f"<{len(pcm)}h", *pcm))


def verify_wav(path: str, expected_sr: int = SAMPLE_RATE, is_loop: bool = False) -> dict:
    with wave.open(path, "rb") as wf:
        channels = wf.getnchannels()
        sampwidth = wf.getsampwidth()
        framerate = wf.getframerate()
        nframes = wf.getnframes()
        raw = wf.readframes(nframes)

    assert channels == 1, f"{path}: expected mono, got {channels}"
    assert sampwidth == 2, f"{path}: expected 16-bit PCM, got {sampwidth * 8}-bit"
    assert framerate == expected_sr, f"{path}: expected {expected_sr} Hz, got {framerate}"

    pcm = struct.unpack(f"<{nframes}h", raw)
    dur_s = nframes / framerate
    floats = [x / 32767.0 for x in pcm]
    peak = max(abs(x) for x in floats)
    peak_dbfs = 20.0 * math.log10(max(peak, 1e-12))
    rms = math.sqrt(sum(x * x for x in floats) / max(nframes, 1))
    rms_dbfs = 20.0 * math.log10(max(rms, 1e-12))
    dc_offset = sum(floats) / max(nframes, 1)
    clipped = sum(1 for x in pcm if x >= 32767 or x <= -32767)
    size_bytes = os.path.getsize(path)

    assert clipped == 0, f"{path}: {clipped} clipped samples detected"
    assert peak_dbfs <= -1.0, f"{path}: peak {peak_dbfs:.2f} dBFS exceeds -1.0 dBFS headroom"
    assert abs(dc_offset) < 0.01, f"{path}: DC offset too high ({dc_offset:.5f})"

    seam_jump = None
    seam_rms_diff_db = None
    if is_loop:
        assert 20.0 <= dur_s <= 30.0, f"{path}: loop duration {dur_s:.3f}s not in [20, 30] s"
        assert size_bytes < MAX_LOOP_BYTES, f"{path}: size {size_bytes} B >= {MAX_LOOP_BYTES} B"
        assert rms_dbfs > -42.0, f"{path}: loop too quiet / silent ({rms_dbfs:.2f} dBFS)"
        seam_jump = abs(floats[0] - floats[-1])
        # Compare boundary step against typical adjacent-sample step in the signal
        step_sum = 0.0
        for k in range(1, nframes):
            step_sum += abs(floats[k] - floats[k - 1])
        avg_step = step_sum / max(nframes - 1, 1)
        assert seam_jump <= max(0.02, 5.0 * avg_step), (
            f"{path}: loop wrap click detected (delta={seam_jump:.5f}, avg_step={avg_step:.5f})"
        )
        win = int(0.5 * framerate)
        head_rms = math.sqrt(sum(x * x for x in floats[:win]) / win)
        tail_rms = math.sqrt(sum(x * x for x in floats[-win:]) / win)
        seam_rms_diff_db = abs(20.0 * math.log10(max(head_rms, 1e-12) / max(tail_rms, 1e-12)))
        assert seam_rms_diff_db < 3.0, f"{path}: seam loudness mismatch ({seam_rms_diff_db:.2f} dB)"
    else:
        assert 0.05 < dur_s < MAX_DURATION_S, f"{path}: duration {dur_s:.3f}s out of bounds"
        assert rms_dbfs > -40.0, f"{path}: signal too quiet / silent ({rms_dbfs:.2f} dBFS)"

    return {
        "file": os.path.basename(path),
        "duration_s": round(dur_s, 3),
        "peak_dbfs": round(peak_dbfs, 2),
        "rms_dbfs": round(rms_dbfs, 2),
        "dc_offset": round(dc_offset, 5),
        "clipped": clipped,
        "bytes": size_bytes,
        "seam_jump": round(seam_jump, 5) if seam_jump is not None else None,
        "seam_rms_diff_db": round(seam_rms_diff_db, 2) if seam_rms_diff_db is not None else None,
    }


def main() -> None:
    out_dir = os.path.dirname(os.path.abspath(__file__))
    print(f"Synthesizing {len(SFX_GENERATORS)} SFX + {len(AMBIENCE_GENERATORS)} ambience loops into {out_dir} ...")

    sfx_results = []
    for filename, gen in SFX_GENERATORS:
        path = os.path.join(out_dir, filename)
        samples = gen()
        write_wav(path, samples, sr=SAMPLE_RATE)
        stats = verify_wav(path, expected_sr=SAMPLE_RATE, is_loop=False)
        sfx_results.append(stats)
        print(
            f"  [OK] {stats['file']:22s}  "
            f"dur={stats['duration_s']:6.3f}s  "
            f"peak={stats['peak_dbfs']:6.2f} dBFS  "
            f"rms={stats['rms_dbfs']:6.2f} dBFS  "
            f"clipped={stats['clipped']}  "
            f"size={stats['bytes']:7d} B"
        )

    loop_results = []
    for filename, gen in AMBIENCE_GENERATORS:
        path = os.path.join(out_dir, filename)
        samples = gen()
        write_wav(path, samples, sr=AMBIENCE_SAMPLE_RATE)
        stats = verify_wav(path, expected_sr=AMBIENCE_SAMPLE_RATE, is_loop=True)
        loop_results.append(stats)
        print(
            f"  [OK] {stats['file']:22s}  "
            f"dur={stats['duration_s']:6.3f}s  "
            f"peak={stats['peak_dbfs']:6.2f} dBFS  "
            f"rms={stats['rms_dbfs']:6.2f} dBFS  "
            f"seam_jump={stats['seam_jump']:.5f}  "
            f"seam_dB={stats['seam_rms_diff_db']:4.2f}  "
            f"size={stats['bytes']:7d} B"
        )

    assert len(sfx_results) == 12, f"Expected 12 SFX files, got {len(sfx_results)}"
    assert len(loop_results) == 3, f"Expected 3 ambience files, got {len(loop_results)}"
    print(
        f"\nAll {len(sfx_results)} SFX (< {MAX_DURATION_S:.1f}s) and "
        f"{len(loop_results)} seamless loops (20-30s, < 1 MB) generated and verified (0 clipped)."
    )


if __name__ == "__main__":
    main()
