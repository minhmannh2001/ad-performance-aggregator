#!/usr/bin/env python3
"""Export the prompts typed into Claude Code sessions in this repo to PROMPTS.md, verbatim.

Reads this repo's Claude Code transcripts (~/.claude/projects/<repo-dir>/*.jsonl) and
keeps only messages the user typed: tool results and injected context are dropped.

Usage: scripts/export_prompts.py > PROMPTS.md
"""
import json
import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
TRANSCRIPT_DIR = Path.home() / ".claude" / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(REPO_ROOT))
COMMAND = re.compile(r"<command-name>(.*?)</command-name>.*?<command-args>(.*?)</command-args>", re.S)


def typed_text(entry):
    """Return what the user typed, or None if the entry is not a typed prompt."""
    if entry.get("type") != "user" or entry.get("isMeta"):
        return None
    # Injected by Claude Code, not typed: background-task notifications and the summary written after compaction.
    if entry.get("promptSource") == "system" or entry.get("isCompactSummary"):
        return None
    content = entry["message"]["content"]
    if isinstance(content, list):
        if any(part.get("type") == "tool_result" for part in content):
            return None
        content = "\n".join(part["text"] for part in content if part.get("type") == "text")
    if content.startswith(("<local-command-", "<system-reminder>")):
        return None
    command = COMMAND.search(content)
    if command:
        return f"{command[1]} {command[2]}".strip()
    return content.strip() or None


def sessions():
    for path in TRANSCRIPT_DIR.glob("*.jsonl"):
        with path.open(encoding="utf-8") as lines:
            entries = [json.loads(line) for line in lines if line.strip()]
        prompts = [(e["timestamp"], text) for e in entries if (text := typed_text(e))]
        if prompts:
            yield prompts


def main():
    print("# PROMPTS\n\nRaw prompts typed into Claude Code, unedited, in chronological order.\n")
    for prompts in sorted(sessions(), key=lambda s: s[0][0]):
        print(f"## Session started {prompts[0][0]}\n")
        for timestamp, text in prompts:
            print(f"### {timestamp}\n\n````text\n{text}\n````\n")


if __name__ == "__main__":
    main()
