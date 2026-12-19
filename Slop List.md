# Slop List

Words, phrases and characters you never want in a chat reply, doc, commit, PR or note. A starter list: add what you correct by hand, remove what you do not mind.

This file is data for `slop_check.py`, a Claude Code hook that reads it from the same folder. It is not loaded into any prompt, so the list can grow without costing tokens or putting these words in front of the model. The hook checks:

- Stop: the final chat reply. If it hits, Claude is told which sentences and rewrites them.
- PostToolUse on Write, Edit, MultiEdit: new text in prose files (`.md`, `.mdx`, `.txt`, `.html`, `.htm`, `.rst`) for words and characters; new text in every other file for the dash characters only.
- PreToolUse on Bash: `git commit`, `git tag`, `gh pr`, `gh issue`, `gh release` commands are refused until the text is clean.

Text inside backticks and fenced code blocks is skipped, so a banned word can be named in backticks when the subject is the rule itself.

## How to add an entry

One bullet per entry: the pattern in backticks, then `→` and what to write instead (Claude sees the hint when the hook stops it).

- A plain word or phrase matches whole words, any case.
- A pattern written as `/.../` is a Python regular expression, any case. Wrap part of it in `(?-i:...)` to match lowercase only, so a proper name such as a company called Empower passes.

## Characters

- `—` → comma, colon, full stop or parentheses
- `–` → "to" for a range, otherwise a comma, colon, full stop or parentheses

## Words to avoid

- `/\bflag(s|ged|ging)?\b/` → say the action: mark, list, report, warn, stop, an option or a setting
- `/\bwatershed\b/` → say what changed and when
- `/\bdelv(e|es|ed|ing)\b/` → look at, read, check
- `tapestry` → cut it
- `pivotal` → say what depends on it
- `/\bunderscor(ed|ing)\b|\bunderscores (the|how|that|its|why|a|an)\b/` → shows (the `_` character is fine)
- `/\bfoster(s|ed|ing)?\b/` → build, help, start
- `testament` → shows, proves
- `/\bgame[- ]?changer(s)?\b/` → say what it changes
- `/\bseamless(ly)?\b/` → say what the person no longer has to do
- `nuanced` → state the specific difference
- `holistic` → whole, all of, or list the parts
- `/(?<!iPad )(?<!iPhone )(?<!phone )\blandscape\b(?! (mode|orientation|view|layout|photo))/` → field, market, the options, or name them
- `beacon` → cut it
- `crucial` → required, or say what breaks without it
- `/\bleverag(e|es|ed|ing)\b/` → use

## Marketing language

- `/(?-i:\bempower(s|ed|ing|ment)?\b)/` → lets, helps
- `/\belevate (your|the|our)\b/` → improve, or say how
- `/\bsupercharg(e|es|ed|ing)\b/` → give the number
- `/\brevolutioni[sz](e|es|ed|ing)\b/` → say what changed
- `/\bcutting[- ]edge\b/` → new, or name the technique
- `/\b(world|best)[- ]in[- ]class\b/` → give the comparison
- `world-class` → give the comparison
- `next-level` → say what improved
- `/\beffortless(ly)?\b/` → say what the person does
- `/\bunlock (the|your|new)\b/` → lets you, adds
- `/\bharness(es|ing)? the (power|potential)\b/` → use
- `the power of` → cut it
- `/\bin today'?s (fast[- ]paced|digital|modern|world)/` → cut it
- `/\bever[- ](evolving|changing)\b/` → cut it
- `paradigm shift` → say what changed
- `groundbreaking` → new, or say what it does first
- `/\bboast(s|ed|ing)?\b/` → has
- `vibrant` → cut it
- `secret sauce` → name the method
- `speaks volumes` → shows

## Narrative and chatbot tells

- `/\bserv(e|es|ed|ing) as (a|an|the|its|our|your|both|one|my)\b/` → is, are, was (a file served as WebP is fine)
- `/\bstand(s|ing)? as\b/` → is
- `/\bplays? an? (key|vital|crucial|pivotal|significant|central|important) role\b/` → say what it does
- `/\bnot (just|only|merely|simply) [^.;:!?]{1,60}? but\b/` → state the second part on its own
- `/\bit'?s (worth|important to) (noting|note|mentioning)\b/` → state the fact
- `/\b(let'?s|we'?ll) dive\b/` → start with the answer
- `/\bdeep[- ]dive\b/` → review, read, look at
- `/\bhere'?s the (thing|kicker|catch)\b/` → start with the point
- `great question` → start with the answer
- `/\bi hope (this|that) helps\b/` → cut it
- `/\bin (summary|conclusion)\b/` → end with the result and what is open
- `at the end of the day` → cut it
- `/\bnavigat(e|es|ing) the (complexit|world|landscape|challenges)/` → handle, work through
- `/\bkey takeaways?\b/` → results
- `/\bshowcas(e|es|ed|ing)\b/` → shows
- `/(?-i:\bmeticulous(ly)?\b)/` → careful, or say what was checked
- `/\bin the realm of\b/` → in
- `/\bseismic\b/` → large, or give the size
