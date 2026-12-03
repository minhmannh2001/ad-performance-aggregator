import json

import export_prompts


def user(ts, text, **extra):
    return {"type": "user", "timestamp": ts, "message": {"content": text}, **extra}


def assistant(ts, *blocks):
    return {"type": "assistant", "timestamp": ts, "message": {"content": list(blocks)}}


ENTRIES = [
    user("t1", "first prompt"),
    assistant("t1a", {"type": "text", "text": "I will read the file."}, {"type": "tool_use", "name": "Read"}),
    user("t1b", [{"type": "tool_result", "content": "file body"}]),
    user("t1c", "<task-notification>done</task-notification>", promptSource="system"),
    assistant("t1d", {"type": "text", "text": "Done: fixed it."}),
    user("t2", "second prompt"),
    assistant("t2a", {"type": "text", "text": "Answer two"}),
    user("t3", "latest prompt"),
    assistant("t3a", {"type": "text", "text": "Working on it"}),
]


def export(tmp_path, monkeypatch, capsys, summaries, argv=None):
    (tmp_path / "s.jsonl").write_text("".join(json.dumps(e) + "\n" for e in ENTRIES))
    (tmp_path / "summaries.json").write_text(json.dumps(summaries))
    monkeypatch.setattr(export_prompts, "TRANSCRIPT_DIR", tmp_path)
    monkeypatch.setattr(export_prompts, "SUMMARIES", tmp_path / "summaries.json")
    export_prompts.main(argv)
    return capsys.readouterr().out


def test_each_prompt_is_kept_verbatim_with_its_summary(tmp_path, monkeypatch, capsys):
    out = export(tmp_path, monkeypatch, capsys, {"t1": "Fixed the bug."})

    assert "````text\nfirst prompt\n````\n\n> **AI summary:** Fixed the bug.\n" in out
    assert "````text\nsecond prompt\n````\n\n> **AI summary:** " + export_prompts.MISSING in out
    assert "````text\nlatest prompt\n````\n\n> **AI summary:** " + export_prompts.IN_PROGRESS in out
    assert "task-notification" not in out and "file body" not in out


def test_pending_lists_finished_turns_without_a_summary_with_only_assistant_text(tmp_path, monkeypatch, capsys):
    out = export(tmp_path, monkeypatch, capsys, {"t1": "Fixed the bug."}, ["--pending"])

    assert json.loads(out) == [{"timestamp": "t2", "prompt": "second prompt", "replies": "Answer two"}]
    assert json.loads(export(tmp_path, monkeypatch, capsys, {}, ["--pending"]))[0]["replies"] == (
        "I will read the file.\n\nDone: fixed it.")


def test_only_the_newest_turn_across_sessions_counts_as_in_progress(tmp_path, monkeypatch, capsys):
    # A second session that started later but whose only turn is older than the first session's last turn.
    (tmp_path / "other.jsonl").write_text(json.dumps(user("t2b", "side session")) + "\n"
                                          + json.dumps(assistant("t2c", {"type": "text", "text": "Side answer"})) + "\n")
    out = export(tmp_path, monkeypatch, capsys, {}, ["--pending"])

    assert "t2b" in [turn["timestamp"] for turn in json.loads(out)]
    assert "t3" not in [turn["timestamp"] for turn in json.loads(out)]


def test_excluded_sessions_are_not_exported(tmp_path, monkeypatch, capsys):
    (tmp_path / "secret.jsonl").write_text(json.dumps(user("t0", "unrelated work question")) + "\n")
    monkeypatch.setattr(export_prompts, "EXCLUDED_SESSIONS", {"secret": "unrelated"})

    assert "unrelated work question" not in export(tmp_path, monkeypatch, capsys, {})
