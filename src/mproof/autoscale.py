"""Zero-config auto-tiering based on git diff and Swift type fan-out."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

TYPE_DECL_RE = re.compile(
    r"^\s*(?:public\s+|internal\s+|private\s+|fileprivate\s+|final\s+|@MainActor\s+)*"
    r"(?:struct|enum|class|actor)\s+([A-Z][A-Za-z0-9_]*)"
)


def _is_non_test_swift_file(path: str) -> bool:
    if not path.endswith(".swift"):
        return False
    parts = path.replace("\\", "/").split("/")
    if any("Tests" in p or p.endswith("Tests.swift") for p in parts):
        return False
    return True


def _is_ui_swift_file(path: str, text: str) -> bool:
    if "import SwiftUI" in text or "import UIKit" in text:
        return True
    parts = set(path.replace("\\", "/").split("/"))
    if parts & {"Views", "Components", "Theme", "Screens"}:
        return True
    return path.endswith(("View.swift", "Sheet.swift", "Card.swift"))


def extract_swift_type_names(text: str) -> list[str]:
    names: list[str] = []
    for line in text.splitlines():
        m = TYPE_DECL_RE.match(line)
        if m:
            names.append(m.group(1))
    return names


def _git(cwd: Path, *args: str) -> str:
    proc = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    if proc.returncode != 0:
        return ""
    return proc.stdout


def determine_auto_scale(cwd: Path, shot_count: int) -> tuple[str, str]:
    numstat = _git(cwd, "diff", "HEAD", "--numstat") or _git(cwd, "diff", "--numstat")
    status = _git(cwd, "status", "--porcelain")

    swift_files: set[str] = set()
    new_swift_files: set[str] = set()
    changed_lines = 0

    for line in numstat.splitlines():
        parts = line.split("\t")
        if len(parts) < 3:
            continue
        added, deleted, rel = parts[0], parts[1], parts[2]
        if not _is_non_test_swift_file(rel):
            continue
        swift_files.add(rel)
        if added.isdigit():
            changed_lines += int(added)
        if deleted.isdigit():
            changed_lines += int(deleted)

    for line in status.splitlines():
        if len(line) < 4:
            continue
        code = line[:2]
        rel = line[3:].strip()
        if not _is_non_test_swift_file(rel):
            continue
        swift_files.add(rel)
        if "?" in code or "A" in code:
            new_swift_files.add(rel)

    ui_files: set[str] = set()
    symbol_sources: dict[str, set[str]] = {}
    for rel in sorted(swift_files):
        full_path = cwd / rel
        if not full_path.is_file():
            continue
        try:
            text = full_path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        if _is_ui_swift_file(rel, text):
            ui_files.add(rel)
        for symbol in extract_swift_type_names(text):
            symbol_sources.setdefault(symbol, set()).add(rel)

    max_fanout = 0
    fanout_symbol: str | None = None
    if symbol_sources:
        symbols = sorted(symbol_sources)
        ere_pattern = "|".join(re.escape(s) for s in symbols)
        word_re = re.compile(r"\b(" + ere_pattern + r")\b")
        grep_out = _git(cwd, "grep", "-n", "-E", ere_pattern, "--", "*.swift")
        refs_by_symbol: dict[str, set[str]] = {s: set() for s in symbols}
        for line in grep_out.splitlines():
            parts = line.split(":", 2)
            if len(parts) < 3:
                continue
            ref_path, _, content = parts
            if not _is_non_test_swift_file(ref_path):
                continue
            for matched_sym in word_re.findall(content):
                sources = symbol_sources.get(matched_sym)
                if sources is None or ref_path in sources:
                    continue
                refs_by_symbol[matched_sym].add(ref_path)
        for symbol, refs in refs_by_symbol.items():
            if len(refs) > max_fanout:
                max_fanout = len(refs)
                fanout_symbol = symbol

    new_ui_files = new_swift_files & ui_files
    file_summary = (
        f"{len(ui_files)} UI / {len(swift_files)} Swift files changed"
        if len(ui_files) != len(swift_files)
        else f"{len(swift_files)} Swift file(s) changed"
    )

    if shot_count >= 3 or len(ui_files) >= 3 or max_fanout >= 3:
        reasons: list[str] = []
        if shot_count >= 3:
            reasons.append(f"{shot_count} shots requested")
        if len(ui_files) >= 3:
            reasons.append(file_summary)
        if max_fanout >= 3 and fanout_symbol:
            reasons.append(f"{fanout_symbol} referenced by {max_fanout} files")
        return "full", "; ".join(reasons)

    if shot_count == 2 or len(ui_files) == 2 or changed_lines > 40 or len(new_ui_files) >= 1:
        reasons = []
        if shot_count == 2:
            reasons.append("2 shots requested")
        if len(ui_files) == 2:
            reasons.append(file_summary)
        if changed_lines > 40:
            reasons.append(f"{changed_lines} lines changed")
        if len(new_ui_files) >= 1:
            reasons.append(f"{len(new_ui_files)} new UI file(s)")
        return "standard", "; ".join(reasons)

    summary = f"{file_summary}, {changed_lines} lines changed"
    return "quick", summary
