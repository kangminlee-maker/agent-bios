---
created_at: 2027-01-01T13:00:00+09:00
head: a1d29e47          # the commit the content was true at
kind: review
supersedes: —
---

# The launcher's version and update notice

This closes F-50 of `FINDINGS.md` for macOS and Linux with npm, and leaves the rest of it open under the same number.

The launcher read its version from a file the retired global installer wrote, so a private installation showed
none, and the daily lookup, which starts where the version is drawn, never started. It now reads the
`package.json` of the release it runs. The owner allowed the lookup for every private installation: "하루 한 번
npm에서 새 버전을 확인해도 돼."

## What changed with it

- The lookup starts the release's own `install.sh`, not the `agent-bios` on PATH: an installation made through
  `npx` has none there, and the one there can be another release.
- It runs in the release's folder. npm reads the `.npmrc` of the folder it starts in, so a project could have
  named the registry that answers.
- It starts once in a launch. The panel is drawn on several screens, sooner than npm answers.
- The notice is in the three UI languages. Where `agent-bios` is on PATH it names `agent-bios update`, which prints
  the command to run; an installation through `npx` or from a clone has no such command, which the review found.
- `test_instructions_ui_entrypoints` opens the real launcher, and with the version shown it would have asked the
  real registry; it sets `AGENT_BIOS_UPDATE_CHECK=0`. It was the one test found to start a lookup, by running the
  launcher's tests in a copy that logged each start.

The record stays under `$HOME`, where `install.sh` writes it, also for an installation whose
`AGENT_BIOS_STATE_DIR` is elsewhere. Moving it was tried and taken back: it holds a public version number, and
the distill driver's table of writers rests on that fixed place.

## What was run

- The new tests in `compose/test_instructions_update.py` failed before the change and pass after it.
- The real launcher, installed into temporary homes and drawn in a terminal of 100 columns: with a stand-in npm
  (English and Korean) the first launch showed the version, the second the notice, and npm ran once, in the
  release's folder; with the real npm the answer was the installed version and no notice showed.
- Not run: Windows, where only the version is meant to show.
