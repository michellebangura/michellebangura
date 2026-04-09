"""
kombra-notebooklm-mcp — MCP server for Google NotebookLM Enterprise

Provides 6 tools for Claude Code:
  1. create_notebook   — Create a new notebook (Enterprise API)
  2. add_source        — Upload text / URL / YouTube / Drive doc (Enterprise API)
  3. list_notebooks    — List recently viewed notebooks (Enterprise API)
  4. list_sources      — List sources in a notebook (Enterprise API)
  5. query_notebook    — Ask a question against sources (Vertex AI Gemini fallback)
  6. generate_summary  — Summarize all sources (Vertex AI Gemini fallback)

The NotebookLM Enterprise API (v1alpha) on discoveryengine.googleapis.com
covers tools 1-4.  Tools 5-6 use Vertex AI Gemini because the public API
does not yet expose query/chat or summary endpoints.

Auth: Google Cloud service account via GOOGLE_APPLICATION_CREDENTIALS.
"""

import json
import logging
import os
from typing import Optional

import requests as http_requests
from google.auth.transport.requests import Request as AuthRequest
from google.oauth2 import service_account
from mcp.server.fastmcp import FastMCP

# ---------------------------------------------------------------------------
# Optional: Vertex AI for query / summary fallback
# ---------------------------------------------------------------------------
try:
    import vertexai
    from vertexai.generative_models import GenerativeModel

    HAS_VERTEXAI = True
except ImportError:
    HAS_VERTEXAI = False

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("kombra-notebooklm")

# ---------------------------------------------------------------------------
# Configuration (all from environment variables)
# ---------------------------------------------------------------------------
CREDENTIALS_PATH = os.environ.get("GOOGLE_APPLICATION_CREDENTIALS", "")
PROJECT_NUMBER = os.environ.get("GOOGLE_CLOUD_PROJECT", "")
LOCATION = os.environ.get("NOTEBOOKLM_LOCATION", "us")
VERTEX_LOCATION = os.environ.get("VERTEX_AI_LOCATION", "us-central1")
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.0-flash")

SCOPES = ["https://www.googleapis.com/auth/cloud-platform"]

BASE_URL = f"https://{LOCATION}-discoveryengine.googleapis.com/v1alpha"
PARENT = f"projects/{PROJECT_NUMBER}/locations/{LOCATION}"

# ---------------------------------------------------------------------------
# Auth helpers
# ---------------------------------------------------------------------------
_credentials: Optional[service_account.Credentials] = None


def _get_credentials() -> service_account.Credentials:
    global _credentials
    if _credentials is None:
        if not CREDENTIALS_PATH:
            raise RuntimeError(
                "GOOGLE_APPLICATION_CREDENTIALS env var is not set. "
                "Point it at your service-account JSON key file."
            )
        _credentials = service_account.Credentials.from_service_account_file(
            CREDENTIALS_PATH, scopes=SCOPES
        )
    if not _credentials.valid or _credentials.expired:
        _credentials.refresh(AuthRequest())
    return _credentials


def _headers() -> dict:
    creds = _get_credentials()
    return {
        "Authorization": f"Bearer {creds.token}",
        "Content-Type": "application/json",
    }


def _api_url(path: str) -> str:
    """Build a full Discovery Engine v1alpha URL."""
    return f"{BASE_URL}/{PARENT}/{path.lstrip('/')}"


# ---------------------------------------------------------------------------
# Low-level API helpers
# ---------------------------------------------------------------------------
def _post(path: str, body: dict) -> dict:
    url = _api_url(path)
    resp = http_requests.post(url, headers=_headers(), json=body, timeout=60)
    resp.raise_for_status()
    return resp.json()


def _get(path: str, params: Optional[dict] = None) -> dict:
    url = _api_url(path)
    resp = http_requests.get(url, headers=_headers(), params=params, timeout=60)
    resp.raise_for_status()
    return resp.json()


def _delete(path: str) -> dict:
    url = _api_url(path)
    resp = http_requests.delete(url, headers=_headers(), timeout=60)
    resp.raise_for_status()
    return resp.json() if resp.content else {"status": "deleted"}


# ---------------------------------------------------------------------------
# Vertex AI Gemini helper
# ---------------------------------------------------------------------------
_vertexai_initialized = False


