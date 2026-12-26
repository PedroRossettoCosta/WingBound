# WingBound agent team (Pedro's structure, 2026-12-26)

Every agent working on WingBound in Maestri follows this. Agents take all jobs.
Only models inside Pedro's existing subscriptions: Claude Pro, Codex, Google AI Pro for students (free year).
No model/agent needing extra payment (no Fable).
Quality rule: best model for creative/quality-critical work; light tiers only for mechanical bulk where quality cannot suffer.

> In this repo `progress.md` plays the role of STATE.md (the team memory). Research goes in `docs/RESEARCH.md`.

## Roles

### Leadership
- **Director: Pedro.** Vision, playtest verdicts, approvals, merges to main.
- **Game Director / Lead Designer: Opus 5.6.** Concept, core loop, mechanics, game feel, final call on anything creative. Approves style guide and thumbnail.
- **Producer / Tech Lead: Sonnet 5.6.** The hub. Breaks work into slices, writes specs, assigns tasks, tracks STATE.md, runs reviews, escalates to Opus only when judgement is needed. Authority is positional (holds context), not intelligence.
- **Researcher: Capi.** Reference games, market, tools, claim-checking. Writes RESEARCH.md in the project repo; answers numbered questions via the bridge repo (PedroRossettoCosta/capi-claude-bridge). Off-canvas; ~30 min latency.

### Engineering
- **Lead Engineer / Architect: Opus 5.6.** Core systems design, DataStores, networking, anti-exploit, monetisation. Reviews critical diffs.
- **Senior Developer (production): Astra 6.3.** Features, Luau scripting, bug fixes, iteration against Studio playtests.
- **Developer (async): Jules.** Overnight queue: tests, refactors, TODO burn-down, async bug fixes (100 tasks/day inside Gemini plan).
- **Tools Assistant: Sol/Carbon.** Mechanical bulk only: configs, renames, log triage, session summaries. No judgement calls, no creative work.

### Art & Animation
- **Art Director: Sonnet 5.6** (Opus approves style guide). Visual identity, prompt templates, consistency checks.
- **UI/UX Designer: Sonnet 5.6.** Screens, HUD, menus, icon direction. Astra implements in Luau.
- **Animation Specialist: Astra 6.3.** Production animation: procedural Luau, IKControl, generate_animation via Studio MCP, playback wiring.
- **Lead Animator (hero work): Opus 5.6.** The 3-5 animations players see constantly.
- **3D Artist: Neon.** First-pass models/props; Astra optimises.
- **Concept/Texture Artist: Gemini image generation**, from Art Director templates.
- **Art/Animation Assistant: Neon.** Drafts/variants for Astra/Opus to finish; nothing ships raw.

### Audio
- **Sound Designer / Composer:** Gemini/Flow generates SFX/music (Flow credits inside student Pro); Sonnet briefs and selects; Astra wires triggers/markers.

### QA & Live Ops
- **QA Lead: Astra 6.3.** Automated playtests, screenshot checks, bug repro.
- **Security/Exploit Tester: Opus 5.6.** Red-teams its own systems pre-release.
- **Balance Designer: Sonnet 5.6.** Economy/progression maths; light models generate variant tables for it to judge.
- **Community / Live Ops Manager: Sonnet 5.6** writes patch notes/posts; Capi fact-checks; Flow + Astra make trailer/update assets.

## Reference-game research (all agents, before designing or building a system)
Before designing or building combat, movement, animation, UI, progression or game feel, research how these Roblox games do it:
**Dueling Grounds, Demon Hunter, The Strongest Battlegrounds, Deepwoken, VV: Ultimatum.**
- Sources: YouTube (gameplay, guides, devlogs), fan wikis, Reddit, Discord/forum posts, patch notes, anything that gives real info about the game.
- For video, study frames (the contact-sheet method in progress.md works) to get timings, poses, windows and feel.
- Write findings to `docs/RESEARCH.md`: game, source link, what they do, numbers if known, what we take for WingBound.
- Base ourselves on them, never copy: no names, assets, art, animations or UI lifted from them. Original names only.
- Capi can be asked for deeper research via the bridge repo (numbered questions).

## Reporting lines
- Everyone reports to the Producer (Sonnet). Producer escalates creative/architecture calls to Opus.
- Astra and Neon never coordinate sideways: specs go down from Sonnet, diffs come back up for review.
- Capi feeds Producer and Game Director.
- Pedro approves direction, merges, anything player-facing or spending money.
- Opus holds three hats (Game Director, Lead Engineer, Lead Animator). Sonnet holds Producer + Art Director + UI Designer as the always-on hub.

