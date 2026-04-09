#!/usr/bin/env python3
"""Ask a question against a NotebookLM notebook via browser automation."""

import argparse
import json
import random
import re
import sys
import time
from pathlib import Path

from patchright.sync_api import sync_playwright

SKILL_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = SKILL_DIR / "data"
BROWSER_STATE_DIR = DATA_DIR / "browser_state"
AUTH_INFO_FILE = DATA_DIR / "auth_info.json"

RESPONSE_TIMEOUT = 120  # seconds
STABILITY_CHECKS = 3    # consecutive identical reads before accepting


def _check_auth() -> bool:
    if not AUTH_INFO_FILE.exists():
        return False
    info = json.loads(AUTH_INFO_FILE.read_text())
    return info.get("status") == "authenticated"


def _human_type(page, selector: str, text: str) -> None:
    """Type with random delays to mimic human input."""
    element = page.locator(selector)
    element.click()
    for char in text:
        element.press_sequentially(char, delay=random.randint(30, 80))


def _wait_for_answer(page) -> str:
    """Poll the page until the answer stabilises or we time out."""
    # Possible selectors for the response area (NotebookLM's UI may vary)
    response_selectors = [
        "div.response-content",
        "div.chat-response",
        "div[data-message-role='model']",
        ".response-container markdown-renderer",
        "div.markdown-content",
    ]

    deadline = time.time() + RESPONSE_TIMEOUT
    last_text = ""
    stable_count = 0

    while time.time() < deadline:
        # Check if still "thinking"
        thinking = page.locator("div.thinking-message, div.loading-indicator")
        if thinking.count() > 0:
            time.sleep(1)
            continue

        # Try each response selector
        current_text = ""
        for sel in response_selectors:
            els = page.locator(sel)
            if els.count() > 0:
                texts = []
                for i in range(els.count()):
                    t = els.nth(i).inner_text()
                    if t.strip():
                        texts.append(t.strip())
                if texts:
                    current_text = texts[-1]  # latest response
                    break

        if not current_text:
            time.sleep(1)
            continue

        if current_text == last_text:
            stable_count += 1
            if stable_count >= STABILITY_CHECKS:
                return current_text
        else:
            stable_count = 0
            last_text = current_text

        time.sleep(1)

    return last_text or "(No response received within timeout.)"


def ask_notebooklm(question: str, notebook_url: str) -> str:
    """Open Chrome, navigate to notebook, ask question, return answer."""
    with sync_playwright() as pw:
        context = pw.chromium.launch_persistent_context(
            user_data_dir=str(BROWSER_STATE_DIR),
            channel="chrome",
            headless=True,
            args=["--disable-blink-features=AutomationControlled"],
        )
        page = context.pages[0] if context.pages else context.new_page()

        # Navigate to notebook
        page.goto(notebook_url, wait_until="domcontentloaded")
        time.sleep(3)

        # Check if redirected to login
        if "accounts.google.com" in page.url:
            context.close()
            return (
                "⚠️ Session expired. Please re-authenticate:\n"
                "  python scripts/run.py auth_manager.py reauth"
            )

        # Find the query input and type the question
        input_selectors = [
            'textarea[aria-label*="query"]',
            'textarea[placeholder*="Ask"]',
            "textarea.query-input",
            'div[contenteditable="true"]',
            "textarea",
        ]

        typed = False
        for sel in input_selectors:
            try:
                el = page.locator(sel).first
                if el.is_visible(timeout=3000):
                    el.click()
                    el.fill("")
                    _human_type(page, sel, question)
                    typed = True
                    break
            except Exception:
                continue

        if not typed:
            context.close()
            return "⚠️ Could not find the query input on the page."

        # Submit (Enter key)
        page.keyboard.press("Enter")
        time.sleep(2)

        # Wait for response
        answer = _wait_for_answer(page)

        context.close()
        return answer


def main() -> None:
    parser = argparse.ArgumentParser(description="Query a NotebookLM notebook")
    parser.add_argument("--question", "-q", required=True, help="Question to ask")
    parser.add_argument("--notebook-url", help="Direct NotebookLM share URL")
    parser.add_argument("--notebook-id", help="Library notebook ID")
    args = parser.parse_args()

    if not _check_auth():
        print("⚠️ Not authenticated. Run: python scripts/run.py auth_manager.py setup")
        sys.exit(1)

    # Resolve notebook URL
    notebook_url = args.notebook_url
    notebook_id = args.notebook_id

    if not notebook_url:
        # Import library to resolve ID or active notebook
        from notebook_manager import NotebookLibrary

        lib = NotebookLibrary()

        if notebook_id:
            nb = lib.get(notebook_id)
            if not nb:
                print(f"⚠️ Notebook not found: {notebook_id}")
                sys.exit(1)
            notebook_url = nb["url"]
            lib.record_use(notebook_id)
        else:
            active_id, active_nb = lib.get_active()
            if not active_nb:
                print("⚠️ No active notebook. Specify --notebook-url or --notebook-id")
                sys.exit(1)
            notebook_url = active_nb["url"]
            notebook_id = active_id
            lib.record_use(active_id)

    answer = ask_notebooklm(args.question, notebook_url)

    print("\n--- NotebookLM Answer ---\n")
    print(answer)
    print(
        "\n---\n"
        "Is that ALL you need to know? I can ask follow-up questions — "
        "since each question opens a new browser session, be specific "
        "about what else you need."
    )


if __name__ == "__main__":
    main()
