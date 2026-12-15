#!/usr/bin/env python3
"""Validate local Markdown links and image references without network access."""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

MARKDOWN_FILES = [
    ROOT / "README.md",
    ROOT / "CONTRIBUTING.md",
    ROOT / "SECURITY.md",
    ROOT / "SUPPORT.md",
    ROOT / "GOVERNANCE.md",
    ROOT / "CHANGELOG.md",
    ROOT / "CODE_OF_CONDUCT.md",
    *sorted((ROOT / "docs").rglob("*.md")),
    *sorted((ROOT / ".github").rglob("*.md")),
]

LINK_PATTERNS = [
    re.compile(r'(?:src|href)="([^"]+)"'),
    re.compile(r'!?\[[^\]]*\]\(([^)]+)\)'),
]


def ignored(target: str) -> bool:
    return target.startswith(("http://", "https://", "#", "mailto:"))


def main() -> int:
    missing: list[tuple[str, str]] = []
    checked = 0

    for markdown in MARKDOWN_FILES:
        if not markdown.exists():
            continue
        text = markdown.read_text(encoding="utf-8")
        targets: set[str] = set()
        for pattern in LINK_PATTERNS:
            targets.update(pattern.findall(text))

        for target in sorted(targets):
            if ignored(target):
                continue
            relative = target.split("#", 1)[0].strip()
            if not relative:
                continue
            checked += 1
            resolved = (markdown.parent / relative).resolve()
            if not resolved.exists():
                missing.append((str(markdown.relative_to(ROOT)), target))

    if missing:
        print("Broken local documentation links:")
        for source, target in missing:
            print(f"  {source}: {target}")
        return 1

    print(f"Checked {checked} local documentation links: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
