#!/usr/bin/env python3
"""Claude Code hook: blocks the words, phrases and dashes on your list.

The list lives in "Slop List.md" next to this script and is never loaded into
a prompt, so it can grow without costing context or priming the words.

stop:  checks the final chat reply; on a hit, asks Claude to rewrite it.
write: PostToolUse on Write/Edit/MultiEdit; checks only the text being added.
bash:  PreToolUse on Bash; refuses commit, tag, PR, issue and release text.

Put it next to "Slop List.md" (in a vault: "99 - System/"). Wire it in ~/.claude/settings.json:

  "Stop":        [{"hooks": [{"type": "command", "timeout": 10, "command": "python3 \"/path/to/slop_check.py\" stop"}]}],
  "PostToolUse": [{"matcher": "Write|Edit|MultiEdit", "hooks": [{"type": "command", "timeout": 10, "command": "python3 \"/path/to/slop_check.py\" write"}]}],
  "PreToolUse":  [{"matcher": "Bash", "hooks": [{"type": "command", "timeout": 10, "command": "python3 \"/path/to/slop_check.py\" bash"}]}]

Python 3 standard library only. Never fails the session: any error exits 0 silently.
"""
import json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
LIST = os.path.join(HERE, "Slop List.md")
STATE = os.path.expanduser("~/.cache/claude-slop-check")
# A reply that still hits after this many rewrites is let through, so a false
# positive can never trap a session in a loop.
MAX_RETRIES = 2
PROSE = {".md", ".mdx", ".txt", ".html", ".htm", ".rst"}
CHARS = {"—", "–"}
# Files that name the listed words on purpose.
SKIP_FILES = {"Slop List.md", "slop_check.py"}
OUTBOUND = re.compile(r"\b(git\s+(commit|tag)|gh\s+(pr|issue|release))\b")


def load_rules():
    rules = []
    for line in open(LIST, encoding="utf-8"):
        m = re.match(r"\s*-\s+`([^`]+)`\s*(?:→\s*(.*))?$", line)
        if not m:
            continue
        pat, hint = m.group(1), (m.group(2) or "").strip()
        if pat in CHARS:
            rx = re.compile(re.escape(pat))
        elif len(pat) > 2 and pat.startswith("/") and pat.endswith("/"):
            rx = re.compile(pat[1:-1], re.I)
        else:
            rx = re.compile(r"(?<!\w)" + re.escape(pat) + r"(?!\w)", re.I)
        rules.append((pat, rx, hint, pat in CHARS))
    return rules


def strip_code(text, html=False):
    text = re.sub(r"```.*?(```|\Z)", " ", text, flags=re.S)
    text = re.sub(r"~~~.*?(~~~|\Z)", " ", text, flags=re.S)
    text = re.sub(r"`[^`\n]*`", " ", text)
    text = re.sub(r"https?://\S+", " ", text)
    # Wikilink targets are existing note names, not new wording.
    text = re.sub(r"\[\[[^\]|]*\|([^\]]*)\]\]", r"\1", text)
    text = re.sub(r"\[\[[^\]]*\]\]", " ", text)
    if html:
        text = re.sub(r"<(script|style)\b.*?</\1>", " ", text, flags=re.S | re.I)
        text = re.sub(r"<[^>]+>", " ", text)
    return text


def hits(text, rules, chars_only=False):
    found = []
    for pat, rx, hint, is_char in rules:
        if chars_only and not is_char:
            continue
        for m in rx.finditer(text):
            a, b = max(0, m.start() - 40), min(len(text), m.end() + 40)
            snippet = " ".join(text[a:b].split())
            found.append((pat, m.group(0), hint, snippet))
    return found


def count(found):
    out = {}
    for pat, *_ in found:
        out[pat] = out.get(pat, 0) + 1
    return out


def report(found, limit=12):
    lines = []
    for pat, word, hint, snippet in found[:limit]:
        shown = "the dash character" if word in CHARS else repr(word)
        lines.append("- %s in \"...%s...\"%s" % (shown, snippet, " (use: %s)" % hint if hint else ""))
    if len(found) > limit:
        lines.append("- and %d more" % (len(found) - limit))
    return "\n".join(lines)