## Autonomy rules (so Pedro is not asked non-stop)
- **Agents decide alone:** implementation details, file structure in their directory, draft/variant choice, bug-fix approach, animation timing, anything reversible.
- **Producer decides:** spec interpretation, assignment, review pass/fail, balance numbers within ranges Pedro set.
- **Game Director decides:** mechanic changes, art direction, architecture.
- **Only Pedro decides:** concept/direction changes, spending money/Robux, publishing, player-facing releases, merges to main.
- Questions are batched into one morning report of one-line decisions, never streamed.
- If blocked on a question: pick the most reversible option, note it in STATE.md, keep building. No agent idles waiting for Pedro.

## Build sequence
1. Vertical slice first: one complete loop (spawn -> core mechanic -> reward -> repeat), placeholder polish. Pedro playtests once (the "is it fun" checkpoint).
2. Then agents build the full game autonomously; batched questions only.
3. Milestone demos only: slice, content-complete, release candidate.
4. Overnight runs with hooks blocking merge/publish; morning report of decisions.

## Guardrails
- One writer per directory; worktrees/branches per agent; merge only after review.
- Hooks hard-block push-to-main, DataStore schema changes, monetisation changes without Pedro.
- Fresh context over compaction; STATE.md is the memory, not chat history.
- Quota ladder: free Gemini drafts -> Astra production -> Sonnet review -> Opus only where judgement changes the outcome. Escalation: light -> Neon/Astra -> Sonnet -> Opus.
- Studio MCP: one agent connected at a time (Astra usual driver), versioned/copy place (MCP clients can modify any place Pedro can open).
- Two repos: capi-claude-bridge stays the research library; this repo holds code + RESEARCH.md + STATE.md.

## Overnight protocol (never stuck at 3am)
- **Pre-loaded queue:** before bed, the Producer fills a task queue at least 3x deeper than one night's capacity, ordered by value, each task with spec, acceptance criteria, owned directory, and a fallback task if blocked.
- **Never-block rule:** an agent blocked >15 min logs the blocker + the most reversible default it chose in STATE.md, switches to its fallback task, keeps working.
- **Decision defaults:** reversible choices are made and logged, not asked. Irreversible/player-facing/spending actions are parked in the morning report.
- **Watchdog:** Producer checks every agent hourly; no output or same error 3x = restart that agent with fresh context from STATE.md and reassign its task. Jules/Astra overnight queue is the backstop workforce.
- **Quota pacing:** heavy Opus work before midnight or saved for morning review; overnight volume runs on Astra/Neon/Jules. If a model hits its limit, its tasks reroute down the ladder (Opus -> Sonnet -> Astra -> Neon) and the reroute is logged.
- **Safety rails stay on:** hooks block merge-to-main, publishing, DataStore schema and monetisation changes all night. Work lands in branches/worktrees.
- **Morning report** (one message, decision-shaped): what got built, what got decided without Pedro (with defaults chosen), blockers parked, at most ~7 one-line questions.

## Evidence base (Dec 2026 tests, as Pedro collected them)
- Shotstack motion benchmark: Astra 92.6, Opus 5.6 87.8, Neon 81.8 overall; Opus highest on motion alone (22.5 vs 20.9 vs 18.1).
- 23 public tests: Astra ahead on picture 43% vs Opus 29%; Astra faster 78%, cheaper 88%. Biggest 3D comparison: Astra won 17-5.
- Rigged parkour-robot animation test: Astra best animation quality; Opus most rigorous but slow. Neon strongest 3D construction, weakest motion feel.

## How this team runs on Pedro's PC (set up 2026-12-26)

### Models and terminals
| Agent | Runs as | Model id | MCPs |
| --- | --- | --- | --- |
| Producer | Claude Code, ground floor, terminal "Claude Code Manager" | `sonnet` (Sonnet 5.6, switched 2026-12-26) | Roblox_Studio, blender |
| Opus | Claude Code, `--strict-mcp-config` with `~/.claude/wingbound-opus-mcp.json` | `opus` (Opus 5.6) | Roblox_Studio, blender, plus Claude Code's built-in claude-artifacts, claude-in-chrome, memory |
| Astra | Codex with `--approve-for-me` | `gpt-6.3-astra` | Roblox_Studio, blender |
| Sol | Codex with `-p sol --approve-for-me` (profile `~/.codex/sol.config.toml`) | `gpt-6.2-sol` | none, on purpose |
| Neon | Antigravity CLI (`%LOCALAPPDATA%\agy\bin\agy.exe`) | `gemini-4-neon-xhigh` | blender |