def _init_vertexai():
    global _vertexai_initialized
    if not _vertexai_initialized:
        vertexai.init(
            project=PROJECT_NUMBER,
            location=VERTEX_LOCATION,
            credentials=_get_credentials(),
        )
        _vertexai_initialized = True


def _fetch_source_context(notebook_id: str) -> tuple[list[dict], str]:
    """Fetch sources for a notebook and attempt to gather readable content.

    Returns (source_list, combined_context_string).
    For URL sources we try to fetch the page text; for others we include
    whatever metadata the API returns.
    """
    data = _get(f"notebooks/{notebook_id}/sources")
    sources = data.get("sources", data.get("notebookSources", []))

    parts: list[str] = []
    for src in sources:
        title = src.get("displayName", src.get("title", "Untitled"))
        uri = src.get("uri", "")
        snippet = src.get("snippet", "")

        # Try to fetch content for URL sources
        content_text = ""
        if uri and uri.startswith("http"):
            try:
                page = http_requests.get(uri, timeout=15, headers={"User-Agent": "kombra-notebooklm-mcp"})
                if page.ok and "text/html" in page.headers.get("content-type", ""):
                    # Rough text extraction — strip tags
                    import re

                    raw = re.sub(r"<[^>]+>", " ", page.text)
                    raw = re.sub(r"\s+", " ", raw).strip()
                    content_text = raw[:8000]  # cap per source
            except Exception:
                pass

        block = f"### {title}"
        if uri:
            block += f"\nURI: {uri}"
        if snippet:
            block += f"\nSnippet: {snippet}"
        if content_text:
            block += f"\nContent:\n{content_text}"
        parts.append(block)

    context = "\n\n---\n\n".join(parts) if parts else "(No sources found in this notebook.)"
    return sources, context


# ---------------------------------------------------------------------------
# MCP Server
# ---------------------------------------------------------------------------
app = FastMCP(
    "kombra-notebooklm",
    instructions=(
        "MCP server for Google NotebookLM Enterprise. "
        "Tools 1-4 hit the real v1alpha API; tools 5-6 use Vertex AI Gemini "
        "as a fallback because the public API doesn't expose query/summary yet."
    ),
)


# ---- Tool 1: create_notebook ------------------------------------------------
@app.tool()
async def create_notebook(name: str, description: str = "") -> str:
    """Create a new NotebookLM Enterprise notebook.

    Args:
        name: The notebook title.
        description: Optional description (appended to the title since the
                     v1alpha API only exposes a title field).
    """
    title = f"{name} — {description}" if description else name
    result = _post("notebooks", {"title": title})
    return json.dumps(result, indent=2)


# ---- Tool 2: add_source -----------------------------------------------------
@app.tool()
async def add_source(
    notebook_id: str,
    source_type: str,
    content: str,
    title: str = "",
) -> str:
    """Add a source to a NotebookLM notebook.

    Args:
        notebook_id: The notebook ID (from create_notebook or list_notebooks).
        source_type: One of 'text', 'url', 'youtube', 'drive_doc',
                     'drive_slides', 'pdf_gcs'.
        content: Depends on source_type —
                 text: the raw text string,
                 url: a web page URL,
                 youtube: a YouTube video URL,
                 drive_doc: a Google Drive document ID,
                 drive_slides: a Google Drive presentation ID,
                 pdf_gcs: a GCS URI (gs://bucket/path.pdf).
        title: Optional display name for the source.
    """
    user_content: dict = {}

    if source_type == "text":
        user_content = {
            "rawContent": content,
            "displayName": title or "Text source",
        }
    elif source_type == "url":
        user_content = {"uri": content}
    elif source_type == "youtube":
        user_content = {"uri": content}
    elif source_type == "drive_doc":
        user_content = {
            "documentId": content,
            "mimeType": "application/vnd.google-apps.document",
        }
    elif source_type == "drive_slides":
        user_content = {
            "documentId": content,
            "mimeType": "application/vnd.google-apps.presentation",
        }
    elif source_type == "pdf_gcs":
        user_content = {"uri": content}
    else:
        return json.dumps(
            {
                "error": f"Unsupported source_type '{source_type}'.",
                "supported": ["text", "url", "youtube", "drive_doc", "drive_slides", "pdf_gcs"],
            }
        )

    if title and "displayName" not in user_content:
        user_content["displayName"] = title

    result = _post(
        f"notebooks/{notebook_id}/sources:batchCreate",
        {"userContents": [user_content]},
    )
    return json.dumps(result, indent=2)


