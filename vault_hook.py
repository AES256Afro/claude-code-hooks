#!/usr/bin/env python3
"""Claude Code hooks for a notes vault (ProjectVault layout).

Put this file in "99 - System/" inside the vault. The vault is the folder above it.

session-start: tells Claude which project note to read for the folder it was
               started in, and shows today's and yesterday's daily-note Index,
               so it knows what other sessions have been doing.
stop:          if the session changed files or committed since today's daily
               note was last written, asks Claude once (per 45 minutes) to log it.

Wire it in ~/.claude/settings.json:

  "SessionStart": [{"hooks": [{"type": "command", "timeout": 10,
      "command": "python3 \"$HOME/Notes/ProjectVault/99 - System/vault_hook.py\" session-start"}]}],
  "Stop": [{"hooks": [{"type": "command", "timeout": 10,
      "command": "python3 \"$HOME/Notes/ProjectVault/99 - System/vault_hook.py\" stop"}]}]

Python 3 standard library only. Never fails the session: any error exits 0 silently.
"""
import datetime, json, os, re, subprocess, sys, time

VAULT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DAILY = os.path.join(VAULT, "01 - Daily Notes")
PROJECTS_DIR = os.path.join(VAULT, "02 - Projects")
# A table with one row per project: | [[Project]] | `owner/repo` | `~/Projects/folder` |
PATHS_NOTE = os.path.join(VAULT, "03 - Shared", "Project Paths.md")
STATE = os.path.expanduser("~/.cache/claude-vault-hook")
THROTTLE = 45 * 60
WORK_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}
# Code folders whose vault folder has a different name: {"folder name": "Vault Name"}.
ALIASES = {}


def daily_path(day):
    return os.path.join(DAILY, day.isoformat() + ".md")


def index_lines(day):
    try:
        text = open(daily_path(day), encoding="utf-8").read()
    except OSError:
        return []
    out, inside = [], False
    for line in text.splitlines():
        if line.startswith("## "):
            if inside:
                break
            inside = line.strip() == "## Index"
            continue
        if inside and line.startswith("- "):
            out.append(line)
    return out


def norm_path(p):
    p = os.path.normcase(os.path.realpath(os.path.expanduser(p.strip())))
    return p.rstrip("\\/")


def paths_table():
    """Rows of Project Paths.md: (project, [repos], [folders])."""
    rows = []
    try:
        text = open(PATHS_NOTE, encoding="utf-8").read()
    except OSError:
        return rows
    for line in text.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 3 or not cells[0].startswith("[["):
            continue
        proj = cells[0].strip("[]").split("|")[0]
        ticks = lambda c: re.findall(r"`([^`]+)`", c)
        rows.append((proj, [r.lower() for r in ticks(cells[1])], ticks(cells[2])))
    return rows


def git_repo(cwd):
    """owner/name of the origin remote, lowercased, or None."""
    try:
        url = subprocess.run(["git", "-C", cwd, "remote", "get-url", "origin"],
                             capture_output=True, text=True, timeout=5).stdout.strip()
    except Exception:
        return None
    m = re.search(r"github\.com[:/]+([^/]+/[^/]+?)(?:\.git)?/?$", url)
    return m.group(1).lower() if m else None


def project_for(cwd):
    """The vault project for a working folder: by GitHub repo, then by listed folder, then by folder name."""
    if not cwd:
        return None
    cwd = os.path.realpath(cwd)
    if norm_path(cwd).startswith(norm_path(VAULT)):
        return None
    rows = paths_table()
    repo = git_repo(cwd)
    for proj, repos, folders in rows:
        if repo and repo in repos:
            return proj
    here = norm_path(cwd)
    for proj, repos, folders in rows:
        for p in folders:
            p = norm_path(p)
            if here == p or here.startswith(p + os.sep):
                return proj
    # Not listed: the first folder under ~/Projects (or ~) names it.
    try:
        rel = os.path.relpath(cwd, os.path.expanduser("~"))
    except ValueError:
        return None
    parts = rel.split(os.sep)
    if parts and parts[0] == "Projects":
        parts = parts[1:]
    if not parts or parts[0] in ("", ".", ".."):
        return None
    name = parts[0]
    try:
        existing = {d.lower(): d for d in os.listdir(PROJECTS_DIR)}
    except OSError:
        existing = {}
    return ALIASES.get(name.lower()) or existing.get(name.lower()) or name


