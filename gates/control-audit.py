#!/usr/bin/env python3
"""Which checks have a negative control, decided by removing them one at a time.

AGENTS.md states the revert test in prose: a control must be MISSED when its check is
reverted, because a control written against a bug it does not test survives a faithful
revert. Prose ran it by hand, and by hand it was skipped — three controls in one session
were fake, two of them only found because someone remembered to try.

The mechanization is mutation testing scoped to failure emissions. For each statement that
makes a gate fail, neuter that statement alone and run the gate's own `--self-test`:

  self-test FAILS  -> KILLED   — some control depends on this check
  self-test PASSES -> SURVIVED — nothing in the self-test notices this check is gone

A survivor is not automatically a defect. Non-vacuity guards fire only on a broken subject
set, and no ordinary control reaches them. That is why this DISCLOSES and exits 0 rather
than blocking: which survivors deserve a control is a judgement, and a gate on a judgement
call is one people learn to route around. The number is the point — it moves, and someone
has to say why.

Statements inside `self_test` itself are excluded. Neutering a control's own assertion
weakens the oracle rather than the check, and would report itself as a survivor.

  python3 gates/control-audit.py              # audit every gate
  python3 gates/control-audit.py --only compose/check-domains.py
  python3 gates/control-audit.py --self-test  # prove the harness can tell the two apart
"""
import ast
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

REPO = pathlib.Path(__file__).resolve().parent.parent

# Gates that ship a --self-test AND emit failures from Python. check-package.sh and
# check-parity.sh are shell: their failure paths are `echo ... >&2` plus exit status, which
# this cannot neuter statement-wise. Named here rather than silently absent, because an
# audit that quietly covers two thirds of the gates reads like one that covers all of them.
SUBJECTS = [
    # Added once its --self-test stopped costing 134s. It was absent for exactly
    # that reason — 47 failure statements x a 134s self-test is 105 minutes, so
    # the audit was never run here, so an assertion that could not fire survived
    # into a merged branch. The self-test now runs one leg per mutation (~42s),
    # which is what made this line affordable rather than aspirational.
    "gates/check-endpoints.py",
    "gates/check-lexicon.py",
    "gates/check-model-currency.py",
    "gates/check-surfaces.py",
    "gates/check-receipt-chain.py",
    "gates/check-global-file.py",
    "compose/check-domains.py",
    "learn/check-learning.py",
    "ontology/check-ontology.py",
    "claude/hooks/tooling-gotchas-hook.py",
    # ~9s: 11 statements x a 0.80s self-test, ESTIMATED — an audit run is the measurement,
    # and this line is what a reader would otherwise mistake for one. Still the cheapest
    # subject here; its one floor-interpreter subprocess per file set is what keeps the
    # self-test off the 134s cliff that kept check-endpoints.py out for so long.
    "gates/check-python-floor.py",
    # every session-distill file offering --self-test has an umbrella leg; a planted-tree self-test, about a second
    "gates/check-self-test-legs.py",
    # Shipped beside wrappers/claude-run.sh: the hermetic profile's evidence renderer.
    "wrappers/claude_hermetic_evidence.py",
    # The session-distill driver. The audit's automatic inventory recognises only checker-named
    # files, so each module with a --self-test is registered by name or it is not graded.
    "session-distill/distill.py",
    "session-distill/runlib/declare.py",
    "session-distill/runlib/inventory.py",
    "session-distill/runlib/records.py",
    "session-distill/runlib/claims.py",
    "session-distill/runlib/validate.py",
    "session-distill/runlib/stagelock.py",
    "session-distill/runlib/sources.py",
    "session-distill/runlib/lineage.py",
    "session-distill/runlib/coverage.py",
    "session-distill/runlib/census.py",
    "session-distill/runlib/placement.py",
    "session-distill/runlib/destinations.py",
    "session-distill/runlib/drift.py",
    "session-distill/runlib/exposure.py",
    "session-distill/runlib/journal.py",
    "session-distill/runlib/sequencing.py",
    "session-distill/runlib/ranking.py",
    "session-distill/runlib/stage_propose.py",
    "session-distill/runlib/stage_review_proposals.py",
    "session-distill/runlib/ledger.py",
    "session-distill/runlib/ledger_compat.py",
    "session-distill/migrate-ledger.py",
    "session-distill/runlib/gate.py",
    "session-distill/runlib/receipts.py",
    "session-distill/runlib/packet.py",
    "session-distill/runlib/usage.py",
    "session-distill/runlib/dispatch.py",
    "session-distill/runlib/monitor.py",
    "session-distill/runlib/stop.py",
    "session-distill/runlib/breaker.py",
    # The Codex adapter's capture helper (shipped), registered by name for the same reason.
    "wrappers/codex_frame_filter.py",
    "session-distill/runlib/projection.py",
    "session-distill/runlib/search.py",
    "session-distill/runlib/views.py",
    "session-distill/runlib/evidence.py",
    "session-distill/runlib/derive.py",
    "session-distill/runlib/delivery_evidence.py",
    "session-distill/runlib/stage_retrieve.py",
    "session-distill/runlib/stage_delivery.py",
    "session-distill/runlib/controls.py",
    "session-distill/runlib/stage_judge.py",
    "session-distill/grammar/owner_lines.py",
    "session-distill/runlib/stage_render.py",
    "session-distill/runlib/stage_approvals.py",
    "session-distill/runlib/stage_review_korean.py",
    "session-distill/runlib/stage_adjudicate.py",
    "session-distill/runlib/stage_confirm.py",
]
# The not-audited disclosure is DERIVED, not typed. The first version typed two shell
# gates here while the tracked tree held five shell checkers — the audit tool carrying
# the exact enumeration-narrower-than-claim defect it exists to measure, found by review
# on the round that was meant to close the branch.
CHECKER_NAME = re.compile(r"(?:^|/)(?:check[-_.]|test-)[^/]*\.(?:py|sh)$")
# Whether a file DECLARES `--self-test`, which is not whether the three characters appear in
# it. `gates/check_parity.py` passes "--self-test" to other scripts and declares none of its
# own; a substring test calls that a self-test and the disclosure below then reports the
# opposite of the truth. Only the three shapes that make the flag reachable count: argparse
# registration, a membership test against argv (`in` or `not in`), and an exact-argv comparison.
SELF_TEST_DECL = re.compile(
    r"""add_argument\(\s*["']--self-test["']"""
    r"""|["']--self-test["']\s+(?:not\s+)?in\s+(?:sys\.)?argv"""
    r"""|(?:sys\.)?argv\[1:\]\s*==\s*\[\s*["']--self-test["']"""
)


