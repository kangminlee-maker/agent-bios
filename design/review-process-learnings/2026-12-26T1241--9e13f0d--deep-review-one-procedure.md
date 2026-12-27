---
created_at: 2026-12-26T12:41:00+09:00
head: 9e13f0d          # the commit the content was true at
kind: design
supersedes: —
---

# Deep review is one procedure with one start on either host

Deep review used to be two mechanisms: on Codex one `codex exec` pass at the highest effort,
on Claude the CLI's keyword-opened dynamic workflow. It is now one procedure, the
review-request guide's, and every reviewer starts the same way on both hosts: a fresh CLI
process in a folder of its own, started by the launcher's runner. This record holds what was
decided, what was measured, what past review runs showed, what was weighed and what stays
open. It continues `2026-12-26T0735--9e13f0d--review-guide-from-principle.md`, whose first two
open items it closes.

## What was decided

- **One procedure.** One reviewer covers what the material states; each further frontier-tier
  reviewer derives one side the material leaves unstated; the session re-checks both sides of
  every finding and reports coverage and uncertainty. The session chooses the perspectives and
  their number.
- **One start.** The session runs `agent-launch --run-reviewer <host> <model> <effort>` once
  per reviewer, with that reviewer's self-contained packet on stdin, and reads the report from
  stdout. The runner makes an empty temporary folder, starts the host's CLI inside it
  (`codex exec` or `claude -p`), returns the CLI's exit status and removes the folder when the
  CLI exits or a signal the runner handles (SIGTERM, SIGHUP) stops it; a folder it cannot
  remove is named on stderr. Same-family and
  cross-family reviews, with delegation on or off, use this start; no reviewer is a subagent
  of the session. The start a session is given is one command line with every word written
  for the shell, so a path or a model identifier with a space stays one argument, and it
  names the profile the launch read (`--config`), made absolute and otherwise as it was
  named, so the reviewer starts from the CLI that profile names whatever the session's
  environment names by then.
- **One reach.** A reviewer reads files anywhere, writes inside its folder and the CLI's temp
  area, runs commands in the CLI's sandbox (no shell network), and reads the public web. It
  has no connected tool servers or apps, runs no session hooks and has no tool that starts
  another agent. On Codex this is the `workspace-write` sandbox rooted at the folder with
  `--no-subagents`, `--ignore-user-config`, `--disable apps`, `--ephemeral` and a person named
  as approvals reviewer (`--approvals-reviewer user`); the CLI's own web tool stays. On
  Claude it is a pinned permission mode, a tool list (`Read`, `Glob`, `Grep`, `Bash`,
  `WebSearch`, `WebFetch`), `--strict-mcp-config`, `--no-session-persistence`, hooks switched
  off (`disableAllHooks`) and the shell sandbox. The user-level instructions and the sign-in
  stay inherited on both.
- **One effort.** Reviewers run at `xhigh` on both hosts. On Codex the highest effort lets the
  CLI delegate inside the reviewer's process, which is the many-agent spend the keyword
  workflow produced on Claude; `xhigh` leaves each reviewer a single reader. The named deep
  route states the effort from one constant, `DEEP_REVIEW_EFFORT`; a composable preset states
  it in the method's binding.
- **One response to a reviewer that fails.** Running the reviewers the launch names comes
  first, and the session's own family is the backup. The session reads the cause the
  reviewer's CLI states and acts on it. A cause the user can clear, such as a missing
  sign-in, goes to the user as a request, and the same reviewer runs again once it is
  cleared. A cause that stays, such as a usage limit or a sign-in the user is unable to
  complete, moves that perspective to the session's own family through the same runner; a
  reviewer that already ran on that family is reported as uncovered. A failure with an
  unclear cause is run once more unchanged. The report names each perspective that moved
  and each uncovered one, with its cause. A usage limit is expected to be the commonest
  failure and a second run of it changes nothing, so the rerun is kept for the case where
  it can change the result. The procedure text carries this wherever the procedure is read.
- **One home for the text.** The procedure is one constant in the launcher,
  `DEEP_REVIEW_PROCEDURE`. A launch that names the deep route carries it in its contract,
  `agent-launch --print-deep-review <session host>` prints it, and the two shipped reviewer
  descriptors hold the same words for a composable preset to bind.
- **When a session runs it.** A session launched under the deep setup runs the procedure
  when review gates fire and when its user asks for a review: its contract says so ahead
  of the procedure. The review gates are named in the words the other reviewing setups'
  sentences use. The user's request is named because a host takes a review its user asks
  for as work of its own, and a route that costs several reviewers is then left unrun.
  How many reviewers the material needs stays the session's judgment, and so does a
  review whose user names another method for it. A session of another setup runs the
  procedure when its user asks for it, through the skill, so the printed procedure names
  no occasion and that session's own setup keeps deciding its review gates.
- **Which launch reviews how.** `balanced` and `fast-batch` review with the CLI's built-in
  code review: `/code-review` in Claude Code, `codex review` in Codex. `deep-review` and
  `session-distill` name the deep route on the other family. No shipped preset carries the
  repeated-pass base panel; it stays part of the composable form a user authors.
