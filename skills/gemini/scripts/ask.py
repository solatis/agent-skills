#!/usr/bin/env python3
"""Asks Gemini for a second opinion through agy, read-only, and prints its answer.

The brief comes on stdin; the answer goes to stdout, after one line naming
the model, effort and session, and one line naming the saved answer:

    ask.py [--model M] [--effort E] [--cd DIR] [--add-dir DIR]... [--image FILE]... < brief.md
    ask.py --resume SESSION [--effort E] [--image FILE]... < followup.md

Every run keeps its files in a private folder of its own, under
~/.local/state/gemini-ask/runs/<session>/turn-<n>/: the brief, agy's events,
its log and the answer. Nothing is written beside the caller's files, and
folders unused for 30 days are removed on the next run.

agy has no read-only switch, so the script passes permission rules for the
session. The user's own agy settings are not changed.
"""

import argparse
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from pathlib import Path

RUNS = (
    Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local" / "state"))
    / "gemini-ask"
    / "runs"
)
KEEP_SECONDS = 30 * 24 * 3600
DEFAULT_MODEL = "carbon"
DEFAULT_EFFORT = "medium"
DEFAULT_TIMEOUT = 3600
MAX_DENIALS = 5

CONDITIONS = """\
# Run conditions

You run unattended and read-only. Shell commands run in a sandbox that cannot
write to the repository. Do not request a sandbox bypass, do not write files,
and do not ask for permission: nobody can answer, and the request ends your
turn. You can read these folders: {folders}. Search the web only when the
task below asks for it. Follow the AGENTS.md of the
repository where there is one. Give the whole answer as your final message,
not as an artifact.

"""
DENIED = """\
That action ({actions}) is not available in this run and will not be approved.
Do not try it again. Continue the task without it, give the complete answer as
your final message, and name what you could not verify because of it."""


class Failure(Exception):
    """A failure to report to the caller in one message, without a traceback."""


# --- The model --------------------------------------------------------------


def list_models():
    """Returns the models agy offers as {(version, family): {effort: slug}}.

    agy has one slug per model and effort, such as gemini-4-carbon-high. Some
    models have no version, such as gemini-helium-high; theirs is ().
    """
    try:
        done = subprocess.run(
            ["agy", "models"],
            capture_output=True,
            text=True,
            timeout=60,
            stdin=subprocess.DEVNULL,
        )
    except (OSError, subprocess.TimeoutExpired) as e:
        raise Failure(f"cannot list agy's models: {e}")
    models = {}
    for line in done.stdout.splitlines():
        m = re.match(
            r"(gemini-(?:(\d+(?:\.\d+)*)-)?([a-z-]+)-(low|medium|high|xhigh|max))\s", line
        )
        if m:
            slug, version, family, effort = m.groups()
            key = (tuple(int(p) for p in (version or "").split(".") if p), family)
            models.setdefault(key, {})[effort] = slug
    if not models:
        raise Failure(f"agy lists no models: {(done.stderr or done.stdout).strip()}")
    return models


def base_name(key):
    version, family = key
    return "-".join(["gemini", *([".".join(map(str, version))] if version else []), family])


def resolve_model(name, effort, models):
    """Returns the slug for a family's newest version, or a full name, at an effort."""
    keys = [k for k in models if name in (k[1], base_name(k))]
    if not keys:
        families = ", ".join(sorted({family for _, family in models}))
        raise Failure(f"unknown model or family '{name}'; families: {families}")
    key = max(keys)
    if effort not in models[key]:
        raise Failure(f"{base_name(key)} has no effort '{effort}'; it has {', '.join(models[key])}")
    return models[key][effort]


# --- The run folder ---------------------------------------------------------


def check_access():
    """Fails early in the sandbox of a calling agent, which blocks the run folder."""
    try:
        RUNS.mkdir(parents=True, exist_ok=True)
        tempfile.TemporaryFile(dir=RUNS).close()
    except OSError as e:
        raise Failure(f"cannot write to {RUNS} ({e.strerror}); run this script outside your sandbox")


