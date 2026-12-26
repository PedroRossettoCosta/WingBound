# Neon queue (Antigravity)

Neon runs in the Antigravity desktop app, off the Maestri canvas. Same task format as `docs/QUEUE.md`.

1. The Producer adds a task here. Pedro tells Neon "new task".
2. Neon works on branch `agent/neon` in its own checkout, commits and pushes, and never touches `main`.
3. Neon writes the result under the task's Log. Pedro tells the Producer "done", and the Producer reviews the branch.

First message for a new Neon session: "Read docs/roles/neon.md and follow it, then do the first ready task in docs/queue/neon.md."

## Queue

Empty.
