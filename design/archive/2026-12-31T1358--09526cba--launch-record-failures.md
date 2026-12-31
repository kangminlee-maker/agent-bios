---
created_at: 2026-12-31T13:58:00+09:00
head: 09526cba          # the commit the content was true at
kind: review
supersedes: —
---

# A launch goes on when its record cannot be kept

This round closes F-65, F-66 and F-81 of `FINDINGS.md`, each by its first alternative. They have one
cause: the launcher treated a failure in its own record of a session as a failure of the session.

| Entry | On 09526cba | After the change |
|---|---|---|
| F-81 | A failure in the evidence check or the pin's write, while Claude runs, ended Claude | The launcher stops looking and Claude runs to its end; the check after the exit tries once more, and where that fails too the failure is reported and the activation stays pending |
| F-66 | A host ended by a signal gave the negative return code; a record failure after the exit gave 1 or 2 | 128 plus the signal's number; the host's own status |
| F-65 | An unreadable journal, a journal whose folder went during the rewrite, or a Codex working directory that is gone ended each launch | The activation stays pending with the reason on stderr and the launch goes on; a journal its owner removed is passed |

A journal that holds no JSON also ended the launch with a traceback. The entry did not name it; it is
handled with the unreadable one. The built-in review of the first version found two more, both
reproduced and closed here: a pin that holds no JSON or belongs to another activation, or a snapshot
that is missing or was edited, met in recovery, ended each launch of that host; and one momentary
failure while Claude ran skipped the check after the exit, so an untouched session stayed pending.

The report waits for the host's exit because Claude draws on the same terminal while it runs.

## What was run

- Nine new tests in `compose/test_instructions_session.py`: seven failed on the code of 09526cba, the
  two for the review's findings on the first version, and all pass with the change.
- The launcher itself with a stand-in Claude in temporary folders: ended by SIGTERM, 143; the working
  directory replaced by a link and the activation folder made unwritable, each while the host was open
  and just before it exited, 3 as the host returned, with the open host reaching its last line; an
  unreadable journal and one with no JSON, 0 with the session pinned.

## What was not run

A real Claude or Codex in these states, Windows, and a full disk. The Codex cases ran in tests, with
the protocol check or the host call replaced.

## What still ends a launch

A journal behind a link and a journal whose identity differs from its folder's raise `SessionError` as
before: those are records that may have been put there by something else. A pin that belongs to another
activation is still never overwritten; the activation that met it stays pending.
