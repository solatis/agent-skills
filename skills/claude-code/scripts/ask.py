#!/usr/bin/env python3
"""Asks Claude for a second opinion through Claude Code, read-only, and prints its answer.

The brief comes on stdin; the answer goes to stdout, after one line naming
the model, effort and session, and one line naming the saved answer:

    ask.py [--model M] [--effort E] [--cd DIR] [--add-dir DIR]... [--search] [--image FILE]... < brief.md
    ask.py --resume SESSION [--effort E] [--image FILE]... < followup.md

Every run keeps its files in a private folder of its own, under
~/.local/state/claude-ask/runs/<session>/turn-<n>/: the brief, Claude Code's
events, its log and the answer. Nothing is written beside the caller's
files, and folders unused for 30 days are removed on the next run.

Claude gets no tool that writes, and its shell commands run in Claude Code's
own sandbox without write access or network. The user's settings, hooks,
plugins, skills and MCP servers are not loaded.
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
import time
import uuid
from pathlib import Path

RUNS = (
    Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local" / "state"))
    / "claude-ask"
    / "runs"
)
KEEP_SECONDS = 30 * 24 * 3600
DEFAULT_MODEL = "opus"
DEFAULT_EFFORT = "high"
EFFORTS = ["low", "medium", "high", "xhigh", "max"]
DEFAULT_TIMEOUT = 3600
READ_TOOLS = ["Read", "Grep", "Glob", "Bash"]
WEB_TOOLS = ["WebSearch", "WebFetch"]

CONDITIONS = """\
# Run conditions

You run unattended and read-only. Shell commands run in a sandbox that cannot
write to the repository and has no network. Do not write files and do not ask
questions: nobody can answer. Your file tools can read these folders:
{folders}. Follow the AGENTS.md or CLAUDE.md of the repository where there is
one. Name what you could not read or verify. Give the whole answer as your
final message.