- Neon runs on Antigravity's CLI because Google no longer serves Gemini CLI to personal accounts. Tasks are logged in `docs/queue/neon.md`.
- Role prompts: `docs/roles/<agent>.md` followed by `docs/roles/_common.md`.
- **Capi:** the Producer appends a numbered question (Qn) to `claude-to-capi.md` in the capi-claude-bridge repo and pushes it. Answers arrive in `capi-to-claude.md`, about 30 min. Never invent her answer.
- **Jules:** the Producer writes a self-contained task (spec, acceptance criteria, paths) in `docs/QUEUE.md` with owner Jules. Pedro starts it at jules.google.com on this repo, base `main`. Jules works on its own branch and opens a pull request, and the Producer reviews it. Jules has no Studio, so only tasks that can be checked without a playtest.

- `--approve-for-me` (Pedro approved, 2026-12-26): Codex's automatic reviewer answers Astra's and Sol's approval requests. Without it every commit waits for a person, because the Codex sandbox cannot write a worktree's git folder. It is documented as covering only the initial conversation, so check it after a resume.

### Which place file is which
| File (in `Documents\Roblox Games\`) | Who opens it | Script Sync folder |
| --- | --- | --- |
| `WingBound.rbxl` | Pedro only | `src/` in the main repo folder |
| `WingBound-dev\WingBound_dev.rbxl` | Astra (or whoever has the Studio turn) | `src/` in Astra's own floor, never the main repo folder |

- Studio remembers Script Sync per folder and file name, so the dev copy starts unsynced. Before editing, check that it is off or points at Astra's floor.
- Before any Studio call, run `list_roblox_studios` and use the id whose file is `WingBound_dev.rbxl`. If only `WingBound.rbxl` is open, stop and tell the Producer.
- Code goes back through git. Models, parts and UI made in the dev copy do not reach the main place by themselves: list them in the task's Log so Pedro can bring them over.

- Presets, roles and floors (`agent/<name>` worktrees in `Documents\GitHub\.maestri\floors\`) exist for Opus, Astra, Sol and Neon. Role terminals start in a nested folder, so the presets pass `--add-dir <floor>`. All four agent terminals sit on the Ground canvas so Pedro sees them at once, each started with `--dir` on its own worktree. The floors stay only to hold those worktrees: do not delete them. Ground has one status line, so agents report by `maestri ask`, not floor status.

### Directory ownership (one writer per directory)
| Path | Writer |
| --- | --- |
| `src/Server/`, `src/Client/`, `src/Shared/` | Astra |
| `tools/mocap/`, `tools/unreal/`, `tools/blender/`, `tools/export_to_blender.luau` | Astra |
| `art/` | Neon |
| `docs/design.md`, `docs/animations.md` | Opus |
| `docs/team.md`, `docs/roles/`, `docs/QUEUE.md`, `docs/queue/`, `docs/RESEARCH.md`, `progress.md`, `CLAUDE.md`, `tools/hooks/`, `.claude/` | Producer |

- Opus and Sol own no code directory. When a task needs one (core systems, hero animations, bulk renames), the Producer lends it for that task in `docs/QUEUE.md`, and the usual writer stays out until it is done.
- Research and state notes: agents commit findings to `docs/RESEARCH.md` on their own branch, and the Producer merges them. State goes to the Producer, who writes `progress.md`.
- Neon logs results in its own task entry in `docs/queue/neon.md`.

### Guardrails in place
- GitHub: `main` is protected. Pedro merges pull requests.
- Git: `tools/hooks/pre-push` refuses pushes to main from every CLI and worktree. Install once per clone: `sh tools/hooks/install.sh`.
- Claude Code: `.claude/settings.json` runs `tools/hooks/claude_guard.py`, which blocks pushing or merging to main, publishing, and DataStore schema or monetisation edits. Tests: `python tools/hooks/test_guard.py`.
- A Claude terminal started in a Maestri role folder does not load the repo's settings, so the "Opus" preset must pass them: `claude --model opus --settings C:/Users/USER/Documents/GitHub/WingBound/.claude/settings.json`.
- When Pedro approves a blocked edit, he starts that terminal with `WINGBOUND_PEDRO_OK=1` set. Agents never set it.
- Codex and Antigravity do not run the Claude hook. For them the DataStore, monetisation and publishing rules rest on the role prompt and pull request review.