def declares_self_test(rel, root=REPO):
    """True when `<rel> --self-test` is a route this file actually offers."""
    try:
        return bool(SELF_TEST_DECL.search((root / rel).read_text(encoding="utf-8")))
    except OSError:
        return False


def checker_inventory():
    """Every tracked checker-shaped file, unioned with the audited set (the hook is a
    subject but not checker-named)."""
    ls = subprocess.run(["git", "ls-files"], cwd=REPO, capture_output=True, text=True)
    if ls.returncode != 0:
        raise SystemExit("control-audit: git ls-files failed, so the not-audited "
                         "disclosure would be a guess: " + ls.stderr.strip()[:120])
    tracked = [f for f in ls.stdout.splitlines() if CHECKER_NAME.search(f)]
    return sorted(set(tracked) | set(SUBJECTS))

# Sink NAMES matter only for appends of plain string constants (the vacuity guards:
# `failures.append("DENY list is empty (vacuous gate)")`). An f-string append is a failure
# emission WHATEVER the list is called — keying that on the name is how 87 `fails.append`
# statements in the ontology gate were invisible and the coverage figure flattered itself.
# The reverse guard: a plain constant to a non-sink name is data, not a message —
# `cmd.append("--self-test")` builds an argv.
FAIL_SINKS = {"errors", "problems", "failures", "fails", "muts"}
# Lists that legitimately collect f-strings WITHOUT being failure sinks, each with the
# reason it is data. Counting every f-string append classified check-surfaces' deploy-path
# builder as an uncovered check; counting only listed names made 87 fails.append invisible.
# The escape from that fork: names are classified HERE, and an f-string append to a name in
# neither set is reported loudly per run — the next uncatalogued sink becomes a printed
# line instead of a silent hole in the denominator.
DATA_SINKS = {
    "gates/check-surfaces.py": {"out": "deploy-path builder; returned as data, never printed"},
    "gates/check-receipt-chain.py": {"planless": "disclosure list; reaches the summary, "
                                                 "not the failure report"},
    "gates/check-model-currency.py": {
        "lines": "the currency report; printed and exits 0, since a per-account catalogue "
                 "must never decide a build",
        "out": "the --resolve/--propose suggestion rows; printed for a human to paste",
    },
    "session-distill/runlib/inventory.py": {
        "lines": "the per-reference-point report; printed for a person, while a refusal is raised by name",
        "reached": "what a unit's text names, including `unknown:<what>` for a reference this "
                   "reference point could not resolve; it is the requirement set carried on every "
                   "unit record, and an unresolved entry is an answer rather than a failure",
        "missing": "what a frozen copy left out — an absent source, a symlink, an unreadable file; "
                   "it is reported as the run's input manifest, and the refusal for a state that "
                   "CHANGED while being read is raised by name instead",
        "unknown": "the per-session unknown list: each entry a named unknown — a session whose transcript "
                   "could not be read, or that records no injection — published whole as data in the "
                   "manifest's transcripts note; a named unknown is an answer, never a failure",
        "failed": "a layer row's per-carrier splitting failures (step 0 S-20): each becomes one of the "
                  "row's published reasons, an answer about that carrier, never a failure of the run",
    },
    "session-distill/runlib/monitor.py": {"uncertain": "requests whose sending no host record "
                                                       "establishes; disclosed beside the boundary "
                                                       "verdict, never a failure"},
    "session-distill/runlib/dispatch.py": {"deferred": "the items an opened breaker defers, written "
                                                       "to its state for resumption, never a failure"},
    "session-distill/runlib/projection.py": {"out": "the projected text being assembled; it is the "
                                                   "function's return value, not a report"},
}


