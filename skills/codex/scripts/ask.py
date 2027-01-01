#!/usr/bin/env python3
"""Asks codex for a second opinion, read-only, and prints its answer.

The brief comes on stdin; the answer goes to stdout, after one line naming
the model, effort and session, and one line naming the saved answer:

    ask.py [--model M] [--effort E] [--cd DIR] [--search] [--image FILE]... < brief.md
    ask.py --resume SESSION [--image FILE]... < followup.md

Every run keeps its files in a private folder of its own, under
~/.local/state/codex-ask/runs/<session>/turn-<n>/: the brief, codex's
events, its log and the answer. Nothing is written beside the caller's
files, and folders unused for 30 days are removed on the next run.

Fast mode is always on and the sandbox is always read-only. A follow-up
reuses the model, effort, folder and search setting of its session, because
codex itself forgets them on a resume.
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

RUNS = (
    Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local" / "state"))
    / "codex-ask"
    / "runs"
)
CODEX_HOME = Path(os.environ.get("CODEX_HOME", Path.home() / ".codex"))
KEEP_SECONDS = 30 * 24 * 3600
DEFAULT_MODEL = "astra"
DEFAULT_EFFORT = "high"
DEFAULT_TIMEOUT = 3600


class Failure(Exception):
    """A failure to report to the caller in one message, without a traceback."""


# --- The model --------------------------------------------------------------


def load_catalogue():
    """Returns codex's model list, refreshed from the server where possible.

    `codex debug models` refreshes the list and takes under a second, so a
    new release is seen on the call that needs it. The cached file is the
    fallback when the refresh fails, and an empty list the last one, in
    which case only a full model name can be resolved.
    """
    try:
        done = subprocess.run(
            ["codex", "debug", "models"],
            capture_output=True,
            text=True,
            timeout=60,
            stdin=subprocess.DEVNULL,
        )
        if done.returncode == 0:
            return json.loads(done.stdout)["models"]
    except (OSError, subprocess.TimeoutExpired, ValueError, KeyError):
        pass
    try:
        return json.loads((CODEX_HOME / "models_cache.json").read_text())["models"]
    except (OSError, ValueError, KeyError):
        return []


def family_version(slug, family):
    """Returns the version of a slug such as gpt-6.3-astra as (6, 3), or None."""
    m = re.fullmatch(r"gpt-(\d+(?:\.\d+)*)-" + re.escape(family), slug)
    return tuple(int(p) for p in m.group(1).split(".")) if m else None


def resolve_model(name, catalogue):
    """Returns the catalogue entry of a family's newest listed model or a full name.

    A full name that the catalogue lacks still goes to codex, which decides;
    only a bare word that names no family fails here.
    """
    by_slug = {m["slug"]: m for m in catalogue}
    if name in by_slug:
        return by_slug[name]
    listed = [m for m in catalogue if m.get("visibility") == "list"]
    versions = [(family_version(m["slug"], name), m) for m in listed]
    versions = [(v, m) for v, m in versions if v]
    if versions:
        return max(versions, key=lambda vm: vm[0])[1]
    if name.startswith("gpt-"):
        return {"slug": name}
    families = sorted({m["slug"].rsplit("-", 1)[-1] for m in listed})
    raise Failure(
        f"unknown model or family '{name}'; families: {', '.join(families) or 'none found'}"
    )


def check_effort(model, effort):
    levels = [lv["effort"] for lv in model.get("supported_reasoning_levels", [])]
    if levels and effort not in levels:
        raise Failure(
            f"{model['slug']} has no effort '{effort}'; it has {', '.join(levels)}"
        )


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
    """Returns the folder and settings of a session that this script started.

    A session started elsewhere is refused, because its settings are unknown
    and this script would ask it under the wrong model or folder.
    """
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


# --- Codex ------------------------------------------------------------------


def codex_command(settings, session, images, answer):
    """Builds the codex command line.

    The sandbox and the folder stand before `resume`, the only place where
    `codex exec resume` accepts them. Web search goes through -c, because
    the --search flag is refused after `exec`.
    """
    command = [
        "codex", "exec",
        "--sandbox", "read-only",
        "--skip-git-repo-check",
        "-C", settings["cd"],
    ]
    if session:
        command += ["resume", session]
    command += [
        "-c", f'model="{settings["model"]}"',
        "-c", f'model_reasoning_effort="{settings["effort"]}"',
        "-c", 'service_tier="fast"',
    ]
    if settings["search"]:
        command += ["-c", 'web_search="live"']
    for image in images:
        command += ["-i", image]
    return command + ["--json", "-o", str(answer), "-"]


def failure_messages(events_file, log_file):
    """Returns the error messages of a failed run, from its events and its log.

    Items of type "error" are warnings, such as missing model metadata, and
    do not count. The log's lines from the MCP transport are left out,
    because a server that is not running reports on every run.
    """
    messages = []
    for line in events_file.read_text().splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if event.get("type") == "turn.failed":
            messages.append(event.get("error", {}).get("message", "turn failed"))
        elif event.get("type") == "error":
            messages.append(event.get("message", "error"))
    for line in log_file.read_text().splitlines():
        if "ERROR" in line and "rmcp" not in line:
            messages.append(line.strip())
    return list(dict.fromkeys(messages))


def started_session(events_file):
    for line in events_file.read_text().splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if event.get("type") == "thread.started":
            return event["thread_id"]
    return None


def run_codex(command, brief, turn, timeout):
    """Runs codex for one turn and returns its session id and answer."""
    (turn / "brief.md").write_text(brief)
    events_file, log_file, answer = turn / "events.jsonl", turn / "codex.log", turn / "answer.md"
    with open(events_file, "w") as events, open(log_file, "w") as log:
        try:
            done = subprocess.run(
                command, input=brief, stdout=events, stderr=log, text=True, timeout=timeout
            )
        except subprocess.TimeoutExpired:
            raise Failure(f"codex gave no answer within {timeout}s; log: {log_file}")
    session = started_session(events_file)
    text = answer.read_text() if answer.exists() else ""
    if done.returncode != 0 or not session or not text.strip():
        messages = failure_messages(events_file, log_file) or [f"exit {done.returncode}"]
        raise Failure("codex failed: " + "; ".join(messages) + f"\nlog: {log_file}")
    return session, text


# --- The call ---------------------------------------------------------------


def parse_args(argv):
    p = argparse.ArgumentParser(
        prog="ask.py",
        description="Ask codex for a second opinion. The brief comes on stdin.",
    )
    p.add_argument("--model", help=f"family or full model name (default: {DEFAULT_MODEL})")
    p.add_argument("--effort", help=f"reasoning effort (default: {DEFAULT_EFFORT})")
    p.add_argument("--cd", help="folder codex reads (default: the current folder)")
    p.add_argument("--search", action="store_true", help="let codex search the web")
    p.add_argument("--image", action="append", default=[], help="attach an image")
    p.add_argument("--resume", metavar="SESSION", help="ask a follow-up in a session")
    p.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT, help="seconds")
    args = p.parse_args(argv)
    if args.resume and (args.model or args.cd or args.search):
        p.error("--resume keeps the session's model, folder and search setting")
    return args


def read_brief():
    if sys.stdin.isatty():
        raise Failure("pass the brief on stdin")
    brief = sys.stdin.read()
    if not brief.strip():
        raise Failure("the brief on stdin is empty")
    return brief


def check_images(images):
    for image in images:
        if not Path(image).is_file():
            raise Failure(f"no image at {image}")
    return [str(Path(i).resolve()) for i in images]


def new_settings(args):
    model = resolve_model(args.model or DEFAULT_MODEL, load_catalogue())
    effort = args.effort or DEFAULT_EFFORT
    check_effort(model, effort)
    cd = Path(args.cd or ".").resolve()
    if not cd.is_dir():
        raise Failure(f"no folder at {cd}")
    return {"model": model["slug"], "effort": effort, "cd": str(cd), "search": args.search}


def ask(args):
    brief = read_brief()
    images = check_images(args.image)
    os.umask(0o077)
    check_access()
    prune_old_runs()
    if args.resume:
        run, settings = load_session(args.resume)
        if args.effort:
            settings = {**settings, "effort": args.effort}
    else:
        settings = new_settings(args)
        run = new_run()
    turn = next_turn(run)
    command = codex_command(settings, args.resume, images, turn / "answer.md")
    session, answer = run_codex(command, brief, turn, args.timeout)
    if not args.resume:
        (run / "settings.json").write_text(json.dumps(settings, indent=2))
        run = run.rename(RUNS / session)
    print(f"model: {settings['model']}, effort: {settings['effort']}, session: {session}")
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
