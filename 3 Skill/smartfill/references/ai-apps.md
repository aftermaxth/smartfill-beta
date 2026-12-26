# Which AI app runs this

The skill is plain text and Python, so any AI app that can read files and run commands can use it. Where these files say "the AI", that is you. Everything else (rules, steps, the ledger) is the same in every app.
Checked in the makers' own guides on 2026-12-25. Only Claude Code was tried with this skill. Commands change: if one fails, look at the app's guide instead of guessing.

## Put the skill in
Unpack it so that SKILL.md sits in a folder named like the skill, in the place the app reads. The package file is a zip: rename the end to .zip if the computer does not open it.

| App | Folder for skills | 
|---|---|
| Claude Code | `~/.claude/skills/` |
| Claude Desktop, claude.ai | upload the package where the app manages skills |
| Gemini CLI | `~/.agents/skills/` or `~/.gemini/skills/` |
| Codex, ChatGPT desktop app | `~/.agents/skills/` |
| OpenCode (open source, also with local models) | `~/.agents/skills/`, `~/.config/opencode/skills/` or `~/.claude/skills/` |
| Another app | look for "agent skills" in its guide. None: tell it "Read SKILL.md in <folder> and follow it" |
| ChatGPT or Gemini in a browser | no folder of its own found. Give it SKILL.md and the files it names, then work as in "Only a chat window" |

Restart the app, then ask "help me apply to jobs with SmartFill".

## Connect the SmartFill chat link (routes A and B)
It is a standard MCP server, a small program the AI app starts by itself. Get the folder and Node first: references/routes.md, "Setting up SmartFill". Then, with the real path:

| App | How |
|---|---|
| Claude Code | `claude mcp add --scope user smartfill -- node "<folder>/2 Chat link/smartfill-link.mjs"` |
| Claude Desktop | Settings, Extensions, Advanced settings, Install unpacked extension, pick the folder "2 Chat link" |
| Gemini CLI | `gemini mcp add -s user smartfill node "<folder>/2 Chat link/smartfill-link.mjs"` |
| Codex, ChatGPT desktop app | `codex mcp add smartfill -- node "<folder>/2 Chat link/smartfill-link.mjs"`; both share the settings in ~/.codex/config.toml |
| OpenCode | `opencode mcp add smartfill -- node "<folder>/2 Chat link/smartfill-link.mjs"` |
| Another app | add a local (stdio) MCP server: command `node`, one argument, the full path of smartfill-link.mjs |

One app at a time: the link uses one port, and a second app may take it over or fail. Test it with the practice application before a real form.
No link in this app: route C works with every AI, it is copy and paste.

## Only a chat window
No files, no commands: keep profile, run and tracker as tables in the chat and use route C or E. Nothing enforces the steps then, so say so.

## Smaller or local models
- Load one file at a time. `run_state.py next` gives the next step, that is enough to go on.
- One form per turn, at most five answers per call. Run lint_answers.py before every send: small models leave notes and invent details more often.
- No tool calls that work: route C.
- No helper agents: do the worker's part yourself with the text in references/worker.md.
- lint_answers.py reads transcripts of Claude Code only. In other apps write the answers to an answers.json first and check that.

## What the AI may know
The person picked this AI and it works from their profile, so it may hold everything forms ask for: name, address, phone, email, schools, jobs. Use them, do not blank them out or ask again each time. Never in it: passwords, ID, bank and card numbers, one-time codes. Those are typed by the person.
The files stay on their computer. What the AI reads goes to the company behind it, unless the model runs on their own computer.
