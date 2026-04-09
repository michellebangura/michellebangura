# kombra-notebooklm-mcp

MCP server that interfaces with [Google NotebookLM Enterprise](https://cloud.google.com/resources/notebooklm-enterprise) via the Discovery Engine `v1alpha` API, with Vertex AI Gemini fallback for features the API doesn't yet expose.

## Tools

| # | Tool | Backend | Description |
|---|------|---------|-------------|
| 1 | `create_notebook` | Enterprise API | Create a new notebook with a name and description |
| 2 | `add_source` | Enterprise API | Upload text, a URL, YouTube link, Google Drive doc, or GCS PDF to a notebook |
| 3 | `list_notebooks` | Enterprise API | List all recently viewed notebooks |
| 4 | `list_sources` | Enterprise API | List sources in a specific notebook |
| 5 | `query_notebook` | **Vertex AI Gemini** | Ask a question against all sources in a notebook |
| 6 | `generate_summary` | **Vertex AI Gemini** | Get a structured summary of all sources |

> **Why the fallback?** The NotebookLM Enterprise API (`v1alpha`, as of April 2026) exposes notebook and source CRUD but **does not expose query/chat or summary endpoints**. Tools 5-6 work around this by fetching source metadata (and web-source content where possible), then sending a grounded prompt to Gemini.

## Prerequisites

- **Google Cloud project** with billing enabled
- **NotebookLM Enterprise** — requires Gemini Enterprise Standard or Plus edition. [Setup guide](https://cloud.google.com/gemini/enterprise/notebooklm-enterprise/docs/set-up-notebooklm)
- **Discovery Engine API** enabled on your project
- **Vertex AI API** enabled (for `query_notebook` and `generate_summary`)
- **Service account** with appropriate IAM roles
- Python 3.10+

## Auth Setup

### 1. Create a service account

```bash
# Create the service account
gcloud iam service-accounts create kombra-notebooklm \
    --display-name="Kombra NotebookLM MCP"

# Grant Discovery Engine access (for tools 1-4)
gcloud projects add-iam-policy-binding YOUR_PROJECT_ID \
    --member="serviceAccount:kombra-notebooklm@YOUR_PROJECT_ID.iam.gserviceaccount.com" \
    --role="roles/discoveryengine.editor"

# Grant Vertex AI access (for tools 5-6)
gcloud projects add-iam-policy-binding YOUR_PROJECT_ID \
    --member="serviceAccount:kombra-notebooklm@YOUR_PROJECT_ID.iam.gserviceaccount.com" \
    --role="roles/aiplatform.user"

# Download the key
gcloud iam service-accounts keys create service-account-key.json \
    --iam-account=kombra-notebooklm@YOUR_PROJECT_ID.iam.gserviceaccount.com
```

### 2. Set environment variables

Copy `.env.example` and fill in your values:

```bash
cp .env.example .env
```

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `GOOGLE_APPLICATION_CREDENTIALS` | Yes | — | Path to service account JSON key |
| `GOOGLE_CLOUD_PROJECT` | Yes | — | Project **number** (not ID) |
| `NOTEBOOKLM_LOCATION` | No | `us` | Multi-region: `us`, `eu`, or `global` |
| `VERTEX_AI_LOCATION` | No | `us-central1` | Region for Gemini calls |
| `GEMINI_MODEL` | No | `gemini-2.0-flash` | Gemini model for fallback tools |

> **Project number vs project ID**: The NotebookLM Enterprise API requires the numeric project *number*, not the alphanumeric project ID. Find yours at [IAM & Admin > Settings](https://console.cloud.google.com/iam-admin/settings).

## Installation

```bash
cd kombra-notebooklm-mcp
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Running

### Standalone (stdio)

```bash
source .env  # or export vars manually
python server.py
```

### Claude Code integration

Add to your Claude Code MCP settings (`~/.claude/settings.json` or project `.claude/settings.json`):

```json
{
  "mcpServers": {
    "kombra-notebooklm": {
      "command": "/path/to/kombra-notebooklm-mcp/.venv/bin/python",
      "args": ["/path/to/kombra-notebooklm-mcp/server.py"],
      "env": {
        "GOOGLE_APPLICATION_CREDENTIALS": "/path/to/service-account-key.json",
        "GOOGLE_CLOUD_PROJECT": "123456789012",
        "NOTEBOOKLM_LOCATION": "us",
        "VERTEX_AI_LOCATION": "us-central1"
      }
    }
  }
}
```

Then restart Claude Code. The 6 tools will appear as MCP tools.

## Usage Examples

Once connected via Claude Code, you can use natural language:

```
Create a notebook called "Q2 Research" with description "Market analysis sources"
```
```
Add this URL as a source to notebook abc123: https://example.com/report
```
```
List all my notebooks
```
```
What are the key findings across all sources in notebook abc123?
```
```
Summarize everything in notebook abc123
```

## Source Types for `add_source`

| `source_type` | `content` value | Notes |
|---------------|-----------------|-------|
| `text` | Raw text string | Inline text uploaded directly |
| `url` | Web page URL | NotebookLM reads the page |
| `youtube` | YouTube video URL | Transcribed by NotebookLM |
| `drive_doc` | Google Drive document ID | Service account needs access to the doc |
| `drive_slides` | Google Drive presentation ID | Service account needs access |
| `pdf_gcs` | GCS URI (`gs://bucket/file.pdf`) | PDF stored in Cloud Storage |

## Architecture

```
Claude Code ↔ stdio ↔ server.py
                         │
                         ├─ Tools 1-4 → discoveryengine.googleapis.com (v1alpha)
                         │                NotebookLM Enterprise API
                         │
                         └─ Tools 5-6 → Vertex AI Gemini API
                                         (grounded Q&A / summary fallback)
```

## Caveats

- **Alpha API**: The NotebookLM Enterprise API is `v1alpha`. Request/response schemas may change without notice.
- **Service account auth**: Google's docs show `gcloud auth print-access-token` (user credentials). Service accounts use the same OAuth scopes and should work, but this is slightly off the documented path.
- **Gemini fallback limits**: `query_notebook` and `generate_summary` only have full content for URL sources (fetched on-the-fly). For Drive, YouTube, and PDF sources, only metadata is available to Gemini, which limits answer quality.
- **No streaming**: All tools return complete responses. The Gemini fallback does not stream.

## API Reference

- [NotebookLM Enterprise — Create and manage notebooks (API)](https://cloud.google.com/gemini/enterprise/notebooklm-enterprise/docs/api-notebooks)
- [NotebookLM Enterprise — Add and manage sources (API)](https://cloud.google.com/gemini/enterprise/notebooklm-enterprise/docs/api-notebooks-sources)
- [NotebookLM Enterprise — Setup](https://cloud.google.com/gemini/enterprise/notebooklm-enterprise/docs/set-up-notebooklm)
- [Vertex AI Gemini](https://cloud.google.com/vertex-ai/generative-ai/docs/overview)

## License

MIT
