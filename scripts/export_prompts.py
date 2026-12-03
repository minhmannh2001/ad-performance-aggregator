#!/usr/bin/env python3
"""Export the prompts typed into Claude Code sessions in this repo to PROMPTS.md, verbatim, each followed by a
short summary of what the assistant did in that turn.

Reads this repo's Claude Code transcripts (~/.claude/projects/<repo-dir>/*.jsonl) and keeps only messages the user
typed: tool results and injected context are dropped. Prompts are never altered.

Summaries live in scripts/prompt_summaries.json (prompt timestamp -> summary). They are written by Claude Code in
a session of this repo from the assistant's text replies: `--pending` prints the turns that still lack one.

Usage: scripts/export_prompts.py > PROMPTS.md
       scripts/export_prompts.py --pending      # turns without a summary, as JSON
"""
import json
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
TRANSCRIPT_DIR = Path.home() / ".claude" / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(REPO_ROOT))
SUMMARIES = Path(__file__).resolve().parent / "prompt_summaries.json"
# Sessions run in this directory but unrelated to the challenge (not exported). Session id -> why.
EXCLUDED_SESSIONS = {
    "933ace90-1ce6-43cd-8840-6e91f8fa034b": "unrelated question about a work cloud project",
}
COMMAND = re.compile(r"<command-name>(.*?)</command-name>.*?<command-args>(.*?)</command-args>", re.S)
IN_PROGRESS = "(turn still in progress when this file was exported)"
NO_REPLY = "(no text reply in this turn)"
MISSING = "(no summary yet: run with --pending and add one)"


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


def reply_text(entry):
    """Return the assistant's text in this entry ('' for tool calls, thinking, or non-assistant entries)."""
    if entry.get("type") != "assistant":
        return ""
    content = entry["message"]["content"]
    if isinstance(content, str):
        return content
    return "\n".join(part["text"] for part in content if part.get("type") == "text")


def sessions():
    """Yield each session as a list of turns: (timestamp, prompt, the assistant's text replies until the next prompt)."""
    for path in TRANSCRIPT_DIR.glob("*.jsonl"):
        if path.stem in EXCLUDED_SESSIONS:
            continue
        with path.open(encoding="utf-8") as lines:
            entries = [json.loads(line) for line in lines if line.strip()]
        turns = []
        for entry in entries:
            if text := typed_text(entry):
                turns.append([entry["timestamp"], text, []])
            elif turns and (reply := reply_text(entry).strip()):
                turns[-1][2].append(reply)
        if turns:
            yield [(timestamp, prompt, "\n\n".join(replies)) for timestamp, prompt, replies in turns]


def main(argv=None):
    ordered = sorted(sessions(), key=lambda turns: turns[0][0])
    summaries = json.loads(SUMMARIES.read_text()) if SUMMARIES.exists() else {}
    last_turn = max((t for turns in ordered for t, _, _ in turns), default=None)  # its replies may still be coming

    if argv == ["--pending"]:
        pending = [{"timestamp": t, "prompt": p, "replies": r} for turns in ordered for t, p, r in turns
                   if r and t != last_turn and t not in summaries]
        print(json.dumps(pending, indent=1, ensure_ascii=False))
        return

    print("# PROMPTS\n\nRaw prompts typed into Claude Code, unedited, in chronological order. Under each prompt, a "
          "short summary of the assistant's reply, written by Claude Code from the session transcript (not part of "
          "the prompt).\n")
    for turns in ordered:
        print(f"## Session started {turns[0][0]}\n")
        for timestamp, prompt, replies in turns:
            if timestamp == last_turn:
                summary = IN_PROGRESS
            elif not replies:
                summary = NO_REPLY
            else:
                summary = summaries.get(timestamp, MISSING)
            print(f"### {timestamp}\n\n````text\n{prompt}\n````\n\n> **AI summary:** {summary}\n")


if __name__ == "__main__":
    main(sys.argv[1:])