def failure_statements(tree, data_names=frozenset()):
    """(statements, unclassified) — statements whose removal makes the gate stop reporting
    something, plus f-string appends to sinks classified neither FAIL nor DATA.

    Four shapes of saying no: appending to a failure sink, returning a list of messages,
    exiting non-zero, and raising SystemExit."""
    unclassified = []
    excluded = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == "self_test":
            excluded.update(range(node.lineno, (node.end_lineno or node.lineno) + 1))
        # The `if __name__ == "__main__": sys.exit(main())` dispatcher is an entry point, not
        # a check. Neutering it makes the process exit 0 whatever it found, so it would survive
        # in every gate and report a check that does not exist.
        if isinstance(node, ast.If) and isinstance(node.test, ast.Compare) \
                and isinstance(node.test.left, ast.Name) and node.test.left.id == "__name__":
            excluded.update(range(node.lineno, (node.end_lineno or node.lineno) + 1))

    out = []
    for node in ast.walk(tree):
        if not isinstance(node, (ast.Expr, ast.Raise, ast.Return)) or node.lineno in excluded:
            continue
        kind = None
        if isinstance(node, ast.Return):
            # A gate can emit by RETURNING its failures — self_consistency() and
            # findings_queue_open_only() do — and review caught that these were neither
            # mutated nor disclosed, so the totals overstated coverage. Only lists whose
            # elements are message strings count: a comprehension returning data (
            # instructions_bullets returns the monolith's lines) is plumbing, and mutating it
            # would inflate the denominator with non-checks. Neutering is `return []`,
            # not `pass` — a None return crashes the caller and scores a false KILLED.
            v = node.value

            def is_msg_list(x):
                el = (x.elts if isinstance(x, ast.List)
                      else [x.elt] if isinstance(x, ast.ListComp) else None)
                return bool(el) and all(
                    isinstance(e, ast.JoinedStr)
                    or (isinstance(e, ast.Constant) and isinstance(e.value, str))
                    for e in el)

            if is_msg_list(v):
                kind = "return [failures]"
            elif isinstance(v, ast.Tuple) and any(is_msg_list(e) for e in v.elts):
                # `return ["message"], {}` — the receipt-chain gate's vacuity guards wrap
                # the failure list in a result tuple, and the bare-list rule saw nothing.
                # The neuter must keep the tuple's arity: a plain `return []` would crash
                # every caller that unpacks two values and score a false KILLED.
                kind = "return [failures]"
                # A scalar f-string in a tuple stays data on purpose: `return False, f"..."`
                # is the (ok, reason) idiom, and its message is detail the CALLER appends —
                # the emission is the caller's, already counted where it appends.
        elif isinstance(node, ast.Raise):
            exc = node.exc
            name = getattr(exc, "func", exc)
            if isinstance(name, ast.Name):
                args = getattr(exc, "args", [])
                msg = bool(args) and (isinstance(args[0], ast.JoinedStr) or (
                    isinstance(args[0], ast.Constant) and isinstance(args[0].value, str)))
                # SystemExit is an emission whatever it carries — exit semantics. Any other
                # exception counts only with a message-string argument: the ontology gate's
                # vacuity check raises RuntimeError(f"..."), which the SystemExit-only rule
                # neither mutated nor disclosed. A raise carrying a variable stays out,
                # uniformly with appends and returns — a message assembled elsewhere is
                # counted where it was assembled.
                if name.id == "SystemExit" or msg:
                    kind = f"raise {name.id}"
        elif isinstance(node.value, ast.Call):
            fn = node.value.func
            if isinstance(fn, ast.Attribute) and fn.attr == "append" \
                    and isinstance(fn.value, ast.Name) and node.value.args:
                arg = node.value.args[0]

                def _is_msg(a):
                    # A message is an f-string, a string constant, or a concatenation
                    # whose leaves include one — check-surfaces builds one failure with
                    # `"..." + repr(...)`, and the two-shape rule neither counted nor
                    # disclosed it.
                    if isinstance(a, ast.JoinedStr):
                        return True
                    if isinstance(a, ast.Constant) and isinstance(a.value, str):
                        return True
                    if isinstance(a, ast.BinOp):
                        return _is_msg(a.left) or _is_msg(a.right)
                    return False

                if isinstance(arg, (ast.JoinedStr, ast.BinOp)) and _is_msg(arg):
                    if fn.value.id in FAIL_SINKS:
                        kind = f"{fn.value.id}.append"
                    elif fn.value.id not in data_names:
                        unclassified.append((node.lineno, fn.value.id))
                elif isinstance(arg, ast.Constant) and isinstance(arg.value, str) \
                        and fn.value.id in FAIL_SINKS:
                    kind = f"{fn.value.id}.append"
            elif isinstance(fn, ast.Attribute) and fn.attr == "exit":
                # Not every exit is a failure. `sys.exit(0)` is success, and
                # `sys.exit(self_test())` hands over someone else's verdict — both are
                # dispatch. Removing them changes the exit code without removing a check, so
                # they survive everywhere and inflate the uncovered count with plumbing.
                arg = node.value.args[0] if node.value.args else None
                zero = isinstance(arg, ast.Constant) and arg.value in (0, None)
                handover = isinstance(arg, ast.Call)
                kind = None if (arg is None or zero or handover) else "sys.exit"
        if kind:
            if kind == "return [failures]":
                v = node.value
                if isinstance(v, ast.Tuple):
                    kept = [ast.List(elts=[], ctx=ast.Load()) if is_msg_list(e) else e
                            for e in v.elts]
                    fix = "return " + ast.unparse(ast.Tuple(elts=kept, ctx=ast.Load()))
                else:
                    fix = "return []"
            else:
                fix = "pass"
            out.append((node.lineno, node.end_lineno or node.lineno, kind, fix))
    return out, unclassified


