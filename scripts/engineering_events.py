"""Summarize Codex CLI events without copying prompts or command output to SQLite."""

import json
from pathlib import Path
import shlex


TOKENS = ("input_tokens", "cached_input_tokens", "output_tokens")


def diff_command(task):
    return f"git --no-pager diff --no-ext-diff --no-textconv {task['base']} {task['head']}"


def matches(command, expected):
    """Accept the literal command or its CLI shell wrapper, never a pipeline."""
    if not isinstance(command, str):
        return False
    if command.strip() == expected:
        return True
    try:
        args = shlex.split(command)
    except ValueError:
        return False
    return (len(args) == 3 and Path(args[0]).name in {"sh", "bash", "zsh", "dash"}
            and args[1] in {"-lc", "-c"} and args[2].strip() == expected)


def summarize(log, expected):
    summary = dict(commands=0, command_event=False, inspected=False, completed=False,
                   malformed=False, usage=None)
    with log.open("rb") as stream:
        for line in stream:
            if not line.strip():
                continue
            try:
                event = json.loads(line)
            except (ValueError, RecursionError):
                summary["malformed"] = True
                continue
            if not isinstance(event, dict):
                summary["malformed"] = True
                continue
            kind = event.get("type")
            if summary["completed"] or not isinstance(kind, str):
                summary["malformed"] = True
            if kind == "turn.completed":
                summary["completed"] = True
                usage = event.get("usage")
                if (isinstance(usage, dict)
                        and all(type(usage.get(k)) is int and usage[k] >= 0 for k in TOKENS)
                        and usage["cached_input_tokens"] <= usage["input_tokens"]):
                    summary["usage"] = {k: usage[k] for k in TOKENS}
            elif kind in ("error", "turn.failed"):
                summary["malformed"] = True
            item = event.get("item")
            if kind in ("item.started", "item.completed") and not isinstance(item, dict):
                summary["malformed"] = True
            if not isinstance(item, dict) or item.get("type") != "command_execution":
                continue
            summary["command_event"] = True
            if kind != "item.completed":
                continue
            summary["commands"] += 1
            output = item.get("aggregated_output")
            if (item.get("status") == "completed" and type(item.get("exit_code")) is int
                    and item["exit_code"] == 0 and matches(item.get("command"), expected)
                    and isinstance(output, str) and "diff --git " in output):
                summary["inspected"] = True
    return summary


def record(task, directory, reviewer):
    summary = summarize(directory / "codex.jsonl", diff_command(task))
    (directory / "activity.json").write_text(json.dumps(summary, indent=2))
    role = "review" if reviewer else "develop"
    stats = task.setdefault("activity", {}).setdefault(role, dict(
        invocations=0, commands=0, inspected=0, missing_usage=0, **dict.fromkeys(TOKENS, 0)))
    stats["invocations"] += 1
    stats["commands"] += summary["commands"]
    stats["inspected"] += int(summary["inspected"])
    if summary["usage"] is None:
        stats["missing_usage"] += 1
    else:
        for key in TOKENS:
            stats[key] += summary["usage"][key]
    return summary