def final_reply(data):
    text = data.get("last_assistant_message")
    if isinstance(text, str) and text.strip():
        return text
    parts = []
    try:
        f = open(data.get("transcript_path") or "", encoding="utf-8")
    except OSError:
        return ""
    for raw in f:
        try:
            entry = json.loads(raw)
        except ValueError:
            continue
        kind = entry.get("type")
        content = (entry.get("message") or {}).get("content")
        if kind == "user":
            # A user prompt or a tool result ends the previous stretch of text,
            # so what is left at the end is the reply after the last tool call.
            parts = []
        elif kind == "assistant" and isinstance(content, list):
            for block in content:
                if isinstance(block, dict) and block.get("type") == "text":
                    parts.append(block.get("text") or "")
                elif isinstance(block, dict) and block.get("type") == "tool_use":
                    parts = []
    return "\n".join(parts)


def stop(data, rules):
    text = final_reply(data)
    found = hits(strip_code(text), rules)
    os.makedirs(STATE, exist_ok=True)
    marker = os.path.join(STATE, "%s.retries" % data.get("session_id", "unknown"))
    if not found:
        if os.path.exists(marker):
            os.remove(marker)
        return
    try:
        tries = int(open(marker).read() or 0)
    except (OSError, ValueError):
        tries = 0
    if tries >= MAX_RETRIES:
        os.remove(marker)
        return
    open(marker, "w").write(str(tries + 1))
    print(json.dumps({
        "decision": "block",
        "reason": (
            "Your last reply uses wording on your list (list: %s):\n%s\n"
            "Send the corrected sentences only, under the line \"Corrected:\", "
            "plain and specific, with no apology. If a hit is the subject itself "
            "(you were asked about the word), put it in backticks." % (LIST, report(found))
        ),
    }))


def added_text(tool, inp):
    """Returns (new text, text it replaces) for the edit."""
    if tool == "Write":
        return inp.get("content") or "", ""
    if tool == "Edit":
        return inp.get("new_string") or "", inp.get("old_string") or ""
    if tool == "MultiEdit":
        edits = inp.get("edits") or []
        return ("\n".join(e.get("new_string") or "" for e in edits),
                "\n".join(e.get("old_string") or "" for e in edits))
    return "", ""


def write(data, rules):
    inp = data.get("tool_input") or {}
    path = str(inp.get("file_path") or "")
    if not path or os.path.basename(path) in SKIP_FILES:
        return
    ext = os.path.splitext(path)[1].lower()
    new, old = added_text(data.get("tool_name"), inp)
    prose = ext in PROSE
    html = ext in {".html", ".htm"}
    clean = (lambda t: strip_code(t, html)) if prose else (lambda t: t)
    found = hits(clean(new), rules, chars_only=not prose)
    # Only what this edit adds counts: a word already in the replaced text is
    # older wording the edit kept, not new slop.
    before = count(hits(clean(old), rules, chars_only=not prose))
    after = count(found)
    new_pats = {p for p, n in after.items() if n > before.get(p, 0)}
    found = [f for f in found if f[0] in new_pats]
    if not found:
        return
    print(json.dumps({
        "decision": "block",
        "reason": (
            "%s now contains wording on your list (list: %s):\n%s\n"
            "Edit the file to remove it. If a hit names the rule itself, put the "
            "word in backticks." % (path, LIST, report(found))
        ),
    }))


def bash(data, rules):
    cmd = str((data.get("tool_input") or {}).get("command") or "")
    if not OUTBOUND.search(cmd):
        return
    found = hits(strip_code(cmd), rules)
    if not found:
        return
    print(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": (
                "The commit, tag, PR, issue or release text uses wording on your "
                "list (list: %s):\n%s\nRewrite the text and run the command again."
                % (LIST, report(found))
            ),
        }
    }))


def main():
    try:
        data = json.load(sys.stdin)
    except Exception:
        data = {}
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    rules = load_rules()
    {"stop": stop, "write": write, "bash": bash}.get(mode, lambda d, r: None)(data, rules)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
