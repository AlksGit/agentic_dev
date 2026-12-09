---
name: status
description: Shows where the agentic project stands - tasks in progress, questions waiting for the user, the runner, the next command. Use when the user asks where things are, what is going on, what the runner is doing, or "on en est où".
model: haiku
---

# Où en est le projet

1. Run `agentic status` and show its lines as they are, in a code block.
2. When the user asked about something precise (a task, the runner, a question), add at most
   three lines from `agentic export` or the task file. Otherwise add nothing.
3. Keep its last line, `Maintenant : …`, as your last line.

Answer in French. Read only: never write a file, never run a command that changes the project.
No `.claude/agentic.json`: say the project is not set up and give `/agentic:init`.
A source that cannot be read (a remote, the issue host): say it is unreachable, never show it
as empty.