def prune_old_runs():
    cutoff = time.time() - KEEP_SECONDS
    for run in RUNS.iterdir():
        if run.is_dir() and run.stat().st_mtime < cutoff:
            shutil.rmtree(run, ignore_errors=True)


def new_run():
    """Creates the folder of a new session; it is renamed to the session id later."""
    run = RUNS / f"pending-{uuid.uuid4().hex[:12]}"
    run.mkdir()
    return run


def load_session(session):
    """Returns the folder and settings of a session that this script started."""
    if not re.fullmatch(r"[0-9a-f-]+", session):
        raise Failure(f"'{session}' is not a session id")
    run = RUNS / session
    try:
        return run, json.loads((run / "settings.json").read_text())
    except (OSError, ValueError):
        raise Failure(f"no session {session} under {RUNS}; start a new one")


def next_turn(run):
    n = 1 + sum(1 for p in run.glob("turn-*") if p.is_dir())
    turn = run / f"turn-{n}"
    turn.mkdir()
    return turn


# --- agy --------------------------------------------------------------------


def git_folder(cd):
    """Returns the shared git folder; for a linked worktree it is outside cd."""
    done = subprocess.run(
        ["git", "-C", cd, "rev-parse", "--path-format=absolute", "--git-common-dir"],
        capture_output=True,
        text=True,
    )
    return [done.stdout.strip()] if done.returncode == 0 else []


def permission_settings(settings, images):
    """Builds the session settings that make agy read-only.

    Each action has an allow or a deny rule where agy offers one. An action
    without a rule asks, and an ask in an unattended run ends the turn with
    an empty answer. Reads are allowed per folder: `read_file(*)` together
    with `write_file(*)` denied makes agy's sandbox kill every command.
    """
    folders = [settings["cd"], *settings["add_dirs"], *git_folder(settings["cd"]), *images]
    return {
        "agentMode": "",
        "enableTerminalSandbox": True,
        "toolPermission": "proceed-in-sandbox",
        "permissions": {
            "allow": [f"read_file({f})" for f in folders],
            "deny": ["write_file(*)", "mcp(*)", "read_url(*)", "execute_url(*)", "download_url(*)"],
        },
    }


def agy_command(settings, session, images):
    command = [
        "agy",
        "--model", settings["model"],
        "--sandbox",
        "--settings", json.dumps(permission_settings(settings, images)),
        "--input-format", "stream-json",
        "--output-format", "stream-json",
        "--disable-slash-commands",
    ]
    for folder in settings["add_dirs"]:
        command += ["--add-dir", folder]
    return command + (["--conversation", session] if session else [])


def first_message(brief, settings, images):
    """Puts the run conditions before the brief and names the images to open.

    agy's stream input takes text only, so Gemini opens an image by its path.
    """
    folders = ", ".join([settings["cd"], *settings["add_dirs"]])
    attached = "".join(f"\n- {i}" for i in images)
    note = f"\n\n# Images\n\nOpen each with your file viewer:{attached}\n" if images else ""
    return CONDITIONS.format(folders=folders) + brief + note


def send(process, text):
    process.stdin.write(json.dumps({"event": "user", "message": {"content": text}}) + "\n")
    process.stdin.flush()


def converse(process, message, events):
    """Sends the message and returns the last result event.

    A denied action ends agy's turn with status SUCCESS and an empty
    response. Gemini is then told to go on without the action.
    """
    send(process, message)
    denials, result = 0, None
    for line in process.stdout:
        events.write(line)
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if event.get("event") != "result":
            continue
        result = event["result"]
        denied = result.get("denied_actions")
        if result.get("response", "").strip() or not denied or denials == MAX_DENIALS:
            process.stdin.close()
            break
        denials += 1
        send(process, DENIED.format(actions=", ".join(d["action"] for d in denied)))
    # Drained so that agy does not block on a full pipe while it exits.
    events.writelines(process.stdout)
    return result


def stop(process):
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass


