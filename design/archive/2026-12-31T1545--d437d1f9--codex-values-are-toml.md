---
created_at: 2026-12-31T15:45:00+09:00
head: d437d1f9          # the commit the content was true at
kind: review
supersedes: —
---

# Every value a Codex launch passes is TOML

This round closes F-70 of `FINDINGS.md` by its first alternative. The entry named a path with an emoji in
it. The same writer carried the whole instruction text, so an emoji in any selected rule, in the person's
own Codex instructions or in the launch contract had the same effect.

`json.dumps` writes a character past U+FFFF as two `\uXXXX` halves. TOML refuses them, and Codex takes a
`-c` value that is not TOML as the characters it is written with: the session received its instructions
as one quoted line of escapes. Seen on codex-cli 0.180.0 through the app server's `config/read`, with no
model call.

## The change

The launcher writes its `-c` strings with one function, `_toml_argument`, and the session module writes the
instruction text with `_toml_value`, which the hook values already used. Both give ASCII with TOML's own
escapes: `\uXXXX`, and `\UXXXXXXXX` past U+FFFF. A value without such a character has the bytes it had. The
contract states each path and command in the same spelling as the argument beside it, and
`instruction_value` reads the value back as TOML. A value TOML refuses, as where a path holds a name the
locale cannot decode, ends a private launch with the reason: Codex would have read its characters.

The first version left every character as it is, which needs no function of its own and is shorter on a
Windows command line. The built-in review named what it costs: a system hands an argument over in its
locale's encoding, so on Linux under EUC-KR or ISO-8859-1 the em dash the contract holds has no encoding,
and a launch that started before would end in a traceback. The hook values had that fault already and
lose it here. The length on Windows stays what it was and is F-52's.

## What was run

- Two new tests, one for the session module and one for the launcher's projection with the emoji in the
  template folder, a description, the cache folder and a server command. Both failed on d437d1f9, and
  their ASCII assertions failed on the first version.
- codex-cli 0.180.0 on macOS, no model call: the launcher's own projection of the `balanced` preset with
  emoji paths, plus a line of Korean, an emoji and DEL, came back from `config/read` exactly, and each
  child's configuration file it named was there.
- The stored review cells are unchanged.

## What was not run

A model turn, Windows, and a Linux system whose locale is not UTF-8.

A Codex session pinned before this change keeps the arguments it was started with, so one that had such
a character resumes with the same unread value; a new session has the text.
