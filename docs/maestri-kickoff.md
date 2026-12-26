# Maestri kickoff prompt (paste into the Producer terminal)

Start the terminal with: `claude --model sonnet` (the Producer is Sonnet 5.6), working folder = this repo.

```
You are the Producer / Tech Lead of the WingBound team (Sonnet 5.6). This is a one-time team setup. Do not start game work yet.

1. READ FIRST: CLAUDE.md, progress.md (= our STATE.md), docs/team.md (Pedro's team structure: roles, reporting lines, autonomy rules, reference-game research, guardrails, overnight protocol; follow it exactly), docs/design.md. Load the maestri, maestri-manager and maestri-workspace skills.

2. TAKE STOCK: run `maestri list`, `maestri preset list`, `maestri role list`, `maestri floor list`. Check which agent CLIs work here: `claude --version`, `codex --version`, `gemini --version`, and which models each offers (`codex --help`, `gemini --help`, their config files). Map the models in docs/team.md to real model ids: Opus 5.6 / Sonnet 5.6 (claude --model), Astra 6.3 and Sol/Carbon (codex), Neon (gemini). If a model in team.md isn't available, use the next one down the quota ladder and tell me.

3. PRESETS: create any missing ones with `maestri preset create` that launch the agent directly (keeps session resume working), e.g. "Opus" = claude --model opus, "Astra" = codex with the Astra model, "Neon" = gemini with the Neon model, "Sol" = codex with the light model.

4. GEMINI: use the Gemini CLI in a Maestri terminal (it is installed and logged in with Pedro's Google AI Pro account). Only if the CLI cannot run here, fall back to Antigravity (desktop app, off-canvas): then Neon's tasks go in docs/queue/neon.md with spec + acceptance criteria + owned directory, Neon works on its own branch, and Pedro relays "new task" / "done" between Antigravity and you. Tell me which way it went.

5. ROLES: create workspace roles from docs/team.md. Combine hats per model as team.md says, one terminal per model, not one per role:
   - "Opus" = Game Director + Lead Engineer + Lead Animator + Security/Exploit Tester (judgement only, saves quota)
   - "Astra" = Senior Developer + Animation Specialist + QA Lead (usual Studio MCP driver)
   - "Neon" = 3D Artist + Art/Animation Assistant + concept/texture drafts (Gemini image gen), SFX/music drafts (Flow)
   - "Sol" = Tools Assistant (mechanical bulk only)
   - You keep Producer + Art Director + UI/UX + Balance + Live Ops.
   Every role prompt must: say "read docs/team.md, progress.md and CLAUDE.md first"; run `maestri list` before asking anyone; report to the Producer with `maestri ask` when a task is done; never coordinate sideways (Astra/Neon); research the reference games (Dueling Grounds, Demon Hunter, The Strongest Battlegrounds, Deepwoken, VV: Ultimatum) via YouTube, wikis, Reddit or any source before designing a system, write findings to docs/RESEARCH.md, never copy; use the installed skills (roblox-*, game-feel, game-ui-ux, rpg, luau-best-practices, anim-*; call list_roblox_skills in Roblox tasks); keep their floor status current; follow the autonomy rules and the never-block rule.
   Off-canvas: Capi (research, via the capi-claude-bridge repo, numbered questions in claude-to-capi.md, never invent her answer) and Jules (async overnight queue on GitHub branches). Note how you hand them work.

6. ISOLATION: one git-isolated floor (worktree + branch) per agent: `maestri floor create "<Agent>" --branch agent/<name>`, recruit each agent onto its own floor. One writer per directory: write the directory ownership into docs/team.md.

7. MCP: give each agent only the connections its role needs. Claude terminals already have Roblox_Studio and blender (user scope). Add to Codex (~/.codex/config.toml): Roblox_Studio (cmd.exe /c "cd /d %LOCALAPPDATA%\Roblox && .\mcp.bat") and blender (uvx mcp-for-blender, full uvx path from `claude mcp list`). Add to Gemini CLI (~/.gemini/settings.json): blender. Back up each config file before editing, and verify each agent can list the tools. Rule: only ONE agent drives Studio MCP at a time (Astra by default) and Studio works on a copy of the place, never the main file.

8. GUARDRAILS: install hooks that work for every agent, not just Claude: a git pre-push hook in the repo that refuses pushes to main, plus Claude Code PreToolUse hooks blocking push/merge to main, publishing, edits to the DataStore schema and monetisation files without Pedro. Test that a push to main is refused. Tell me to turn on GitHub branch protection for main (only I can).

9. STATE FILES: create docs/QUEUE.md (task format: spec, acceptance criteria, owned directory, fallback task, owner), docs/RESEARCH.md, and a morning report template (built / decided without Pedro with defaults / blockers parked / max 7 one-line questions). The Trello board (https://trello.com/b/SXe9yBqj/wingbound) is the backlog; the vertical slice (M1-M5 cards) comes first.

10. RECRUIT AND STOP: recruit Opus, Astra, Neon, Sol with the roles above. Send each one a short hello task: "read the files, restate your role in 3 lines, list the tools/MCPs you can see, report back". Then show me: the team, models, floors, MCPs per agent, anything that didn't work, and at most 5 one-line questions. Wait for my go before any game work.
```
