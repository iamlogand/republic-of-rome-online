# Republic of Rome Online

An online adaptation of the board game [The Republic of Rome](https://boardgamegeek.com/boardgame/1513/republic-rome). Players control rival factions of Roman senators, cooperating to prevent Rome's collapse while competing to become the most powerful faction — if Rome falls, everyone loses. See `README.md` at the repo root for the regularly updated feature checklist.

## Directories

- **backend** — Django REST API serving game logic and state
- **frontend** — Next.js app providing the player-facing UI
- **rorcli** — CLI tool for querying the original game rules and components

## Republic of Rome rules reference (MCP)

An MCP server called `rorcli` is configured in `.mcp.json`. Use it whenever a task involves the original board game rules, mechanics, or components. Do not use it when the task has no need to consult rules or component data.

### Tools

The MCP server name is `rorcli`. It exposes three tools:

- **list** `{"type": "..."}` — list all components of a type (statesmen, wars, senators, provinces, leaders, concessions, laws, events, intrigue, board)
- **search** `{"term": "..."}` — find sections by keyword or concept; returns ranked glossary, rules, and component hits
- **show** `{"id": "..."}` — fetch a section by id

### Workflow

0. Need all components of a type? Use `list` (e.g. all statesmen, all wars)
1. Don't know the code? Use `search`, then `show` the best hit
2. Check `links_out` to follow cross-references to related rules
3. Component sections describe card properties only — also `search` for the governing rules
