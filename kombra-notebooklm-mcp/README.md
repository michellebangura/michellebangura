# kombra-notebooklm-mcp

Claude Code Skill that queries Google NotebookLM notebooks via browser
automation — source-grounded, citation-backed answers from your documents.

No paid API, no service accounts, no Enterprise SKU. Uses the free consumer
NotebookLM with Patchright (Playwright fork) for human-like browser automation.

Inspired by [PleasePrompto/notebooklm-skill](https://github.com/PleasePrompto/notebooklm-skill).

## How it works

```
You (Claude Code) → ask_question.py → Chrome (automated) → NotebookLM → answer
```

Each query opens a fresh browser session, asks your question, waits for the
response, and returns it. Authentication persists via stored browser state.

## Install as a Claude Code Skill

```bash
mkdir -p ~/.claude/skills
cd ~/.claude/skills
git clone https://github.com/michellebangura/kombra-notebooklm-mcp.git notebooklm
```

The virtual environment and dependencies are auto-installed on first use.

## Setup

### 1. Authenticate with Google

In Claude Code, say:

> "Set up NotebookLM authentication"

Or run manually:

```bash
cd ~/.claude/skills/notebooklm
python scripts/run.py auth_manager.py setup
```

Chrome opens — log into your Google account. Session is saved locally.

### 2. Add notebooks to your library

Share a notebook in NotebookLM (get the share link), then:

> "Add this NotebookLM notebook: https://notebooklm.google.com/notebook/..."

Or manually:

```bash
python scripts/run.py notebook_manager.py add \
  --url "https://notebooklm.google.com/notebook/..." \
  --name "API Docs" \
  --description "REST API reference" \
  --topics "api,rest,endpoints"
```

### 3. Query your notebooks

> "What does my API docs say about authentication?"

Claude picks the right notebook from your library and queries it.

## Usage in Claude Code

Once installed, just talk naturally:

| What you say | What happens |
|---|---|
| "Set up NotebookLM authentication" | Opens Chrome for Google login |
| "Add [link] to my notebooks" | Saves notebook with metadata |
| "Show my notebooks" | Lists your library |
| "Ask my docs about [topic]" | Queries the best-matching notebook |
| "What does [notebook] say about X?" | Queries a specific notebook |

## Requirements

- Python 3.10+
- Google Chrome installed
- Local Claude Code (not web sandbox)
- Documents already uploaded to NotebookLM

## Limitations

- **Local only** — web Claude Code sandbox can't launch browsers
- **Stateless sessions** — each question opens a new browser, no chat history
- **Manual uploads** — you upload docs to NotebookLM yourself via the web UI
- **Shared links** — notebooks must have a share link to be queryable
- **Rate limits** — NotebookLM's free tier has daily query limits

## File structure

```
~/.claude/skills/notebooklm/
├── SKILL.md              # Instructions Claude reads
├── README.md
├── requirements.txt
├── scripts/
│   ├── run.py            # Venv wrapper (always use this)
│   ├── auth_manager.py   # Google login + session persistence
│   ├── notebook_manager.py  # Local notebook library
│   └── ask_question.py   # Query NotebookLM via browser
└── data/                 # Auto-created, gitignored
    ├── library.json      # Your notebook library
    ├── auth_info.json    # Auth status
    └── browser_state/    # Chrome cookies + session
```

## License

MIT
