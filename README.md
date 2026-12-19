# claude-code-hooks

Two [Claude Code hooks](https://code.claude.com/docs/en/hooks) in Python 3, standard library only:

| File | What it does |
|---|---|
| `slop_check.py` | Stops words, phrases and dash characters on your list: in the final chat reply, in new text written to prose files, and in commit, tag, PR, issue and release text. |
| `Slop List.md` | The list `slop_check.py` reads. A starter list; edit it. |
| `vault_hook.py` | For a Markdown notes vault: at session start, names the project's note and shows recent daily-note index lines; at session end, asks Claude once to log the work in today's daily note. |
| `settings.example.json` | The `hooks` block for `~/.claude/settings.json` with both scripts wired in. |

The guide these come from, with the prompts, CLAUDE.md files and vault templates around them: [Prompting agents](https://education.getnerp.com/prompting/).

Hooks run as your user, with your permissions, on every session. Read both scripts before you install them.

## Requirements

- [Claude Code](https://code.claude.com/docs/en/setup)
- [Python 3](https://www.python.org/downloads/) on the `PATH` as `python3`. Nothing to `pip install`.

## slop_check.py

Put `slop_check.py` and `Slop List.md` in the same folder. The script finds the list next to itself.

```sh
mkdir -p ~/.claude/hooks
cp slop_check.py "Slop List.md" ~/.claude/hooks/
```

Then add these three entries to the `hooks` block of `~/.claude/settings.json` (merge them with any hooks you already have; do not replace the block):

```json
"Stop": [{"hooks": [{"type": "command", "timeout": 10, "command": "python3 \"$HOME/.claude/hooks/slop_check.py\" stop"}]}],
"PostToolUse": [{"matcher": "Write|Edit|MultiEdit", "hooks": [{"type": "command", "timeout": 10, "command": "python3 \"$HOME/.claude/hooks/slop_check.py\" write"}]}],
"PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "timeout": 10, "command": "python3 \"$HOME/.claude/hooks/slop_check.py\" bash"}]}]
```

| Mode | Event | What it checks | On a hit |
|---|---|---|---|
| `stop` | Stop | The final reply | Blocks the stop; Claude sends corrected sentences. Gives up after 2 tries so a false match cannot loop. |
| `write` | PostToolUse, `Write\|Edit\|MultiEdit` | Text the edit adds. Prose files (`.md`, `.mdx`, `.txt`, `.html`, `.htm`, `.rst`) for every entry; other files for the dash characters only. Wording already in the replaced text does not count. | Tells Claude which lines to rewrite. |
| `bash` | PreToolUse, `Bash` | `git commit`, `git tag`, `gh pr`, `gh issue`, `gh release` commands | Denies the command until the text is clean. |

Text in backticks, fenced code blocks and URLs is skipped, so a listed word can still be named in backticks when it is the subject. Files named `Slop List.md` or `slop_check.py` are skipped.

### The list

One bullet per entry in `Slop List.md`: the pattern in backticks, then `→` and the hint Claude sees.

```markdown
- `tapestry` → cut it
- `/\bleverag(e|es|ed|ing)\b/` → use
```

A plain entry matches whole words in any case. An entry written as `/.../` is a Python regular expression, any case; wrap part of it in `(?-i:...)` to match lowercase only.

The list is never loaded into a prompt, so it costs no context and does not put the words in front of the model. Grow it from words you correct by hand; [Wikipedia: Signs of AI writing](https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing) is a good source.

### Test it by hand

```sh
echo '{"tool_name":"Write","tool_input":{"file_path":"/tmp/a.md","content":"A tapestry of features."}}' \
  | python3 ~/.claude/hooks/slop_check.py write
```

It prints a JSON `{"decision": "block", ...}` on a hit and nothing when the text is clean. It always exits 0; any error is ignored so a broken list never stops a session. Retry counts are kept in `~/.cache/claude-slop-check/`.

## vault_hook.py

For notes kept in a folder of Markdown files (an [Obsidian](https://obsidian.md/download) vault works; Obsidian itself is not needed). The script expects this layout and must sit in `99 - System/` inside the vault, because it takes the vault to be the folder above its own:

```
ProjectVault/
  Home.md                       every project, one line each
  01 - Daily Notes/
    2026-12-19.md               starts with "## Index", one "- HH:MM · Project · what happened" line per piece of work
  02 - Projects/
    Acme API/
      Acme API.md               the project's master note
  03 - Shared/
    Project Paths.md            which repo and folder belong to which project
  99 - System/
    vault_hook.py
```

`Project Paths.md` holds a table with one row per project. The script reads the first three columns:

```markdown
| Project | GitHub repo | Folder |
|---|---|---|
| [[Acme API]] | `acme/acme-api` | `~/Projects/acme-api` |
```

At session start it matches the session's folder to a project by the `origin` remote, then by the listed folder, then by the folder's name under `~/Projects`, and tells Claude which master note to read. If a code folder's name differs from its vault folder, add it to `ALIASES` at the top of the script.

At stop it reads the session transcript. If the session edited files outside the vault, committed or pushed after today's daily note last changed, it asks Claude once to append an Index line and a section. It asks at most once per session every 45 minutes. State is kept in `~/.cache/claude-vault-hook/`.

Wire it in `~/.claude/settings.json` (vault at `~/Notes/ProjectVault` here; change the path to yours):

```json
"SessionStart": [{"hooks": [{"type": "command", "timeout": 10, "command": "python3 \"$HOME/Notes/ProjectVault/99 - System/vault_hook.py\" session-start"}]}],
"Stop": [{"hooks": [{"type": "command", "timeout": 10, "command": "python3 \"$HOME/Notes/ProjectVault/99 - System/vault_hook.py\" stop"}]}]
```

Add a line to `~/.claude/CLAUDE.md` saying where the vault is and that notes go there, so Claude reads and writes them.

## Both together

`settings.example.json` has both scripts wired in, with `slop_check.py` and `Slop List.md` also kept in the vault's `99 - System/`. Copy its `hooks` entries into your own settings. Claude Code accepts more than one hook per event, so a second Stop hook goes in the same list.

Docs: [hooks reference](https://code.claude.com/docs/en/hooks), [get started with hooks](https://code.claude.com/docs/en/hooks-guide), [settings files](https://code.claude.com/docs/en/settings).

## License

MIT. See `LICENSE`.
