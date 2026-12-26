# Task queue

The Producer fills this from the Trello board (the backlog: https://trello.com/b/SXe9yBqj/wingbound). Vertical slice first: M1 to M5 cards.
Before a night run it holds at least 3x one night's capacity, highest value first. Only the Producer edits this file.
Neon's tasks go in `docs/queue/neon.md` (Antigravity, relayed by Pedro).

Status: `ready` -> `doing` -> `review` -> `done`, or `parked` (needs Pedro).

## Task format

```
### T-001: <title>  [M?]
- Status: ready
- Owner: Opus | Astra | Neon | Sol | Jules
- Trello: <card name or link>
- Owned directory: <the only paths this task may change>
- Spec: <what to build, with Config numbers and links to docs/RESEARCH.md>
- Acceptance criteria:
  - [ ] <something a playtest, screenshot or test can prove>
- Needs Studio: yes | no   (one Studio driver at a time)
- Fallback task: T-0xx     (switch to it after 15 min blocked)
- Log: <blockers, defaults chosen, result, commit>
```

## Queue

Empty. Waiting for Pedro's go before any game work.