# ---- Tool 3: query_notebook -------------------------------------------------
@app.tool()
async def query_notebook(notebook_id: str, question: str) -> str:
    """Ask a question against all sources in a notebook.

    IMPORTANT: The NotebookLM Enterprise v1alpha API does not expose a
    query/chat endpoint.  This tool falls back to Vertex AI Gemini —
    it fetches notebook source metadata (and web-source content where
    possible), then sends a grounded question to Gemini.

    Args:
        notebook_id: The notebook ID.
        question: The question to ask.
    """
    if not HAS_VERTEXAI:
        return json.dumps(
            {
                "error": "google-cloud-aiplatform is not installed.",
                "fix": "pip install google-cloud-aiplatform",
            }
        )

    _init_vertexai()
    sources, context = _fetch_source_context(notebook_id)

    model = GenerativeModel(GEMINI_MODEL)
    prompt = (
        "You are a research assistant. Answer the question using ONLY the "
        "notebook sources below. Cite the source title when possible. If the "
        "sources don't contain enough information, say so.\n\n"
        f"SOURCES:\n{context}\n\n"
        f"QUESTION: {question}\n\n"
        "ANSWER:"
    )
    response = model.generate_content(prompt)

    return json.dumps(
        {
            "answer": response.text,
            "sources_used": len(sources),
            "note": (
                "Generated via Vertex AI Gemini fallback. The NotebookLM "
                "Enterprise API does not yet expose a query endpoint."
            ),
        },
        indent=2,
    )


# ---- Tool 4: generate_summary -----------------------------------------------
@app.tool()
async def generate_summary(notebook_id: str) -> str:
    """Generate a structured summary of all sources in a notebook.

    IMPORTANT: Uses Vertex AI Gemini as a fallback — the NotebookLM
    Enterprise v1alpha API does not expose a summary endpoint.

    Args:
        notebook_id: The notebook ID.
    """
    if not HAS_VERTEXAI:
        return json.dumps(
            {
                "error": "google-cloud-aiplatform is not installed.",
                "fix": "pip install google-cloud-aiplatform",
            }
        )

    _init_vertexai()
    sources, context = _fetch_source_context(notebook_id)

    model = GenerativeModel(GEMINI_MODEL)
    prompt = (
        "You are a research assistant. Create a structured summary of the "
        "notebook sources below. Include:\n"
        "1. **Key Topics** — the main subjects covered\n"
        "2. **Main Themes** — recurring ideas or arguments\n"
        "3. **Important Details** — specific facts, figures, or quotes\n"
        "4. **Connections** — how the sources relate to each other\n\n"
        f"SOURCES:\n{context}\n\n"
        "STRUCTURED SUMMARY:"
    )
    response = model.generate_content(prompt)

    return json.dumps(
        {
            "summary": response.text,
            "sources_used": len(sources),
            "note": (
                "Generated via Vertex AI Gemini fallback. The NotebookLM "
                "Enterprise API does not yet expose a summary endpoint."
            ),
        },
        indent=2,
    )


# ---- Tool 5: list_notebooks -------------------------------------------------
@app.tool()
async def list_notebooks(page_size: int = 50) -> str:
    """List recently viewed NotebookLM Enterprise notebooks.

    Args:
        page_size: Max notebooks to return (default 50, API max 500).
    """
    result = _get("notebooks:listRecentlyViewed", {"pageSize": page_size})
    return json.dumps(result, indent=2)


# ---- Tool 6: list_sources ---------------------------------------------------
@app.tool()
async def list_sources(notebook_id: str) -> str:
    """List all sources in a specific notebook.

    Args:
        notebook_id: The notebook ID.
    """
    result = _get(f"notebooks/{notebook_id}/sources")
    return json.dumps(result, indent=2)


# ---------------------------------------------------------------------------
# Entrypoint
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    if not PROJECT_NUMBER:
        logger.warning(
            "GOOGLE_CLOUD_PROJECT is not set — API calls will fail. "
            "See README.md for setup instructions."
        )
    app.run()