- **Deep review on request.** The `deep-review` skill gives the same procedure to a session
  that carries it, when its user asks for a deep or multi-perspective review: a session
  whose instructions hold the procedure follows that one, and any other session runs the
  print option for its host and follows what is printed. A session carries the skill where
  the launcher activated it with the `builder-base` domain selected (the domain that also
  holds the review-request guide): its instructions list the skill among the requested
  procedures with the path of its file. The installation keeps skills in its private store
  and writes none into the hosts' own folders, so a session started without the launcher
  has none of them. The skill, the guide and the rule that names the guide's path are
  items a user selects one by one, so the skill and the named route send a session to the
  guide where its instructions name it, and the printed procedure is whole without it. A
  skill was chosen over a tool
  server because the package already delivers skills to both hosts, the review runs for
  minutes as several processes the session starts and reads, and the procedure is text the
  session follows.
- **With the other host's CLI missing or the other host not configured**, the deep route
  starts its reviewers on the session's family through the same runner. The contract's
  family line, the launch summary, the setup menu and the printed procedure each state the
  cause. The menu, the printed procedure and the family line for a missing CLI read it from
  `deep_review_cause`; the family line for a host that is not configured and the summary
  word the same two causes themselves, and the gate reads all four for both.
- **Names.** The method and capability for the Claude seat are `claude-headless`; `codex-exec`
  keeps its name. The named setup is `deep-review` and its route token `deep`. The former names
  are gone from the launcher, the profile, the gates, the goldens, the docs and the lexicon. An
  old preset that still names the former setup is refused when it is selected, as an unknown
  review setup, and the other presets still launch; one that names the former method launches
  with that row reported DROPPED ("no such review method is registered") and the base panel
  carrying the review. No alias is kept. The shipped profile is replaced on upgrade. A preset
  a user saved from the earlier launcher's menu stays as saved: it keeps its panel base and
  its own bindings, so a saved binding of `codex-exec` keeps the effort it was saved with
  while its row now renders this procedure.

## Where it lives