def neutered(source, start, end, repl="pass"):
    """The same file with one statement replaced, indentation preserved."""
    lines = source.splitlines(keepends=True)
    indent = len(lines[start - 1]) - len(lines[start - 1].lstrip())
    return "".join(lines[: start - 1] + [" " * indent + repl + "\n"] + lines[end:])


def audit(rel, work, report=print):
    src_path = work / rel
    source = src_path.read_text(encoding="utf-8")
    data_names = frozenset(DATA_SINKS.get(rel, {}))
    stmts, unclassified = failure_statements(ast.parse(source), data_names)
    for line, sink in unclassified:
        report(f"  {rel}:{line}: f-string append to UNCLASSIFIED sink {sink!r} — not in "
               f"FAIL_SINKS or DATA_SINKS, so it is in nobody's denominator; classify it")
    if not stmts:
        report(f"  {rel}: NO failure statements found — the audit judged nothing here")
        return None

    base = subprocess.run([sys.executable, str(src_path), "--self-test"],
                          cwd=work, capture_output=True, text=True)
    if base.returncode != 0:
        report(f"  {rel}: baseline --self-test already fails, so no verdict is attributable")
        return None

    survivors, invalid = [], []
    try:
        for start, end, kind, repl in stmts:
            mutant = neutered(source, start, end, repl)
            # A mutant that does not compile fails the self-test for the wrong reason and would
            # be scored as KILLED, inflating coverage. Checking a multi-line statement by hand
            # produced exactly that false KILLED, which is why this guard exists.
            try:
                ast.parse(mutant)
            except SyntaxError:
                invalid.append((start, kind))
                continue
            src_path.write_text(mutant, encoding="utf-8")
            r = subprocess.run([sys.executable, str(src_path), "--self-test"],
                               cwd=work, capture_output=True, text=True)
            if r.returncode == 0:
                survivors.append((start, kind))
    finally:
        src_path.write_text(source, encoding="utf-8")

    graded_n = len(stmts) - len(invalid)
    killed = graded_n - len(survivors)
    report(f"  {rel}: {killed}/{graded_n} checks have a control, {len(survivors)} survive")
    for line, kind in sorted(survivors):
        report(f"      line {line}: {kind} — no control notices its removal")
    for line, kind in sorted(invalid):
        report(f"      line {line}: {kind} — mutation did not compile, not scored")
    return killed, survivors


