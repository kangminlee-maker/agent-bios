---
created_at: 2026-12-31T09:34:00+09:00
head: c240957c          # the commit the content was true at
kind: review
supersedes: —
---

# The open findings were checked against 0.21.8

`FINDINGS.md` held 49 entries on c240957c, the commit of release 0.21.8. Each was read against
the code of that commit by four questions with a yes or a no for an answer: do the names it
cites exist; does the state it describes still hold; do its numbers, messages and line
references match; is one of its alternatives already taken. Seven readers took a group of
entries each in a copy of the repository and reproduced what a temporary home and stand-in
hosts allow. Every answer that changed an entry was derived again, from the code or by a
second run, before the file was touched.

## Result

- 38 entries stand as written.
- 2 entries were closed: F-33 and F-57.
- 9 entries were corrected: F-36, F-58, F-68, F-69, F-73, F-75, F-78, F-79, F-80.
- 1 entry was opened: F-81.

## Closed

**F-33, a forked Codex thread's activation pins no transcript.** The entry named the measurement
that closes it: what the installed host names a fork's rollout, which id the file's
`session_meta` carries, and which file the index row of a forked thread points at. Measured with
codex-cli 0.180.0 under a temporary `CODEX_HOME`, through the app server's `thread/fork`, with no
model call:

- the fork's rollout is named with one id, the fork's own;
- its `session_meta.id` is that id, and `forked_from_id` names the parent;
- the index row and `thread.path` point at the fork's file;
- `_rollout_of_thread` resolves it by `thread.path`.

The name with two ids, which the single-id rule refuses, was not written. The launcher itself
starts a thread with `thread/start` alone. Not measured: a fork made with `/fork` inside a
session, and a fork of a thread that holds turns.

**F-57, a profile that configures one host fails when private instructions are on.** 49ab2e4e
sets the Codex templates only where the profile has a Codex table (`launch/agent-launch.py`
`main`), which is the entry's first alternative, and `gates/check_parity.py` launches Claude from
a profile that holds the Claude table alone on a private installation (`claude-alone.toml`).

## Corrected

- F-36: the room `packet.py --self-test` prints for a read packet is 975 bytes; the entry said
  449.
- F-58: the launcher's function is `derive_review_mechanism`.
- F-68: three faults where the entry had four. The print option the fourth was planted in left
  with 19b26a7e. The three were planted again on this commit and `gates/check_parity.py` passed
  each; the gate drives `customize` since 0efa230d, through the review entries once.
- F-69: 20 of the table's 35 override references are off, the launcher's six among them, and the
  numbers are this commit's.
- F-73: the refusal needs private instructions off. With them on, as install sets them, Save
  goes through. Run both ways.
- F-75: the alternative named a cleanup of snapshots, and the store has none.
- F-78: five places publish a folder by renaming it, and the app connection's
  (`compose/instructions_app.py` `register`) renames once. It is listed as not covered, with an
  alternative. Read from the code; not run on Windows.
- F-79: on Windows install reports on the PowerShell connection whichever shell it ran from;
  `shell-shadow.log` has a fixed place and holds no line for an alias or a function that exists
  when the block loads; the refusal an earlier release prints says `record`. The release notes of
  0.21.7 and 0.21.8 quoted it as `receipt` and were corrected with this record.
- F-80: this repository's `AGENTS.md` is 28,404 bytes since c0f96762 and a Codex session holds it
  whole, so the statement about it and the alternative that answered it left the entry; a
  person's file is read once more before it is put back after a failure.

## Opened

F-81: an exception in the launcher's record-keeping while Claude runs ends Claude. Two of F-66's
cases were run with a stand-in host that stays open for three seconds: the launch left with
status 2 and with status 1, and the host did not reach its next line.

## Not run

Real model calls, a Windows PC, either desktop app. What rests on those stands on the code
alone: how often F-32 occurs, the Windows entries (F-52 to F-55, F-70, F-76, F-78), and five of
F-80's measurements. F-43 and F-45 stand on the code being the code their reviews read.
