#!/usr/bin/env python3
"""Local library of NotebookLM notebooks with metadata and search."""

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = SKILL_DIR / "data"
LIBRARY_FILE = DATA_DIR / "library.json"


class NotebookLibrary:
    def __init__(self) -> None:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        self._load()

    # ── Persistence ──────────────────────────────────────────────────

    def _load(self) -> None:
        if LIBRARY_FILE.exists():
            data = json.loads(LIBRARY_FILE.read_text())
        else:
            data = {"notebooks": {}, "active": None}
        self.notebooks: dict = data.get("notebooks", {})
        self.active: str | None = data.get("active")

    def _save(self) -> None:
        LIBRARY_FILE.write_text(
            json.dumps(
                {"notebooks": self.notebooks, "active": self.active},
                indent=2,
            )
        )

    # ── CRUD ─────────────────────────────────────────────────────────

    @staticmethod
    def _make_id(name: str) -> str:
        return name.lower().replace(" ", "-").replace("_", "-")

    def add(
        self,
        url: str,
        name: str,
        description: str = "",
        topics: str = "",
    ) -> str:
        nb_id = self._make_id(name)
        now = datetime.now(timezone.utc).isoformat()
        self.notebooks[nb_id] = {
            "url": url,
            "name": name,
            "description": description,
            "topics": [t.strip() for t in topics.split(",") if t.strip()],
            "created": now,
            "updated": now,
            "use_count": 0,
            "last_used": None,
        }
        if self.active is None:
            self.active = nb_id
        self._save()
        return nb_id

    def remove(self, nb_id: str) -> bool:
        if nb_id not in self.notebooks:
            return False
        del self.notebooks[nb_id]
        if self.active == nb_id:
            self.active = next(iter(self.notebooks), None)
        self._save()
        return True

    def activate(self, nb_id: str) -> bool:
        if nb_id not in self.notebooks:
            return False
        self.active = nb_id
        self._save()
        return True

    def record_use(self, nb_id: str) -> None:
        if nb_id in self.notebooks:
            self.notebooks[nb_id]["use_count"] += 1
            self.notebooks[nb_id]["last_used"] = datetime.now(timezone.utc).isoformat()
            self._save()

    def get(self, nb_id: str) -> dict | None:
        return self.notebooks.get(nb_id)

    def get_active(self) -> tuple[str | None, dict | None]:
        if self.active and self.active in self.notebooks:
            return self.active, self.notebooks[self.active]
        return None, None

    # ── Search ───────────────────────────────────────────────────────

    def search(self, query: str) -> list[tuple[str, dict]]:
        q = query.lower()
        results = []
        for nb_id, nb in self.notebooks.items():
            searchable = " ".join(
                [
                    nb_id,
                    nb.get("name", ""),
                    nb.get("description", ""),
                    " ".join(nb.get("topics", [])),
                ]
            ).lower()
            if q in searchable:
                results.append((nb_id, nb))
        return results

    # ── Display ──────────────────────────────────────────────────────

    def list_all(self) -> None:
        if not self.notebooks:
            print("Library is empty. Add a notebook with: add --url … --name …")
            return
        for nb_id, nb in self.notebooks.items():
            marker = " [active]" if nb_id == self.active else ""
            print(f"  {nb_id}{marker}")
            print(f"    {nb['name']} — {nb.get('description', '')}")
            print(f"    URL: {nb['url']}")
            if nb.get("topics"):
                print(f"    Topics: {', '.join(nb['topics'])}")
            print(f"    Uses: {nb['use_count']}")
            print()

    def stats(self) -> None:
        total = len(self.notebooks)
        all_topics = set()
        for nb in self.notebooks.values():
            all_topics.update(nb.get("topics", []))
        most_used = max(
            self.notebooks.items(),
            key=lambda x: x[1]["use_count"],
            default=(None, None),
        )
        print(f"Notebooks: {total}")
        print(f"Topics:    {len(all_topics)}")
        if most_used[0]:
            print(f"Most used: {most_used[0]} ({most_used[1]['use_count']} uses)")


# ── CLI ──────────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(description="NotebookLM library manager")
    sub = parser.add_subparsers(dest="command")

    add_p = sub.add_parser("add")
    add_p.add_argument("--url", required=True)
    add_p.add_argument("--name", required=True)
    add_p.add_argument("--description", default="")
    add_p.add_argument("--topics", default="")

    sub.add_parser("list")

    search_p = sub.add_parser("search")
    search_p.add_argument("--query", required=True)

    act_p = sub.add_parser("activate")
    act_p.add_argument("--id", required=True)

    rm_p = sub.add_parser("remove")
    rm_p.add_argument("--id", required=True)

    sub.add_parser("stats")

    args = parser.parse_args()
    lib = NotebookLibrary()

    if args.command == "add":
        nb_id = lib.add(args.url, args.name, args.description, args.topics)
        print(f"✓ Added: {nb_id}")
    elif args.command == "list":
        lib.list_all()
    elif args.command == "search":
        results = lib.search(args.query)
        if results:
            for nb_id, nb in results:
                print(f"  {nb_id} — {nb['name']}")
        else:
            print("No matches.")
    elif args.command == "activate":
        if lib.activate(args.id):
            print(f"✓ Active: {args.id}")
        else:
            print(f"✗ Not found: {args.id}")
    elif args.command == "remove":
        if lib.remove(args.id):
            print(f"✓ Removed: {args.id}")
        else:
            print(f"✗ Not found: {args.id}")
    elif args.command == "stats":
        lib.stats()
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