def session_start(data):
    today = datetime.date.today()
    proj = project_for(data.get("cwd") or os.getcwd())
    if proj:
        master = os.path.join(PROJECTS_DIR, proj, proj + ".md")
        if os.path.exists(master):
            where = "This project's master note is %s. Read it and follow its links before starting work." % master
        else:
            where = ("No vault folder exists yet for this project (%s). When there is something worth "
                     "remembering, create %s, link it from Home.md and add a row to %s."
                     % (proj, master, PATHS_NOTE))
    else:
        where = "No single project here; start from %s if memory is needed." % os.path.join(VAULT, "Home.md")
    msg = "Memory vault: %s. %s Today's daily note: %s." % (VAULT, where, daily_path(today))
    parts = []
    for day in (today - datetime.timedelta(days=1), today):
        lines = index_lines(day)
        if lines:
            parts.append("%s:\n%s" % (day.isoformat(), "\n".join(lines[-25:])))
    if parts:
        msg += "\nRecent daily-note index (other sessions may be working in parallel):\n" + "\n\n".join(parts)
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": msg}}))


def parse_ts(s):
    try:
        return datetime.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
    except Exception:
        return 0.0


def last_work_time(transcript):
    """Time of the session's last file change outside the vault, commit or push."""
    last = 0.0
    try:
        f = open(transcript, encoding="utf-8")
    except (OSError, TypeError):
        return 0.0
    for raw in f:
        if '"tool_use"' not in raw:
            continue
        try:
            entry = json.loads(raw)
        except ValueError:
            continue
        content = (entry.get("message") or {}).get("content")
        if not isinstance(content, list):
            continue
        for block in content:
            if not isinstance(block, dict) or block.get("type") != "tool_use":
                continue
            name, inp = block.get("name"), block.get("input") or {}
            work = False
            if name in WORK_TOOLS:
                path = str(inp.get("file_path") or inp.get("notebook_path") or "")
                work = not norm_path(path).startswith(norm_path(VAULT)) if path else False
            elif name == "Bash":
                cmd = str(inp.get("command") or "")
                work = "git commit" in cmd or "git push" in cmd
            if work:
                last = max(last, parse_ts(entry.get("timestamp", "")))
    return last


def stop(data):
    if data.get("stop_hook_active"):
        return
    work = last_work_time(data.get("transcript_path"))
    if not work:
        return
    try:
        logged = os.path.getmtime(daily_path(datetime.date.today()))
    except OSError:
        logged = 0.0
    if logged >= work:
        return
    os.makedirs(STATE, exist_ok=True)
    # One reminder per session per THROTTLE, so a session that has nothing worth logging is not nagged.
    marker = os.path.join(STATE, "%s.last" % data.get("session_id", "unknown"))
    try:
        if time.time() - os.path.getmtime(marker) < THROTTLE:
            return
    except OSError:
        pass
    open(marker, "w").close()
    print(json.dumps({
        "decision": "block",
        "reason": (
            "This session changed files or committed since today's daily note was last written. "
            "If that work is worth remembering, append it to %s: an Index line "
            "(- HH:MM · Project · what happened) and a section with the details, and update the "
            "project's notes if a fact changed. If it was trivial, skip it. Then finish your "
            "reply as you were going to." % daily_path(datetime.date.today())
        ),
    }))


def main():
    try:
        data = json.load(sys.stdin)
    except Exception:
        data = {}
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode == "session-start":
        session_start(data)
    elif mode == "stop":
        stop(data)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