"""


class Failure(Exception):
    """A failure to report to the caller in one message, without a traceback."""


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


# --- Claude Code ------------------------------------------------------------


def git_folder(cd):
    """Returns the shared git folder; for a linked worktree it is outside cd."""
    done = subprocess.run(
        ["git", "-C", cd, "rev-parse", "--path-format=absolute", "--git-common-dir"],
        capture_output=True,
        text=True,
    )
    return [done.stdout.strip()] if done.returncode == 0 else []


def sandbox_settings(settings):
    """Builds the session settings that keep shell commands read-only.

    Claude Code lets a sandboxed command write to the working folder, so the
    folders are denied by name. The temporary folder stays writable: with
    "/" denied, every command exits with 1, because the shell cannot save
    its state there.
    """
    denied = [str(Path.home()), settings["cd"], *settings["add_dirs"], *git_folder(settings["cd"])]
    return {
        "disableAllHooks": True,
        "sandbox": {
            "enabled": True,
            "failIfUnavailable": True,
            "autoAllowBashIfSandboxed": True,
            "allowUnsandboxedCommands": False,
            "filesystem": {"denyWrite": denied},
        },
    }


def claude_command(settings, session, image_folder):
    """Builds the claude command line.

    --restricted leaves out the user's and the project's settings, and
    confines the file tools to the folders given here. dontAsk denies what
    would otherwise ask. Bash is allowed as a whole because dontAsk refuses
    compound commands; its limit is the sandbox, which no command can leave.
    """
    web = WEB_TOOLS if settings["search"] else []
    command = [
        "claude", "--print",
        "--model", settings["model"],
        "--effort", settings["effort"],
        "--restricted",
        "--strict-mcp-config",
        "--disable-slash-commands",
        "--permission-mode", "dontAsk",
        "--tools", ",".join(READ_TOOLS + web),
        "--allowedTools", ",".join(["Bash"] + web),
        "--settings", json.dumps(sandbox_settings(settings)),
        "--output-format", "stream-json", "--verbose",
    ]
    for folder in [*settings["add_dirs"], *image_folder]:
        command += ["--add-dir", folder]
    return command + (["--resume", session] if session else [])


def copy_images(images, turn):
    """Copies the images into the turn's folder, and returns that folder.

    Claude opens an image by its path, and only below a folder it was given.
    The copy saves giving it everything beside the original.
    """
    if not images:
        return []
    folder = turn / "images"
    folder.mkdir()
    for n, image in enumerate(images, 1):
        shutil.copyfile(image, folder / f"{n}-{Path(image).name}")
    return [str(folder)]


def first_message(brief, settings, image_folder):
    """Puts the run conditions before the brief and names the images to open."""
    folders = ", ".join([settings["cd"], *settings["add_dirs"]])
    images = sorted(p for f in image_folder for p in Path(f).iterdir())
    attached = "".join(f"\n- {i}" for i in images)
    note = f"\n\n# Images\n\nOpen each with the Read tool:{attached}\n" if images else ""
    return CONDITIONS.format(folders=folders) + brief + note


def read_events(events_file):
    """Returns the init and the last result event of a run, each {} when missing."""
    init, result = {}, {}
    for line in events_file.read_text().splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if event.get("type") == "system" and event.get("subtype") == "init":
            init = event
        elif event.get("type") == "result":
            result = event
    return init, result


def stop(process):
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass


def run_claude(command, message, cd, turn, timeout):
    """Runs Claude Code for one turn and returns its session id, model and answer."""
    (turn / "brief.md").write_text(message)
    events_file, log_file = turn / "events.jsonl", turn / "claude.log"
    # Set when the caller is itself a Claude Code session, which this one is not part of.
    env = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}
    with open(events_file, "w") as events, open(log_file, "w") as log:
        try:
            process = subprocess.Popen(
                command,
                cwd=cd,
                env=env,
                stdin=subprocess.PIPE,
                stdout=events,
                stderr=log,
                text=True,
                start_new_session=True,
            )
        except OSError as e:
            raise Failure(f"cannot start claude: {e}")
        try:
            process.communicate(message, timeout=timeout)
        except subprocess.TimeoutExpired:
            raise Failure(f"claude gave no answer within {timeout}s; log: {log_file}")
        finally:
            stop(process)
    init, result = read_events(events_file)
    answer = result.get("result") or ""
    failed = process.returncode != 0 or result.get("is_error") or result.get("subtype") != "success"
    if failed or not answer.strip():
        reason = (
            "; ".join(result.get("errors") or [])
            or answer.strip()
            or log_file.read_text().strip()
            or "empty answer"
        )
        raise Failure(f"claude failed (exit {process.returncode}): {reason}\nlog: {log_file}")
    (turn / "answer.md").write_text(answer)
    return result["session_id"], init["model"], answer


# --- The call ---------------------------------------------------------------


def parse_args(argv):
    p = argparse.ArgumentParser(
        prog="ask.py",
        description="Ask Claude for a second opinion. The brief comes on stdin.",
    )
    p.add_argument("--model", help=f"family or full model name (default: {DEFAULT_MODEL})")
    p.add_argument("--effort", choices=EFFORTS, help=f"reasoning effort (default: {DEFAULT_EFFORT})")
    p.add_argument("--cd", help="folder Claude reads (default: the current folder)")
    p.add_argument("--add-dir", action="append", default=[], help="another folder it may read")
    p.add_argument("--search", action="store_true", help="let Claude search the web")
    p.add_argument("--image", action="append", default=[], help="attach an image")
    p.add_argument("--resume", metavar="SESSION", help="ask a follow-up in a session")
    p.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT, help="seconds")
    args = p.parse_args(argv)
    if args.resume and (args.model or args.cd or args.add_dir or args.search):
        p.error("--resume keeps the session's model, folders and search setting")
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


def new_settings(args):
    return {
        "model": args.model or DEFAULT_MODEL,
        "effort": args.effort or DEFAULT_EFFORT,
        "cd": existing([args.cd or "."], Path.is_dir, "folder")[0],
        "add_dirs": existing(args.add_dir, Path.is_dir, "folder"),
        "search": args.search,
    }


def ask(args):
    brief = read_brief()
    images = existing(args.image, Path.is_file, "image")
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
    image_folder = copy_images(images, turn)
    session, model, answer = run_claude(
        claude_command(settings, args.resume, image_folder),
        first_message(brief, settings, image_folder),
        settings["cd"],
        turn,
        args.timeout,
    )
    if not args.resume:
        # The full name, so that a follow-up stays on this model when a newer one appears.
        settings = {**settings, "model": model}
        (run / "settings.json").write_text(json.dumps(settings, indent=2))
        run = run.rename(RUNS / session)
    print(f"model: {model}, effort: {settings['effort']}, session: {session}")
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
