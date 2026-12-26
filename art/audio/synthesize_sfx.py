#!/usr/bin/env python3
"""
WingBound — Procedural SFX Draft Synthesizer (T-014)

Generates 10 original, license-clean WAV sound effect drafts using pure Python
standard-library DSP synthesis (no external samples, no downloads, no third-party
dependencies). Deterministic seeds ensure bit-for-bit reproducible output.

Usage:
    python art/audio/synthesize_sfx.py

Output:
    10 mono 44.1 kHz 16-bit PCM WAV files in the same directory as this script,
    peak-normalized to -1.5 dBFS (zero clipping, < 3.0 s each).
"""

from __future__ import annotations

import math
import os
import random
import struct
import wave
from typing import Callable, List, Tuple

SAMPLE_RATE = 44100
TARGET_PEAK_DBFS = -1.5
TARGET_PEAK_LINEAR = 10.0 ** (TARGET_PEAK_DBFS / 20.0)
MAX_DURATION_S = 3.0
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


def dc_block(samples: List[float], cutoff_hz: float = 20.0) -> List[float]:
    """First-order high-pass filter to remove DC offset."""
    r = math.exp(-TWO_PI * cutoff_hz / SAMPLE_RATE)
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
) -> List[float]:
    """Time-varying biquad filter ('lp', 'hp', 'bp'). Updates coefficients every 16 samples."""
    n = len(samples)
    out = [0.0] * n
    x1 = x2 = y1 = y2 = 0.0
    b0 = b1 = b2 = a1 = a2 = 0.0

    for i, x0 in enumerate(samples):
        if i % 16 == 0:
            t = i / SAMPLE_RATE
            f = clamp(freq_fn(t), 25.0, SAMPLE_RATE * 0.45)
            w0 = TWO_PI * f / SAMPLE_RATE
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
# WAV I/O & Automated Verification
# ---------------------------------------------------------------------------

SFX_GENERATORS: List[Tuple[str, Callable[[], List[float]]]] = [
    ("parry.wav", synth_parry),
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


def write_wav(path: str, samples: List[float]) -> None:
    pcm = [int(round(clamp(s, -1.0, 1.0) * 32767.0)) for s in samples]
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(struct.pack(f"<{len(pcm)}h", *pcm))


def verify_wav(path: str) -> dict:
    with wave.open(path, "rb") as wf:
        channels = wf.getnchannels()
        sampwidth = wf.getsampwidth()
        framerate = wf.getframerate()
        nframes = wf.getnframes()
        raw = wf.readframes(nframes)

    assert channels == 1, f"{path}: expected mono, got {channels}"
    assert sampwidth == 2, f"{path}: expected 16-bit PCM, got {sampwidth * 8}-bit"
    assert framerate == SAMPLE_RATE, f"{path}: expected {SAMPLE_RATE} Hz, got {framerate}"

    pcm = struct.unpack(f"<{nframes}h", raw)
    dur_s = nframes / framerate
    floats = [x / 32767.0 for x in pcm]
    peak = max(abs(x) for x in floats)
    peak_dbfs = 20.0 * math.log10(max(peak, 1e-12))
    rms = math.sqrt(sum(x * x for x in floats) / max(nframes, 1))
    rms_dbfs = 20.0 * math.log10(max(rms, 1e-12))
    dc_offset = sum(floats) / max(nframes, 1)
    clipped = sum(1 for x in pcm if x >= 32767 or x <= -32767)

    assert 0.05 < dur_s < MAX_DURATION_S, f"{path}: duration {dur_s:.3f}s out of bounds"
    assert clipped == 0, f"{path}: {clipped} clipped samples detected"
    assert peak_dbfs <= -1.0, f"{path}: peak {peak_dbfs:.2f} dBFS exceeds -1.0 dBFS headroom"
    assert rms_dbfs > -40.0, f"{path}: signal too quiet / silent ({rms_dbfs:.2f} dBFS)"
    assert abs(dc_offset) < 0.01, f"{path}: DC offset too high ({dc_offset:.5f})"

    return {
        "file": os.path.basename(path),
        "duration_s": round(dur_s, 3),
        "peak_dbfs": round(peak_dbfs, 2),
        "rms_dbfs": round(rms_dbfs, 2),
        "dc_offset": round(dc_offset, 5),
        "clipped": clipped,
        "bytes": os.path.getsize(path),
    }


def main() -> None:
    out_dir = os.path.dirname(os.path.abspath(__file__))
    print(f"Synthesizing {len(SFX_GENERATORS)} WingBound SFX drafts into {out_dir} ...")
    results = []
    for filename, gen in SFX_GENERATORS:
        path = os.path.join(out_dir, filename)
        samples = gen()
        write_wav(path, samples)
        stats = verify_wav(path)
        results.append(stats)
        print(
            f"  [OK] {stats['file']:20s}  "
            f"dur={stats['duration_s']:5.3f}s  "
            f"peak={stats['peak_dbfs']:6.2f} dBFS  "
            f"rms={stats['rms_dbfs']:6.2f} dBFS  "
            f"clipped={stats['clipped']}  "
            f"size={stats['bytes']:7d} B"
        )

    assert len(results) == 10, f"Expected 10 files, got {len(results)}"
    print(f"\nAll {len(results)} WAV drafts generated and verified (0 clipped, all < {MAX_DURATION_S:.1f}s).")


if __name__ == "__main__":
    main()
