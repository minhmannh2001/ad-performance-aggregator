#!/usr/bin/env python3
"""Export the prompts typed into Claude Code sessions to PROMPTS.md, verbatim.

Reads Claude Code transcripts (~/.claude/projects/<project-dir>/*.jsonl) and keeps
only messages the user typed: tool results and injected context are dropped.

Usage: scripts/export_prompts.py PROJECT_DIR [PROJECT_DIR ...] > PROMPTS.md
"""
import json
import re
import sys
from pathlib import Path

TRANSCRIPTS = Path.home() / ".claude" / "projects"
COMMAND = re.compile(r"<command-name>(.*?)</command-name>.*?<command-args>(.*?)</command-args>", re.S)


def transcript_dir(project_dir):
    return TRANSCRIPTS / re.sub(r"[^A-Za-z0-9]", "-", str(Path(project_dir).resolve()))


def typed_text(entry):
    """Return what the user typed, or None if the entry is not a typed prompt."""
    if entry.get("type") != "user" or entry.get("isMeta"):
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


def sessions(project_dirs):
    for project_dir in project_dirs:
        for path in transcript_dir(project_dir).glob("*.jsonl"):
            with path.open(encoding="utf-8") as lines:
                entries = [json.loads(line) for line in lines if line.strip()]
            prompts = [(e["timestamp"], text) for e in entries if (text := typed_text(e))]
            if prompts:
                yield project_dir, prompts


def main(project_dirs):
    print("# PROMPTS\n\nRaw prompts typed into Claude Code, unedited, in chronological order.\n")
    for project_dir, prompts in sorted(sessions(project_dirs), key=lambda s: s[1][0][0]):
        print(f"## Session started {prompts[0][0]} in `{Path(project_dir).name}`\n")
        for timestamp, text in prompts:
            print(f"### {timestamp}\n\n````text\n{text}\n````\n")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    main(sys.argv[1:])
