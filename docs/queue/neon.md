# Neon queue (Antigravity)

Neon runs in Antigravity's CLI (`agy`) on the Maestri canvas. Same task format as `docs/QUEUE.md`.

1. The Producer adds a task here and sends it with `maestri ask "Neon"`.
2. Neon works on branch `agent/neon` in its own checkout, commits and pushes, and never touches `main`.
3. Neon writes the result under the task's Log and reports to the Producer, who reviews the branch.

## Queue

Empty.
