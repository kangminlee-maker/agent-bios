---
created_at: 2026-12-31T15:12:00+09:00
head: 0ba507f0          # the commit the content was true at
kind: review
supersedes: —
---

# An old activation of a session that wrote nothing is closed at the next launch

This round closes F-18, F-63 and F-64 of `FINDINGS.md`. They ask one question: when an activation has no
transcript, who closes it and when.

| Entry | On 0ba507f0 | After the change | Alternative taken |
|---|---|---|---|
| F-18 | An activation whose launcher was killed while Claude was open and untouched stayed pending for good, with a line on each launch and the release kept by `uninstall` | The first launch of Claude a day or more after the session started closes it | 2, retire by age |
| F-63 | An activation kept for a moved configuration link stayed pending for good, also with the link back | Closed the same way once the link is back | 1, recovery closes by the exit check |
| F-64 | A transcript out of sight when Claude exits costs the session its activation | The same; `docs/session-model.md` states it | 3, it stays |

## Why a day, and why no process check

A launch reads every activation of its host, those of sessions open in another terminal among them. The
age keeps it from closing one that was just started. It does not have to be right about an older one:
the launcher of an open session holds the record in memory and writes the folder again when it pins, so
closing its activation costs nothing. A process identity in the journal would answer the same question
with a new field and a liveness probe for each system.

What is lost: a session left untouched for over a day whose launcher was killed while Claude lived on,
and which is used after another launch closed its activation, has no pin. Without its launcher only a
later launch's recovery could have pinned it.

The built-in review of the first version found two cases that are closed here, both reproduced: a
configuration folder out of reach at that moment, as on a volume that is not mounted, read as a session
that wrote nothing; and a record reported as refused and pending was then removed. Recovery closes only
where the transcripts' folder is there and the record was accepted.

## Why F-64 stays

Leaving the closing to a later launch would leave one pending activation behind each session opened and
closed untouched, and `uninstall` would keep the release for it. While Claude runs the launcher looks
for the transcript several times a second, so a case needs the folder led away before the write is seen
and the session to end before it is back.

## What was run

- Four new tests in `compose/test_instructions_session.py`. Three failed on 0ba507f0; the fourth holds
  what recovery must go on keeping and passed before and after: a refused transcript, a configuration
  folder that is not the recorded one, a projects folder that cannot be listed, a Codex record, and a
  record with no time in it. The review's cases were added to it: they failed on the first version.
- The launcher itself with a stand-in Claude in temporary folders: killed with SIGKILL while the host was
  open; the launch an hour later kept the activation and the one 25 hours later closed it, by the
  journal's time set back.
- The check alone, read only, on the four pending activations of one real installation, 17 to 22 days
  old: each would be closed. None has a transcript or a running process.

## What was not run

A real Claude, and Windows.
