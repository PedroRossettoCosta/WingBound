# AGENTS.md (Codex and other agents)

You are a Codex (or other) agent working on WingBound: these are your instructions.

1. Read `CLAUDE.md` (project rules: they apply to every agent, not only Claude), `progress.md` (current state = STATE.md) and `docs/team.md` (team structure, your role, autonomy rules, reference-game research, guardrails, skills per role) before doing anything.
2. Use the skills listed in `docs/team.md` > "Skills per role". They are installed in `~/.agents/skills`; if one doesn't load by itself, read its `SKILL.md` in `~/.claude/skills/<name>/`.
3. `main` is protected: never push to main. Work on your own branch; the Producer reviews, Pedro merges through a pull request.
4. Report to the Producer with `maestri ask` when a task is done; run `maestri list` before asking anyone.