USAGE = ("usage: control-audit.py [--only <listed gate path>]\n"
         "       control-audit.py --self-test\n"
         "  (no arguments)  audit every gate in SUBJECTS — minutes, and it clones the repo\n"
         "  --only PATH     audit exactly one gate, named exactly as SUBJECTS spells it\n"
         "  --self-test     fixtures only; proves the harness tells a killed check from a "
         "survivor")


class Usage(Exception):
    """An argv this tool refuses, named, before it clones or mutates anything."""


def parse_argv(argv, subjects=None):
    """("audit", only_or_None) or ("self-test", None); raise Usage naming the refusal.

    Pure — no filesystem, no subprocess, no exit — so every refusal is testable without
    starting an audit, which is the whole point of having them.

    The permissive version accepted any argv CONTAINING `--only` and ignored every other
    word, so `--help` ran a full audit: minutes of mutation runs, a repo clone, and a
    91 MB scratch copy left behind when the operator killed it. That cost a real attempt
    here. A bare `--only` was worse than wrong, raising IndexError as a traceback rather
    than saying what was missing. An unknown word is now a refusal, because the only safe
    reading of a word this tool does not recognize is that the caller meant something it
    does not do — and the expensive default is the one that must never be reached by
    accident."""
    subjects = SUBJECTS if subjects is None else subjects
    if not argv:
        return "audit", None
    if argv == ["--self-test"]:
        return "self-test", None
    if argv[0] == "--only":
        if len(argv) == 1:
            raise Usage("--only needs the path of a listed gate after it; "
                        f"subjects are {subjects}")
        if len(argv) > 2:
            raise Usage(f"--only takes exactly one path, got {argv[1:]}")
        if argv[1] not in subjects:
            raise Usage(f"{argv[1]} is not an audited gate; subjects are {subjects}")
        return "audit", argv[1]
    raise Usage(f"unrecognized argument {argv[0]!r}")