def run_agy(command, message, cd, turn, timeout):
    """Runs agy for one turn and returns its session id and answer."""
    (turn / "brief.md").write_text(message)
    log_file = turn / "agy.log"
    timed_out = threading.Event()
    with open(turn / "events.jsonl", "w") as events, open(log_file, "w") as log:
        process = subprocess.Popen(
            command,
            cwd=cd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=log,
            text=True,
            start_new_session=True,
        )
        timer = threading.Timer(timeout, lambda: (timed_out.set(), stop(process)))
        timer.start()
        try:
            result = converse(process, message, events)
            process.wait()
        except BrokenPipeError:
            result = None
            process.wait()
        finally:
            timer.cancel()
            stop(process)
    if timed_out.is_set():
        raise Failure(f"agy gave no answer within {timeout}s; log: {log_file}")
    result = result or {}
    answer = result.get("response", "")
    if process.returncode != 0 or result.get("status") != "SUCCESS" or not answer.strip():
        reason = result.get("error") or log_file.read_text().strip() or "empty answer"
        raise Failure(f"agy failed (exit {process.returncode}): {reason}\nlog: {log_file}")
    (turn / "answer.md").write_text(answer)
    return result["conversation_id"], answer


# --- The call ---------------------------------------------------------------


def parse_args(argv):
    p = argparse.ArgumentParser(
        prog="ask.py",
        description="Ask Gemini for a second opinion. The brief comes on stdin.",
    )
    p.add_argument("--model", help=f"family or full model name (default: {DEFAULT_MODEL})")
    p.add_argument("--effort", help=f"reasoning effort (default: {DEFAULT_EFFORT})")
    p.add_argument("--cd", help="folder Gemini reads (default: the current folder)")
    p.add_argument("--add-dir", action="append", default=[], help="another folder it may read")
    p.add_argument("--image", action="append", default=[], help="attach an image")
    p.add_argument("--resume", metavar="SESSION", help="ask a follow-up in a session")
    p.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT, help="seconds")
    args = p.parse_args(argv)
    if args.resume and (args.model or args.cd or args.add_dir):
        p.error("--resume keeps the session's model and folders")
    return args


def read_brief():
    if sys.stdin.isatty():
        raise Failure("pass the brief on stdin")
    brief = sys.stdin.read()
    if not brief.strip():
        raise Failure("the brief on stdin is empty")
    return brief


def existing(paths, is_kind, kind):
    for path in paths:
        if not is_kind(Path(path)):
            raise Failure(f"no {kind} at {path}")
    return [str(Path(p).resolve()) for p in paths]


def session_settings(args, previous):
    """Returns the settings of a new session, or a session's with a new effort."""
    if previous and not args.effort:
        return previous
    effort = args.effort or DEFAULT_EFFORT
    family = previous["family"] if previous else args.model or DEFAULT_MODEL
    model = resolve_model(family, effort, list_models())
    if previous:
        return {**previous, "model": model, "effort": effort}
    return {
        "model": model,
        "family": model.removesuffix(f"-{effort}"),
        "effort": effort,
        "cd": existing([args.cd or "."], Path.is_dir, "folder")[0],
        "add_dirs": existing(args.add_dir, Path.is_dir, "folder"),
    }


def ask(args):
    brief = read_brief()
    images = existing(args.image, Path.is_file, "image")
    os.umask(0o077)
    check_access()
    prune_old_runs()
    run, previous = load_session(args.resume) if args.resume else (None, None)
    settings = session_settings(args, previous)
    run = run or new_run()
    turn = next_turn(run)
    session, answer = run_agy(
        agy_command(settings, args.resume, images),
        first_message(brief, settings, images),
        settings["cd"],
        turn,
        args.timeout,
    )
    if not args.resume:
        (run / "settings.json").write_text(json.dumps(settings, indent=2))
        run = run.rename(RUNS / session)
    print(f"model: {settings['family']}, effort: {settings['effort']}, session: {session}")
    print(f"answer: {run / turn.name / 'answer.md'}")
    print()
    print(answer.rstrip())


def main():
    try:
        ask(parse_args(sys.argv[1:]))
    except Failure as f:
        print(f"ask.py: {f}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
