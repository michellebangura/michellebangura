#!/usr/bin/env python3
"""Manage Google authentication for NotebookLM via persistent browser state."""

import argparse
import json
import shutil
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from patchright.sync_api import sync_playwright

SKILL_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = SKILL_DIR / "data"
BROWSER_STATE_DIR = DATA_DIR / "browser_state"
AUTH_INFO_FILE = DATA_DIR / "auth_info.json"

NOTEBOOKLM_URL = "https://notebooklm.google.com"
LOGIN_TIMEOUT_SECONDS = 600  # 10 minutes


def _save_auth_info(status: str, account: str = "") -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    info = {
        "status": status,
        "account": account,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    AUTH_INFO_FILE.write_text(json.dumps(info, indent=2))


def _load_auth_info() -> dict:
    if not AUTH_INFO_FILE.exists():
        return {"status": "not_configured"}
    return json.loads(AUTH_INFO_FILE.read_text())


# ── Setup ────────────────────────────────────────────────────────────────

def setup_auth(headless: bool = False) -> None:
    """Open Chrome so the user can log into Google. Persist session."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as pw:
        context = pw.chromium.launch_persistent_context(
            user_data_dir=str(BROWSER_STATE_DIR),
            channel="chrome",
            headless=headless,
            args=["--disable-blink-features=AutomationControlled"],
        )
        page = context.pages[0] if context.pages else context.new_page()
        page.goto(NOTEBOOKLM_URL, wait_until="domcontentloaded")

        print(
            "A Chrome window has opened. Please log in to your Google account.\n"
            f"Waiting up to {LOGIN_TIMEOUT_SECONDS // 60} minutes …"
        )

        # Wait until the URL shows the authenticated NotebookLM page
        deadline = time.time() + LOGIN_TIMEOUT_SECONDS
        authenticated = False
        while time.time() < deadline:
            url = page.url
            # After login, the URL changes to the notebooks list
            if "notebooklm.google.com" in url and "/notebook" in url.lower():
                authenticated = True
                break
            # Also detect the main landing when already logged in
            if url.rstrip("/") == NOTEBOOKLM_URL:
                # Check if there's UI indicating logged-in state
                try:
                    page.wait_for_selector(
                        'a[href*="accounts.google.com"], img[data-ogsr-up]',
                        timeout=2000,
                    )
                    authenticated = True
                    break
                except Exception:
                    pass
            time.sleep(2)

        if authenticated:
            # Try to extract account email
            account = ""
            try:
                avatar = page.query_selector('a[href*="accounts.google.com"]')
                if avatar:
                    account = avatar.get_attribute("aria-label") or ""
            except Exception:
                pass
            _save_auth_info("authenticated", account)
            print(f"✓ Authenticated successfully. {account}")
        else:
            _save_auth_info("timeout")
            print("✗ Timed out waiting for login.")

        context.close()


# ── Validate ─────────────────────────────────────────────────────────────

def validate_auth() -> bool:
    """Test if stored browser state can reach NotebookLM."""
    if not BROWSER_STATE_DIR.exists():
        print("✗ No stored browser state. Run: setup")
        return False

    with sync_playwright() as pw:
        context = pw.chromium.launch_persistent_context(
            user_data_dir=str(BROWSER_STATE_DIR),
            channel="chrome",
            headless=True,
            args=["--disable-blink-features=AutomationControlled"],
        )
        page = context.pages[0] if context.pages else context.new_page()
        page.goto(NOTEBOOKLM_URL, wait_until="domcontentloaded")
        time.sleep(3)

        url = page.url
        valid = "accounts.google.com/signin" not in url
        context.close()

    if valid:
        print("✓ Session is valid.")
    else:
        print("✗ Session expired. Run: reauth")
    return valid


# ── Status / Clear / Reauth ─────────────────────────────────────────────

def show_status() -> None:
    info = _load_auth_info()
    status = info.get("status", "unknown")
    account = info.get("account", "")
    ts = info.get("timestamp", "")
    print(f"Status:  {status}")
    if account:
        print(f"Account: {account}")
    if ts:
        print(f"Since:   {ts}")


def clear_auth() -> None:
    if BROWSER_STATE_DIR.exists():
        shutil.rmtree(BROWSER_STATE_DIR)
    if AUTH_INFO_FILE.exists():
        AUTH_INFO_FILE.unlink()
    print("✓ Auth data cleared.")


def reauth() -> None:
    clear_auth()
    setup_auth()


# ── CLI ──────────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(description="NotebookLM auth manager")
    parser.add_argument(
        "command",
        choices=["setup", "status", "validate", "clear", "reauth", "help"],
    )
    parser.add_argument("--headless", action="store_true")
    args = parser.parse_args()

    if args.command == "setup":
        setup_auth(headless=args.headless)
    elif args.command == "status":
        show_status()
    elif args.command == "validate":
        validate_auth()
    elif args.command == "clear":
        clear_auth()
    elif args.command == "reauth":
        reauth()
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