def main(only=None):
    subjects = [only] if only else SUBJECTS

    with tempfile.TemporaryDirectory() as td:
        work = pathlib.Path(td) / "repo"
        # A real clone: several gates read `git ls-files`, and a copy without .git would make
        # them judge an empty subject set and pass over nothing.
        subprocess.run(["git", "clone", "--quiet", "--local", "--no-hardlinks",
                        str(REPO), str(work)], check=True, capture_output=True)
        # The WHOLE working snapshot, not only the subjects. Copying just the subject
        # over a HEAD clone audits a chimera: review reproduced a run where the new
        # check-domains.py landed on its parent while the simultaneously edited
        # domains.json stayed at HEAD, so the baseline self-test failed and the gate
        # got no verdict at all. Tracked modifications only — the gates read the
        # clone's index, which an untracked copy would never enter.
        st = subprocess.run(["git", "-C", str(REPO), "status", "--porcelain",
                             "--untracked-files=no"], capture_output=True, text=True)
        if st.returncode != 0:
            raise SystemExit("control-audit: git status failed, so the working snapshot "
                             "cannot be materialized: " + st.stderr.strip()[:120])
        overlaid = 0
        for line in st.stdout.splitlines():
            rel = line[3:]
            if " -> " in rel:
                # A rename's SOURCE must leave the clone too: HEAD still has the old path,
                # and keeping it while staging everything reproduces a two-file state that
                # exists nowhere — gates enumerating git ls-files audit a phantom subject.
                src_rel, rel = (x.strip().strip('"') for x in rel.split(" -> ", 1))
                ghost = work / src_rel
                if ghost.exists():
                    ghost.unlink()
                    overlaid += 1
            else:
                rel = rel.strip().strip('"')
            src, dst = REPO / rel, work / rel
            if src.is_file():
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
                overlaid += 1
            elif dst.exists():
                dst.unlink()
                overlaid += 1
        if overlaid:
            print(f"control-audit: overlaid {overlaid} working-tree change(s) onto the clone")
        for rel in subjects:
            shutil.copy2(REPO / rel, work / rel)
        # Bytes are not membership. The gates read the clone's INDEX (`git ls-files`), and a
        # staged addition copied onto the clone's disk is still invisible to them — reproduced:
        # a staged new file landed in the clone with ls-files empty for it. Stage everything,
        # so the clone's index IS the working snapshot the audit claims to judge.
        staged = subprocess.run(["git", "-C", str(work), "add", "--all"],
                                capture_output=True, text=True)
        if staged.returncode != 0:
            raise SystemExit("control-audit: could not stage the overlay in the clone, so "
                             "gates would audit HEAD's subject set: "
                             + staged.stderr.strip()[:120])

        print(f"control-audit: {len(subjects)} gate(s), removing one check at a time")
        results = [(rel, audit(rel, work)) for rel in subjects]

    ungraded = [rel for rel, r in results if not r]
    graded = [(rel, r) for rel, r in results if r]
    if not graded:
        print("control-audit: FAIL — no gate produced a verdict, so this audited nothing")
        return 1
    total_k = sum(k for _, (k, _) in graded)
    total_s = sum(len(s) for _, (_, s) in graded)
    print(f"\ncontrol-audit: {total_k} check(s) covered by a control, {total_s} uncovered "
          f"across {len(graded)} gate(s)")
    if ungraded:
        print(f"  no verdict: {', '.join(ungraded)}")
    inventory = checker_inventory()
    shell = [f for f in inventory if f.endswith(".sh")]
    unaudited_py = [f for f in inventory if f.endswith(".py") and f not in SUBJECTS]
    # Split, because the two halves mean opposite things and the single line used to claim
    # the wrong one of them for every file: this tool audits a gate BY running its own
    # --self-test, so a file that declares one is auditable and simply is not audited — a gap
    # someone can close by adding a SUBJECTS line — while a file that declares none cannot be
    # audited by this tool at all. check-hygiene.py and check-seam-coverage.py were being
    # printed as having no self-test while both have working ones.
    auditable = [f for f in unaudited_py if declares_self_test(f)]
    no_route = [f for f in unaudited_py if f not in auditable]
    print(f"  not audited (shell failure paths): {', '.join(shell)}")
    if auditable:
        print(f"  not audited (python that DOES declare --self-test — add to SUBJECTS to "
              f"audit): {', '.join(auditable)}")
    if no_route:
        print(f"  not audited (python with no --self-test to consult): "
              f"{', '.join(no_route)}")
    print("  Disclosure only — whether an uncovered check deserves a control is a judgement.")
    return 0


