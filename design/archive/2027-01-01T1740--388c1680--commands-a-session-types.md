---
created_at: 2027-01-01T17:40:00+09:00
head: 388c1680          # the commit the content was true at
kind: review
supersedes: —
---

# The commands a session is told to type

This closes F-55 and F-60 of `FINDINGS.md` and takes the syntax out of F-53.

## F-53: one line for the shells of Windows

Codex types into PowerShell on Windows. Claude Code's setup page says that it uses Git Bash for its Bash tool where Git
for Windows is installed and has the PowerShell tool on by default beside it for most accounts, so a Claude session can
have both. The entry's first alternative, a form chosen per host, has no right answer for such a session. The two shells
agree on more than they differ in: a path with `/`, a bare word, a single-quoted word, and quotes inside a word. They
disagree on a first word that starts with a quotation mark, which PowerShell takes for text, and on how a quotation mark
is escaped. So the quotes of a path start behind its drive, `C:/'Users/My Name/python.exe'`, and a single quotation mark
goes in double ones of its own.

The first version went by the 8.3 name of the program and fell back to PowerShell's `&`. The review showed that an 8.3
name keeps `'`, `$`, `&` and `(`, so those folders and a volume without such names got a line Bash refuses.

The line names the program the launcher runs by, as before, so the code a session calls is the code that described it.

## F-60: the launcher owns the quoting

The tool's path is written as one word of the shell. A template that puts quotes around `{command}` itself keeps them,
around the path as it is, unless the shell would read into the path between them, where the word takes their place:
refusing such a template would stop a method that works, and the quotes can be part of a JSON value or of a nested
command, which the review named. A path is made absolute where the launch resolves it, `~` included and `..` kept, since
behind a linked folder `..` names another place than the text does; a name on `PATH` stays a name.

## F-55: refused when the profile is read

A relative path resolved against the folder of the profile would change which file an existing profile starts, without a
word. The refusal names the key, the file and the absolute path to write. The tool of a registered review method has one
reader, the launch, which writes the absolute path into the session's text; a relative one is taken as before.

## Also

A command that `--dry-run` prints holds its text in an output that is not UTF-8: characters it cannot hold are escaped
as JSON does, where they were printed as `?`.

## What was run

- New tests failed before the change and pass after it; the registered tools are started through `/bin/sh`.
- `packages/windows/session-command-check.py`, new and a step of the Windows workflow, types the line into Windows
  PowerShell, PowerShell 7 and Git Bash, for programs under seven folder names, and compares the words that arrive.