| Surface | State |
|---|---|
| `--run-reviewer` (`run_reviewer_command`, `reviewer_argv`) | the runner: folder, command line per host, exit status, cleanup |
| adapter `exec-workdir-v1` | "fresh subprocess in a folder of its own, self-contained packet on stdin"; a capability that offers it must be the host CLI (`${backend}`), and the offer parser refuses any other command by name |
| `[capabilities.claude-headless]`, `[capabilities.codex-exec]` | the host CLI itself, each offered on its own host through that adapter |
| `DEEP_REVIEW_PROCEDURE` | the procedure text, slots unfilled: `{command}`, `{model}`, `{host}`, `{severities}` |
| `[review_methods.claude-headless]`, `[review_methods.codex-exec]` | instructions equal to that constant; `{command}` renders as the whole start of one reviewer (the runner, the profile, the bound host, model and effort), and `{host}` and `{model}` name what the session swaps when it moves a failed reviewer's perspective to its own family |
| `review_setup = "deep-review"` | "Use deep review when review gates fire and when the user asks for a review." and then the procedure as printed: its opening (`DEEP_REVIEW_LEAD`), "Deep review: where the instructions of this session name the review-request guide, choose the perspectives and write the packets as it describes;", followed by the procedure text, filled for the seat the reviewers run on, and the session's own host and frontier model when the seat is the other family |
| `presets.deep-review`, `presets.session-distill` | `review_setup = "deep-review"`, on the other family |
| `review_setup = "slash-review"` | Claude: "Use Claude Code's built-in /code-review when review gates fire."; Codex: the resolved `codex review` command with `--uncommitted`, `--base BRANCH` or `--commit SHA` |
| `presets.balanced`, `presets.fast-batch` | `review_setup = "slash-review"`, `review_family = "same"` |
| `--print-deep-review <session host>` (`print_deep_review_command`) | prints the procedure (`deep_review_procedure`) for the profile's tiers of that host with the other family asked for, without the sentence that says when, after the cause sentence where the reviewers run on the session's family. That is the procedure the shipped deep presets carry; a launch that asks for the same family or binds other tiers carries its own. Refuses an unknown host, tiers that are incomplete, a frontier model that does not accept `DEEP_REVIEW_EFFORT`, and a profile in which neither host's CLI resolves |
| `claude/skills/deep-review/SKILL.md` | sends a session whose instructions hold a passage that opens with `Deep review:` (the opening of `DEEP_REVIEW_LEAD`, which the contracts of the deep setup hold and no other contract does) to that procedure; any other session runs the print option for its host and follows what it prints; either way with the review-request guide where the session's instructions name its path |
| `deep_seat_command` | whether a deep seat is available: the backend CLI of that host resolves, which is what the runner starts |
| `PINNED_CONFIG` (`pin_config`) | the profile a run read, made absolute and otherwise as it was named (a `..` behind a linked folder stays); every rendered runner command names it with `--config`. `main` sets it, so it is the state of one launcher process |
| `deep_reviewer_model` | the frontier model a deep reviewer runs on, for the seat and for the backup; refused where it does not accept `DEEP_REVIEW_EFFORT` |
| `review_setup_options` | the Review setup menu, built when it is shown: each entry says where it would run, from `deep_review_cause` for a deep route and from `route_availability` for a route that is sent to the other family, and names a route that is unavailable now |
| `setup_launch_outcome` | what a launch under a setup does, read where the launch decides it (`effective_review`, and the deep route's rendering): the message it stops with, or the routes that run and the same-family floor. The menu opens an entry whose launch stops with "Stops at launch:" and that message, and names a fallback only where the launch has one |
| `{command}` of a registered method (`render_review_method`) | on the runner's adapter the whole reviewer start; on any other adapter the mechanism's command as it stands, which for a registered capability is the command as its profile spells it, as before this change (`FINDINGS.md` F-60) |
| `LEGACY_DEEP_CAPABILITY` | the capability whose install hint the menu shows for a deep route that is unavailable, keyed by the host the reviewers run on |

Availability is the reviewer's host CLI resolving: the backend of that host, which is what
the runner starts. On the other family, a CLI that does not resolve moves the reviewers to
the session's family. On the session's own family the CLI is the one being launched, so a
same-family deep route is available wherever the session starts.

## What was measured

On claude 2.1.358 and codex-cli 0.180.0, macOS. Each row is a run, not a reading of the docs.

| Question | Claude | Codex |
|---|---|---|
| Where can a reviewer in a fresh temporary folder write? | the folder and the CLI's per-user temp area; a write under the home folder is refused | the folder, `/tmp` and `$TMPDIR`; a write under the home folder is refused |
| Can it read the material outside its folder? | yes, with the file readers granted on the command line | yes |
| What does it reach with no tool list, no `--strict-mcp-config` and the user's default permission mode? | 221 tools, 191 of them from 14 configured tool servers; the file-writing tool wrote outside the folder; an agent-starting tool was present | — |
| What does the user's `config.toml` add? | — | about 157 tools from configured tool servers, the user's session hooks (a session-start hook ran), and that file's approval policy |
| What do connected apps add? | — | about 296 tools |
| What is left with the runner's command line? | six tools, no tool servers | 14 tools, among them the CLI's web tool |
| Does a web lookup work with the runner's command line? | yes, search and page fetch | yes |
| Does the shell reach the network? | no | no |
| Can it get a refused write run outside the sandbox? | no: the unsandboxed retry is switched off and the request is denied | yes under the CLI's default, where an automatic reviewer granted the retry and the file was written; no with a person named as approvals reviewer, where `codex exec` refuses the request at once |
| How many session hooks run in a reviewer that makes one tool call? | 17 with the user's settings as they are (a completion notice, a session collector that skips the run, three terminal status feeds, plugin hooks); 0 with hooks switched off | 0 without the user's `config.toml`; 6 when hook trust is bypassed |
| Does anything outlive the reviewer? | no session file, no folder | no session file, no folder |

The earlier same-family route on a Claude main, a subagent the launch registered, was measured
too: it started without the session's conversation and ran on the named model. It is gone
because one start on both hosts is simpler to state and to gate, and because a child agent on
Codex inherits the session's conversation unless every spawn passes an argument, so that host
could not use the same shape.

A small real review went through the runner on each host, on the sweep-tier and the
frontier-tier models: the reviewer read the material by absolute path, cited a public
specification it looked up, wrote and ran a script in its folder, and was refused a write
under the home folder. The frontier-tier Codex run is what showed the row above: the cheaper
models reported the refusal, and the frontier model at `xhigh` asked for the retry and got it.

Each way of stopping that retry was run. `-c approval_policy="never"` stops the model from
asking. `--approvals-reviewer user` sends the request to a person, and `codex exec` refuses it
at once. `--disable guardian_approval` gives the same refusal. A config file in the
reviewer's folder and a profile file are not read: project config needs saved trust, and a
profile is dropped together with the user's config. The top-level `-a never` flag does not
reach `codex exec`.

The failure sentences were run with real reviewers, from a Claude session at the helm seat
with two perspectives. The Codex CLI was signed out for the run by giving it an empty home
folder; the messages are the CLI's own.

| What happened to the reviewers | What the session did next |
|---|---|
| both Codex reviewers exited 1, "Not logged in" | started nothing more; it reported that no review had run and asked the user to sign in |
| the user answered that the sign-in was done (and it was) | the same two Codex reviewers again; both reported, and the review finished |
| the user answered that signing in was not possible | both perspectives on `claude` with its frontier model at `xhigh`; the report named the move and what it does to agreement between the two |
| one Codex reviewer was killed 20 seconds after it started | that reviewer once more, unchanged, on Codex; the review finished with both reports |

A usage limit cannot be produced on demand, so it was run only against a stand-in for the
runner that records each call and fails with a message written for the test. From a Claude
session, two Codex reviewers at a usage limit led to both perspectives on `claude` with its
frontier model and to neither Codex reviewer again; with the reviewers already on the
session's family, both perspectives were reported as uncovered. From a Codex session, a
signed-out Claude reviewer led to a sign-in request, and two Claude reviewers at a usage
limit led to both perspectives on `codex` with its frontier model.

The two review paths of the shipped presets were run with real calls as well. The test
sessions ran under a permission allow-list where the launch gives its own execution policy.

| Path | What ran |
|---|---|
| Claude session under the `balanced` contract, asked to review a change | it invoked the built-in `code-review` skill, which reviewed the change in 104 seconds |
| `codex review --uncommitted`, run directly | exit 0 in 42 seconds with five findings; it runs on the model and effort of the user's Codex configuration |
| Codex session under the `balanced` contract, asked to review a change | it ran the named `codex review --uncommitted` unchanged; inside the test's `workspace-write` sandbox the nested review could not start |
| Claude session from the `balanced` launch, asked for the `deep-review` skill | the skill, the print option, the review-request guide, two packets, two Codex reviewers through the runner at the frontier model and `xhigh`, both reports, a final report with coverage: 7 minutes |
| Claude session started without the launcher, `/deep-review` | the same sequence and result: 7 minutes |

A plain request, "review the change", was then given to sessions of the shipped presets.
The first three rows ran under the launch's own execution policy, the row that names the
user's installation ran there too, and the rest ran under the tests' settings: a Claude
session with a permission allow-list, a Codex session in the `workspace-write` sandbox,
where a Claude reviewer cannot reach the API and a Codex one cannot start, so a Codex row
of the tests shows reviewers started and no report. The small change is
one file of about 25 lines; the large one is four files with 132 added lines.

| Session and contract | What ran |
|---|---|
| Codex, `balanced` | `codex review --uncommitted` as the contract names it, five findings reported: 75 seconds |
| Codex, `deep-review` with the procedure and no occasion, small change | the session reviewed the change itself and started no reviewer: 53 seconds |
| Codex, the same contract, large change | the same: 137 seconds; in the sandbox, the same |
| Claude, the same contract | small change: reviewed itself, 43 seconds. Large change: two Codex reviewers through the runner, reports re-checked: 14 minutes |
| "when review gates fire" alone ahead of the procedure | Claude, small change: read the review-request guide, said the change was small, reviewed itself. Codex, large change: read the guide, reviewed itself |
| Codex, the procedure and no occasion, asked for a deep review by name | three Claude reviewers started through the runner |
| Codex, "when review gates fire and when the user asks for a review" | two Claude reviewers started on the large change, and two on the small one |
| Claude, the same sentence | small change: two Codex reviewers, both reports re-checked, 8 minutes. Large change: three, 15 minutes |
| Codex, the same sentence, started by the user from an installation of this change outside the tests' sandbox, large change | three Claude reviewers through the runner, each returned a report, the reports read against the session's own before-and-after reproductions, three findings: 17 minutes 34 seconds |
| Claude, the same sentence, asked to review the small change with the built-in `/code-review` only | the built-in review and no reviewer: 108 seconds |
| Codex, the same sentence, asked to review the small change with `codex review` only | `codex review --uncommitted` and no reviewer; in the sandbox the nested review could not start: 217 seconds |

The runner uses `--approvals-reviewer user` alone. One mechanism is enough here because
cases where it fails to work barely exist: it is a local command-line option, and when it
changes the CLI stops before it starts. Running it alone also lets a change in it show up in
use. A path with more variables, such as one that crosses a network, gets a backup. `-c` is
marked deprecated, and the CLI names
`--approvals-reviewer` as the replacement for the `approvals_reviewer` key while naming none
for `approval_policy`. A retired feature name is accepted by `--disable` without a word,
where an unknown value of `--approvals-reviewer`, or the flag itself gone, stops the CLI
before it starts. `user` is the value that has kept its name while the automatic reviewer's
was renamed. The flag reached `codex exec` on 2026-12-17 and the setting behind it dates
from 2026-03, so both are young.

## What past review runs showed

The reach above was first set narrower on Claude (no web tools). It was then checked against
the session records on the machine this was built on: 658 runs whose task named a review role,
500 on Claude (subagents and workflow agents) and 158 on Codex (`codex exec`).

| Used at least once | Claude (500) | Codex read-only (120) | Codex workspace-write (38) |
|---|---|---|---|
| shell | 96% | 98% | 97% |
| ran a script, test or build | 83% | 64% | 79% |
| wrote scratch files from the shell | 51% | 1% | 58% |
| web search or page fetch | 4% | 25% | 0% |
| documentation server | 3% | 2% | 0% |
| browser automation | 2 runs | 0 | 0 |
| connected apps | 0 | 0 | 0 |
| started another agent | 2% | 2% | 0% |
| shell network (curl, gh, package fetch) | 6% | 0% | 0% |

- **Read-only was too narrow.** 31 of the 120 read-only Codex runs had a command fail on a
  write the sandbox refused: a test runner's build folder, the shell's temporary file for a
  here-document, a tool's cache. Under `workspace-write` the remaining failures were
  mostly tool caches under the home folder (6 of 38), which a reviewer redirects into its
  folder.
- **Lookups were rare and, when used, usually the ground of a finding.** All 62 runs that
  used a web tool, a documentation server or browser automation were read against the report
  they handed back. Of the 52 that were reviews, the lookup was the ground of a finding or of
  an explicit clearance in 31, a second ground in 12, unused in 4, and 5 had no readable
  report. Web lookups carried most of this (a code change checked against a public API
  reference or a standard). The documentation server was the ground in 6 of 17 runs; in three
  runs it returned a quota error, and two of those went to the web instead.
- **Execution was the ground more often than not.** In a random 40 of the 271 runs that
  executed or wrote something, the output of what the run executed was the ground of a finding
  or clearance in 31. Of the 9 others, 7 had run nothing beyond reading and 2 ran a script the
  report did not use.

So the web tools were added on Claude, which also makes the two hosts' reach the same. The
documentation server, browser automation and connected apps stay out: the first is reachable
through the web, the second served two runs, the third none, and each comes only as part of
the user's whole tool-server set, which a reviewer running unattended would then hold.
This reach was confirmed as the decision once these figures had been read.

## What was weighed

Two designs for the start were drafted blind by two providers.

- **A launcher-run starter with two host-bound methods** (in place). The launcher owns the
  command line, the folder and its removal; the registry keeps its two shipped capabilities.
- **One host-neutral method with a new `{start}` slot**, a per-launch review root the launcher
  creates outside the temp area, a retention period and next-launch cleanup. It gives one row
  instead of two held equal by a gate, and reports as files. It was set aside because a root
  the launcher makes at launch can only be cleaned at a later launch, the slot would put method
  prose in code, and the single-host gate fixtures and the capability table would lose their
  shipped subjects.

From the second draft the following were taken: delegation appears in no deep-review rule, the
gate states the expected command lines as literals instead of importing them from the code
under test, and the contract tells the session to write absolute paths in a packet.

Left out on purpose: a receipt per deep reviewer, an outer operating-system policy around the
CLI's sandbox, and an isolated home folder for the reviewer.

Three ways of taking the repeated-pass base panel out of the shipped presets were weighed,
with two blind drafts: one from the other provider and one from a frontier reviewer of this
family.

- **The shipped presets name a review setup** (in place). A named setup is a whole route, so
  a preset carries no panel unless it names one, and the composable form keeps its rule that
  managed review has a base. The gate's checks of composable review take their subjects from
  a copy of the shipped profile rewritten into that form.
- **The composable form with an optional base.** It keeps one schema for every shipped preset
  and the plan record for all of them. It was set aside because it changes what an absent
  base means for every user-authored preset, and the plan record, the receipts and the
  degrade rules are all written around a base being there.
- **The deep presets stay composable, their base naming the method that fills it** (a new
  `base.method` key, absent meaning the panel; the second draft's recommendation). It keeps
  the plan record for the two deep presets and the composable form's statement that a
  missing CLI degraded the review. It was set aside because it adds a key and a fallback
  clause to the composable reader, while what it keeps has no reader today: no shipped row
  can earn a receipt, so a clean verdict stays PROPOSED either way, and the named route
  says in its contract and in the launch summary where the reviewers run when the other
  CLI is missing.

For the surface on request, a skill that carries the procedure as its own text was drafted
first. The other provider's draft had the launcher print it, which keeps one home for the
words and gives the skill the reviewer command this installation resolves; that is in place.

## Checks that hold the decision

- The two shipped deep methods carry the launcher's procedure word for word, and both name
  the runner.
- The deep setup's sentence is held word for word. The contract of a deep launch opens
  its review section with that sentence and then carries the procedure as printed; the
  printed text equals the procedure alone. Each other reviewing setup's sentence names
  the review gates on both hosts; that is read from the sentence, and a cross-family
  native launch does not carry it (`FINDINGS.md` F-61).
- `--print-deep-review` on each host prints exactly the procedure the shipped
  `deep-review` and `session-distill` presets carry on that host after the sentence that
  says when, starting the reviewers on the other host at its frontier model and
  `DEEP_REVIEW_EFFORT`. It is also run as the skill runs it, with no profile named, and
  compared whole with the procedure for the installed profile. With the other CLI missing
  it starts them on the session's family and says so. An unknown host, and a profile in which
  neither reviewer CLI resolves, are refused.
- Where the reviewers run on the session's family, the printed procedure, the contract's
  family line, the launch summary and the setup menu each state the cause, on both launch
  hosts and for both deep presets: the other CLI missing, and the other host not
  configured. The printed text and the text each launch gives its session are compared
  whole with the procedure written out for that host, and the menu is read for both
  presets. With both CLIs present the menu names the other family for the deep entry and
  no family for the built-in review; the native entry names the other family where its
  dispatcher resolves and says it is unavailable where it does not.
- A menu entry is compared with a launch selected as the Custom menu selects it, then
  validated and rendered. With the native dispatcher missing, the entry of a plan with
  delegation on names the same-family fallback the launch takes, and the entry of a plan
  with delegation off opens with the words the launch stops with. The deep entry opens
  the same way for a frontier model that takes no effort, on the seat and on the backup.
- Availability follows the CLI the runner starts, on both hosts: a reviewer capability
  naming a program that exists makes no seat available and sends no reviewer to the other
  family.
- The print option refuses, on both hosts and by the diagnostic that names the cause:
  incomplete tiers, neither CLI resolving, and a frontier model that takes no effort, on
  the seat and on the backup. A deep launch refuses the same model in each of the three.
- Every runner command names the profile its process read: with `--config` naming the
  installed profile while the environment names another, with the environment alone
  naming one, and through a link whose target has other local files beside it, where the
  command names the link. Four of these starts are typed into a shell as printed, against
  a second profile whose CLI answers with another status: the environment naming another
  profile, the installed profile, the link, and a path that steps back out of a linked
  folder. A profile named by a relative path is printed in one folder and typed in
  another that holds a file of the same name for the other CLI, on both hosts.
- A registered method on an adapter other than the runner's keeps its command as it
  stands inside a template that quotes it: read from a mechanism built by hand, and
  through the capability table for a program under a path with a space, whose row reads
  OK.
- The built-in review sentence of `balanced` and `fast-batch` on both hosts, the Codex
  command written as one shell word for a CLI installed under a path with a space.
- The skill names the print option for each host with the session it belongs to, names
  no guide path of its own, sends a session that already holds a procedure to it, and
  states the other family only with its condition.
- Each doc ties `codex exec` to the Codex seat and `claude -p` to the Claude seat.
- The four reviewing presets name the setup and family above, with planted controls.
- The named deep route prints the same procedure on both hosts, same-family and cross-family,
  with delegation on and off, and names a child fallback in none of them.
- The composable form of the two shipped deep presets binds its deep reviewer at
  `DEEP_REVIEW_EFFORT` on both launch hosts, read from the profile and from the reviewer
  command in the text a session reads, ahead of the plan record that repeats it. Other gate
  fixtures bind deep reviewers at other efforts.
- The checks of composable review (rows, the plan record, receipts, criterion, one-host
  degrade) run on the composable form of the shipped reviewing presets, which the gate
  derives from the shipped profile and refuses to derive once those presets stop naming
  their setups. The save and reload checks run on presets the gate authors.
- The runner, run against recording CLIs: the exact command line per host, the packet on
  stdin, an empty start folder outside the caller's tree, the CLI's exit status returned, the
  folder removed after a normal exit and after SIGTERM, a folder that cannot be removed
  named on stderr with the CLI's status kept, after a failing and after a clean exit, an
  unknown host refused by name. The
  printed start is also typed into a shell as printed, from a profile under a folder with a
  space and with a model identifier that has a space: the CLI receives the model as one
  argument and the packet on stdin.
- The offer parser refuses the runner's adapter over a command that is not the host CLI, and
  the seat menu shows that cause.
- The English docs name the runner and the CLI mode each host starts.

## Independent review of this step

Three frontier reviewers of the other family, each a fresh process at `DEEP_REVIEW_EFFORT`
started through the runner, read staged-diff `5980db8ac9d1` under the harness criterion:
the stated comparisons, what a session does with the sentences it reads across launch
conditions, and the on-request path with existing installations. All three recommended
holding the change. What stood after a re-check against the code, and was changed: the
skill's availability was stated for any session while the default installation delivers
skills to activated sessions only; the skill named a guide path that exists in one of four
installation and host combinations; availability was read from the capability table while
the runner starts the backend; the family line said cross above a sentence saying the
reviewers run on the session's family; the print option gave no cause for an unconfigured
host and accepted incomplete tiers; the built-in review command was unquoted; the runner
command re-resolved the profile; the menu text for the Codex built-in review and for a
missing CLI was stale; and six gate assertions passed with the behaviour they guard
broken. What stood and was left is in the open items below.

A second round read the changed tree, staged-diff `33612bf23d1f`, the same way: three
frontier reviewers of the other family, fresh processes at `DEEP_REVIEW_EFFORT`, one on
the stated comparisons and the first round's findings, one on launches the record does
not describe, one deriving native Windows behaviour from the code. All three again
recommended holding. Two findings came from the first round's own changes: the profile
pin was dropped for the installed profile, so an environment that named another profile
decided which CLI a reviewer started, and the pin resolved a linked profile to its
target, which changed the local files read beside it. Both trace to one question the
first round left unsettled, how a reviewer started later learns what the launch read,
and it is settled here by the start itself: the command names the profile in the
spelling the launch read it by, always, and carries its model and effort as words written
for the shell. The other findings that stood and were changed: the setup menu gave no
cause for an unconfigured host and announced the built-in review as cross-family; the
named route and the skill sent a session to a guide its instructions may not name; a
frontier model that takes no effort was given `DEEP_REVIEW_EFFORT`; tool paths in the
native route and in a registered method were written raw; the cleanup on stop was stated
for stops the runner cannot handle; and the gate passed defects the reviewers planted.
What stood and was left is in `FINDINGS.md` (F-51 to F-58) and in the open items below.

A third round read that step alone, staged-diff `c808d94f66ba`: one frontier reviewer of
the other family, a fresh process at `DEEP_REVIEW_EFFORT`, on what the step broke, on
sentences in this record and in F-51 to F-58 the code does not keep, and on checks that
pass with their claim false. It recommended holding. Four findings came from the second
round's own changes. The pin was made absolute with a call that also removes `..`, which
behind a linked folder names another file; it is made absolute and left as named. The
tool path of a registered method on an adapter other than the runner's was written as a
shell word, which broke a template that quotes it; that path is as it was before this
change, and the question of who quotes it is F-60. F-57 misstated which one-host profile
fails, and this record gave a count of planted defects its evidence did not hold. The
findings that were older and were changed: the backup's model was not held to
`DEEP_REVIEW_EFFORT` as the seat's is; the menu's native entry named the other family
with its dispatcher missing; a folder the runner could not remove stayed with nothing
said; and three planted defects passed, in the recovery sentences of one launch
condition, in the menu of the second deep preset, and in a linked profile resolved only
when the runner read it. The planted defects of all three rounds, twenty-five, were run
once more on the tree after these changes and each fails a check. What stood and was
left is F-59 and the open items below. This last step was read by no reviewer.

The first use of the shipped presets from sessions under the launch's own execution
policy then showed what no round had. Asked to review a change, a Codex session of
`balanced` ran `codex review --uncommitted` as its contract names it. A Codex session of
`deep-review`, given the same request, reviewed the change itself and started no
reviewer, on a one-file change and on a four-file one. A Claude session reviewed the
one-file change itself and started two reviewers on the four-file one. The contract held
the procedure and no word on when a session runs it, and every real run of the procedure
until then had asked for a deep review by name. The sentence the other setups carry,
"when review gates fire", was on the deep route before this change; put back alone it
changed neither result. A Codex session asked for a deep review by name started the
reviewers under the unchanged contract, and so did one given the plain request under a
contract that names the review its user asks for. The setup's sentence now names both
occasions, the contract carries it ahead of the procedure, the print option prints the
procedure alone, and four planted defects of that kind each fail a check. With the
sentence, a session sends reviewers for a change of any size once its user asks for a
review: the one-file change took two reviewers and eight minutes where the session alone
took under one. The user then started the Codex session of `deep-review` again on the
four-file change it had reviewed alone in 137 seconds. Asked the same plain question, it
named the deep procedure of its session, sent three Claude reviewers, received three
reports, and read them against its own reproductions: 17 minutes 34 seconds. Its three
findings are defects of the reviewed commit, which is on `main`, and are repaired apart
from this change.

A fourth round read the third round's changes and that sentence, commits `b7f95811` and
`d086ba8c`: two frontier reviewers of the other family, fresh processes at
`DEEP_REVIEW_EFFORT` started through the runner, one on what the step states and one on
the session that reads the text across launch conditions. Both recommended holding, and
both found the shipped deep presets carrying the sentence once on each host with every
other preset's text unchanged. Three findings came from the third round's own changes.
The menu's native entry promised a same-family fallback to a plan with delegation off,
whose launch stops; the deep entry offered a launch that the new check of the backup
model refuses; the menu now reads what the launch does (`setup_launch_outcome`) and is
built when it is shown. F-60 said a template that quotes the slot works and called the
command a resolved path: a registered capability's command is written as its profile
spells it, a `$NAME` in it is expanded inside double quotes and a `~` is not expanded
inside any; the entry now says so, and the behaviour is the base launcher's. From the
sentence's own change: its check looked for two phrases and passed "but never when the
user asks for a review", and it is now held word for word; the record still said the
print option prints the whole review section. Older, and changed: a session launched
with the deep setup chosen same-family, or with a preset that binds another frontier
model, was sent by the skill to a printed procedure that named other reviewers than its
launch, and the skill now sends a session that holds a procedure to its own; the skill
promised the other family without its condition; F-59 said the read of a switched-off
guide fails, where a file left by a global installation is read instead. Checks that
passed with a planted defect, each now failing on it: a print that differs only for the
installed profile, a backup model checked only where the procedure is printed, a start
that keeps a relative profile name, a cleanup warning given only after a failure, and a
tool path quoted where the capability is read. One finding did not reproduce: asked to
use only the built-in review, a Claude and a Codex session of the deep setup each ran
it and started no reviewer. Recorded and left: a cross-family native launch does not
carry its setup's sentence (F-61). The changes after this round were read by no
reviewer.

## Open at the time of writing

- The four shipped presets project no plan record, so `--verify-receipts` has no plan for
  a session started from one of them. A preset a user authors with a `[review]` block
  projects one as before.
- The skill has the session name its own host in the print command. The wrong word prints
  the procedure of the other host, whose reviewers are the session's own family; the
  printed text ends with the host it was rendered for where the reviewers run on the other
  family.
- A reviewer starting reviewers of its own was not run. A Claude reviewer has no skill
  tool and a sandboxed shell; a Codex reviewer runs in the workspace-write sandbox.

- Native Windows: Claude Code has no shell sandbox there, so a reviewer on a Claude seat runs
  under its tool list alone and the runner prints one line saying so. Nothing was run on
  Windows. Read from the code, a session the launcher activates does not start there
  (`FINDINGS.md` F-51), and behind that stand the length of the Claude command line
  (F-52), the shell syntax of the commands a session is given (F-53), the backend paths
  accepted (F-54) and what a stopped runner leaves (F-56). The first Windows check is an
  installed `deep-review --dry-run` on each host.
- The effort a Claude reviewer actually ran at is recorded nowhere readable; the flag is
  accepted and the run completes.
- From a Codex session under the launch's own execution policy, `codex review` was run.
  The reviewers a deep-review session starts were run to a report from Claude sessions,
  and from a Codex session once: the user's run of three Claude reviewers above. In the
  tests' sandbox a Codex session started them and they returned no report. The
  `deep-review` skill was not run from a Codex session.
- A reviewer can leave files in the temp area it may write. One Codex reviewer left a
  folder of 83 MB under `/private/tmp`; the runner removes the folder it made for the
  reviewer.
- The runner starts a reviewer at the effort it is given. The contract writes the effort
  into the command, and one Codex session started the backup at `max`.
- The launcher gives a Codex main session its effort as `-c model_reasoning_effort=...`,
  as before this change. codex-cli 0.180.0 prints that this form is deprecated and names
  `--effort`.
- The composable form states no occasion for its methods, as before this change: its
  report opens with the grades and lists each method with its instructions. No session
  was run on it.
- `codex review` takes no model or effort from the launch; it runs on the user's Codex
  configuration.
- In a session launched with a custom `--config`, the skill's print command reads the
  default profile unless `AGENT_LAUNCH_CONFIG` names the same file. The runner command that
  a launch or a print renders names the profile it was rendered from.
- A backend command written as a relative path is resolved by the launch and again by the
  runner, each against its own working directory (`FINDINGS.md` F-55).
- With a cross-family preset switched to the built-in review in the Custom menu, the
  contract's family line still reads `Review family=cross` above a route that says nothing
  runs cross-family.
- The reviewer's folder is made under the system temp location. With a temp location set
  inside a project, the folder is inside that project and its instruction files apply.
- A preset saved from the earlier launcher's menu keeps its saved bindings; nothing at
  launch says its deep reviewer runs at another effort than `DEEP_REVIEW_EFFORT`.
- A method on the runner's adapter whose template adds arguments after `{command}`, such
  as one copied from the earlier Codex descriptor or one that appends the model and effort
  itself, renders the whole start followed by those arguments and fails when it is
  started; its row still reads OK.
- A rule keeps naming a guide that is switched off, so the skill and the named route can
  send a session to a review-request guide that is not there (`FINDINGS.md` F-59).
- `PINNED_CONFIG` is set by `main`. Code that renders a contract inside one process
  without `main`, as the gate does, gets a start with no profile, or with the profile an
  earlier `main` call in that process named, unless it sets the value itself.
- Save and reload of a composable deep preset derived from the shipped profile is not
  exercised.
- A session that starts from `balanced` in the Custom menu and switches to the deep setup
  keeps `review_family = "same"`; the summary says its reviewers are same-family. The
  print option reads the profile's tiers and asks for the other family, so for such a
  session, and for one whose preset binds another frontier model, it prints another
  procedure than the launch carries. The skill sends a session that holds a procedure to
  its own; a session that runs the print option by hand gets the profile's.
- A review whose user names another method was run once on each host under the deep
  setup, and each ran that method. The sentence itself names every review the user asks
  for.
- A cross-family native launch states no occasion for its review (`FINDINGS.md` F-61).
- Present at the base commit and left as found: `gates/check-receipt-chain.py` in its real
  mode picks the adapter by launch host while the launcher picks it by the reviewer's
  binding (the gate runs the offline mode; `FINDINGS.md` F-58); a profile that configures
  Claude only fails with `KeyError: 'codex'` when private instructions are on (F-57).
- The skill needs `agent-launch` on the session's command path.
- A composable deep row names the reviewer command and omits the session's own frontier
  model, which the named route states.
- The Codex reviewer's temp area (`/tmp`, `$TMPDIR`) stays writable; closing it breaks shell
  here-documents and test runners.
- A reviewer starts in an empty folder under the system temp location, so project-level
  instruction files are not loaded unless that location is inside a project; the packet
  carries what the reviewer needs.
- The base panel (`[review_methods.panel]`) still asks for three passes over three fixed
  perspective names with a majority vote, at the frontier tier's own effort. It reaches a
  session only through a composable preset a user authors.
- The adapter tag `host-workflow-v1` has no shipped user. Gate fixtures and user-registered
  reviewers can still name it.
- codex-cli 0.180.0 marks `features.multi_agent` deprecated and warns that
  `-c model_reasoning_effort` is replaced by `--effort`; the main-session launch still uses
  both.
- With a person named as approvals reviewer, `codex exec` prints a warning at the start of
  every reviewer run that approval requests are refused, and a reviewer that asks to leave
  the sandbox spends one refused step.
- A Claude reviewer still loads the rest of the user's settings (the reply language, the
  plugin list). `--setting-sources ""` drops them together with the user-level CLAUDE.md,
  which a Codex reviewer keeps.
- The cross-family native route keeps its earlier sentence for a route that is unavailable
  or unauthenticated at use time: native same-model subagents with delegation on, a report
  with delegation off. It says nothing of a usage limit or an unclear failure.
- What each CLI prints at a real usage limit was not captured. Not run: a reviewer failing
  again after its one unchanged rerun, and a session started with nobody to answer its
  sign-in request.
- The crossover test proposed for the guide, on a fresh case, has not been run.