def self_test():
    """The harness must tell a controlled check from an uncontrolled one.

    Two gates built here: one whose self-test asserts the check fires, one whose self-test
    asserts nothing about it. Removing the check must be KILLED in the first and SURVIVED in
    the second. Without the second case, a harness that reported everything as covered would
    pass this."""
    CONTROLLED = '''
import sys
def run(x):
    errors = []
    if x:
        errors.append("bad")
    return errors
def self_test():
    return 0 if run(True) else 1
if __name__ == "__main__":
    sys.exit(self_test() if "--self-test" in sys.argv else 0)
'''
    UNCONTROLLED = CONTROLLED.replace("return 0 if run(True) else 1", "run(True); return 0")

    problems = []
    with tempfile.TemporaryDirectory() as td:
        work = pathlib.Path(td)
        RETURNING = CONTROLLED.replace(
            '''def run(x):
    errors = []
    if x:
        errors.append("bad")
    return errors''',
            '''def run(x):
    if x:
        return [f"bad {x}"]
    return []''')
        for name, src, want_survivors in (("controlled.py", CONTROLLED, 0),
                                          ("uncontrolled.py", UNCONTROLLED, 1),
                                          ("returning.py", RETURNING, 0)):
            (work / name).write_text(src, encoding="utf-8")
            got = audit(name, work, report=lambda _m: None)
            if got is None:
                problems.append(f"{name}: the audit returned no verdict at all")
                continue
            killed, survivors = got
            if len(survivors) != want_survivors:
                problems.append(
                    f"{name}: expected {want_survivors} survivor(s), got {len(survivors)} "
                    f"(killed {killed}) — the harness cannot tell a real control from none")

    # The inventory's name rule must admit both separators and both suffixes, and the
    # partition printed as "not audited" must be total: every inventory file is a subject,
    # a shell checker, or an unaudited python checker — nothing falls silently between.
    inv = checker_inventory()
    for name, want in (("gates/check_parity.py", True), ("gates/test-slide-writing.py", True),
                       ("claude/guides/checklist.md", False)):
        if bool(CHECKER_NAME.search(name)) is not want:
            problems.append(f"inventory name rule: {name} should{'' if want else ' not'} "
                            f"be a checker")
    # The self-test classifier, in both directions. Without the second row a plain substring
    # match passes this — and that is exactly the defect the split above repairs.
    with tempfile.TemporaryDirectory() as td:
        cls = pathlib.Path(td)
        (cls / "declares_argparse.py").write_text(
            'ap.add_argument("--self-test", action="store_true")\n', encoding="utf-8")
        (cls / "declares_argv.py").write_text(
            'sys.exit(self_test() if "--self-test" in sys.argv else 0)\n', encoding="utf-8")
        (cls / "declares_exact.py").write_text(
            'if sys.argv[1:] == ["--self-test"]:\n    pass\n', encoding="utf-8")
        (cls / "only_passes_it_on.py").write_text(
            'subprocess.run([sys.executable, str(script), "--self-test"])\n', encoding="utf-8")
        (cls / "mentions_in_prose.py").write_text(
            '# this gate ships no --self-test; see AGENTS.md\n', encoding="utf-8")
        for name, want in (("declares_argparse.py", True), ("declares_argv.py", True),
                           ("declares_exact.py", True), ("only_passes_it_on.py", False),
                           ("mentions_in_prose.py", False), ("absent.py", False)):
            if declares_self_test(name, root=cls) is not want:
                problems.append(
                    f"self-test classifier: {name} read as "
                    f"{'declaring' if not want else 'not declaring'} --self-test")

    leftover = [f for f in inv if f not in SUBJECTS and not f.endswith(".sh")
                and not f.endswith(".py")]
    if not inv:
        problems.append("checker inventory is empty — the disclosure would be vacuous")
    if leftover:
        problems.append(f"inventory files reported in no bucket: {leftover}")

    # The statement finder must see the shapes it claims to, or every gate reads as covered
    # because nothing was ever removed. The contrast rows matter as much: a data return —
    # a comprehension of NAMES — must not be counted, or plumbing inflates the denominator.
    probe = (
        "errors.append('empty subject (vacuous)')\n"      # constant message, sink name
        "fails.append(f'bad {tok}')\n"                    # f-string, name outside the list
        "errors.append('no deploy source: ' + repr(x))\n"  # concatenated message, sink name
        "cmd.append('--self-test')\n"                     # constant to a non-sink: argv, not a message
        "out.append(name)\n"                              # data append
        "zz.append(f'boom {x}')\n"                       # f-string to a name in NEITHER set
        "pl.append(f'left out {x}')\n"                    # f-string to a DATA-classified name
        "sys.exit(1)\nraise SystemExit('x')\nprint('not a failure')\n"
        "def f(tok):\n    return [f\"DENY token {tok!r} is undocumented\"]\n"
        "def g(text):\n    return [ln for ln in text.splitlines() if ln.startswith('- ')]\n"
        "def h(x):\n    return [f'no method in {x}'], {}\n"     # tuple-wrapped failure list
        "def k(ok):\n    return False, f'adapter exited {ok}'\n"  # (ok, reason) idiom: data
        "def m(doc):\n    raise RuntimeError(f'no edge kinds parsed from {doc}')\n"
        "def n(name):\n    raise KeyError(name)\n"                # data raise: no message literal
    )
    stmts_p, unclassified_p = failure_statements(ast.parse(probe), frozenset({"pl"}))
    found = {k for _s, _e, k, _r in stmts_p}
    want = {"errors.append", "fails.append", "sys.exit", "raise SystemExit",
            "raise RuntimeError", "return [failures]"}
    if found != want:
        problems.append(f"statement finder saw {sorted(found)}, expected {sorted(want)} — "
                        f"argv/data appends stay out, catalogued sinks enter")
    # The unclassified channel is the guard against the fails-class recurring silently:
    # an f-string append to a name in neither set must surface, and a DATA-classified one
    # must not.
    if [s for _l, s in unclassified_p] != ["zz"]:
        problems.append(f"unclassified-sink disclosure reported {unclassified_p!r}, "
                        f"expected exactly one hit for 'zz' and none for the DATA name")

    # Argument refusals. These are pure calls, so the cases cost nothing and -- more to the
    # point -- can be written at all: a case that had to RUN the tool to see `--help`
    # refused would start the very audit the refusal exists to prevent.
    fixture = ["gates/one.py", "gates/two.py"]
    accepted = [([], ("audit", None)),
                (["--self-test"], ("self-test", None)),
                (["--only", "gates/two.py"], ("audit", "gates/two.py"))]
    for argv, want in accepted:
        try:
            got = parse_argv(argv, fixture)
        except Usage as exc:
            problems.append(f"parse_argv({argv!r}) refused an accepted vector: {exc}")
            continue
        if got != want:
            problems.append(f"parse_argv({argv!r}) returned {got!r}, expected {want!r}")
    refusals = [(["--help"], "unrecognized argument '--help'"),
                (["-h"], "unrecognized argument '-h'"),
                (["--verbose"], "unrecognized argument '--verbose'"),
                (["--only"], "--only needs the path"),
                (["--only", "gates/two.py", "extra"], "exactly one path"),
                (["--only", "gates/absent.py"], "gates/absent.py is not an audited gate"),
                (["gates/two.py"], "unrecognized argument 'gates/two.py'")]
    for argv, expected in refusals:
        try:
            got = parse_argv(argv, fixture)
        except Usage as exc:
            if expected not in str(exc):
                problems.append(f"parse_argv({argv!r}) refused with {str(exc)!r}, "
                                f"expected a message naming {expected!r}")
            # Naming the gate is what makes the refusal actionable rather than a shrug.
            elif "subject" in expected or "not an audited gate" in expected:
                if not all(member in str(exc) for member in fixture):
                    problems.append(f"parse_argv({argv!r}) refused without listing the "
                                    f"subjects, so the caller cannot see the real names")
            continue
        problems.append(f"parse_argv({argv!r}) returned {got!r} instead of refusing — an "
                        f"unknown word reaching the default starts a full audit")

    for p in problems:
        print(f"control-audit --self-test [FAIL] {p}")
    if problems:
        return 1
    print("control-audit --self-test: OK (a controlled check is killed, an uncontrolled one "
          "survives, a return-emitting check is killable, all four failure shapes are "
          f"found with data returns excluded, and {len(refusals)} bad argvs are refused by "
          f"name while {len(accepted)} good ones are accepted)")
    return 0


if __name__ == "__main__":
    # One owner for the whole argv. The old dispatcher asked `"--self-test" in sys.argv`,
    # which both ignored trailing words and let every other flag fall through to the
    # expensive default.
    try:
        _mode, _only = parse_argv(sys.argv[1:])
    except Usage as _exc:
        print(f"control-audit: {_exc}", file=sys.stderr)
        print(USAGE, file=sys.stderr)
        sys.exit(2)
    sys.exit(self_test() if _mode == "self-test" else main(_only))
