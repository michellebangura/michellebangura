# NotebookLM Research Skill

This skill enables querying Google NotebookLM notebooks directly through
Claude Code, providing source-grounded answers with citations.

## Activation

This skill activates when the user:
- Mentions "NotebookLM" explicitly
- Shares a NotebookLM URL (notebooklm.google.com)
- Asks to query their documents/notebooks
- Says "ask my docs" or "check my notebook"

## Commands

All scripts MUST be run through the `run.py` wrapper, which manages the
virtual environment automatically. The skill directory is:
`~/.claude/skills/notebooklm/`

### Authentication

Before any notebook operation, check auth status:

```bash
python scripts/run.py auth_manager.py status
```

If not authenticated, run setup (opens Chrome for Google login):

```bash
python scripts/run.py auth_manager.py setup
```

Other auth commands:
- `python scripts/run.py auth_manager.py validate` — test stored session
- `python scripts/run.py auth_manager.py clear` — remove stored auth
- `python scripts/run.py auth_manager.py reauth` — clear + re-setup

### Notebook Library

Add a notebook (must be a shared NotebookLM link):

```bash
python scripts/run.py notebook_manager.py add \
  --url "https://notebooklm.google.com/notebook/..." \
  --name "Project Docs" \
  --description "API documentation for the project" \
  --topics "api,docs,reference"
```

List all notebooks:

```bash
python scripts/run.py notebook_manager.py list
```

Search notebooks:

```bash
python scripts/run.py notebook_manager.py search --query "api"
```

Set active notebook:

```bash
python scripts/run.py notebook_manager.py activate --id "project-docs"
```

Remove a notebook:

```bash
python scripts/run.py notebook_manager.py remove --id "project-docs"
```

### Querying

Ask a question against a specific notebook:

```bash
python scripts/run.py ask_question.py \
  --question "What are the authentication requirements?" \
  --notebook-url "https://notebooklm.google.com/notebook/..."
```

Or use a library notebook by ID:

```bash
python scripts/run.py ask_question.py \
  --question "What are the authentication requirements?" \
  --notebook-id "project-docs"
```

Or query the active notebook:

```bash
python scripts/run.py ask_question.py \
  --question "What are the authentication requirements?"
```

## Workflow

1. ALWAYS check auth status first
2. If not authenticated, run setup and wait for user to complete Google login
3. Add notebooks to library with descriptive metadata and topics
4. When user asks a question, pick the most relevant notebook from the library
5. Run the query and return the answer
6. Ask: "Is that ALL you need to know? I can ask follow-up questions — each
   one opens a fresh browser session so be specific about what else you need."

## Important Notes

- Each question opens a NEW browser session (no chat history carries over)
- Encourage users to ask thorough, specific questions
- Notebooks must be shared (public link) to be queryable
- Users must upload their documents to NotebookLM manually first
- This skill only works in local Claude Code (not web sandbox)
- Never call scripts directly — always use `scripts/run.py` wrapper
