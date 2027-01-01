---
created_at: 2027-01-01T19:16:00+09:00
head: 1235b44d          # the commit the content was true at
kind: review
supersedes: —
---

# A guide left out, a session in the background, and reviewers that are there

This closes F-54, F-59 and F-61 of `FINDINGS.md` and takes the larger part out of F-62 and F-67.

- **F-59.** A rule, a guide or a skill that names a guide outside the selection kept the guide's path in the host's
  home. The compiler is the one place that knows the selection, so it writes the guide's name and "go on without it"
  there. Only the name of a shipped guide is taken: an item a person edited can name a guide of theirs. Dropping the rule's sentence needs a reading of prose in which most rules are that one sentence and some hold
  more; switching the rule off with the guide takes a choice from the person. A person's own rule keeps its text, since
  it can name a file of theirs.
- **F-62.** `--bg` was refused in the entry's first alternative. The session runs with the chosen instructions, and only
  the launcher's words were wrong, so the words changed. Pinning by `claude agents --json` would make that output a
  contract for a session that `claude attach` opens.
- **F-67.** The wrappers start `codex` and `claude` by name, so the two readers of a reviewer's command answer that
  there is none where the machine has no such CLI. The provider picker reads that answer and says what it leads to. A
  Codex named by an absolute path and missing from PATH stays as it was: the first version called its reviewer missing,
  and the review showed that this stopped a launch that had started before.
- **F-61.** The cross-family section opens with the occasion, and so does its same-family floor, in the words of the deep
  route. No session was run on it.
- **F-54.** `shutil.which` on Windows takes a path by the extensions Windows starts, so the path of npm's shell script
  gives the `.cmd` beside it. A file without such a neighbour is taken as before, since the session's shell
  can start a registered tool that Windows itself does not.

F-75 stays open with a measurement: 240 KB of launch folders beside 148 MB of snapshots.

## What was run

- New tests failed before the change and pass after it.
- `gates/goldens/review-matrix.json` was captured again: seven contracts changed, each by the words of F-61 alone.
- F-54 is held by `packages/windows/npm-codex-check.py` on GitHub's Windows servers.
