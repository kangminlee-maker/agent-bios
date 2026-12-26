#!/usr/bin/env python3
"""Which umbrella legs a commit needs, given the paths it changes.

The commit hook hands gates/check-parity.sh the paths a commit changes, and gates/run-legs.py asks
`selected` here about each recorded leg. Without that list, which is how gates/full-run.sh and a person
run the umbrella, every leg runs.

Three defaults keep a gap in these tables from skipping a leg silently:
  - a leg no row of AREAS names runs for every commit, so a leg added later runs until someone places it;
  - a changed path that no trigger and no QUIET prefix names runs every leg;
  - every leg left out is counted by its area on the runner's LEGS line, and gates/full-run.sh runs
    them all before a merge to main and before a publish.

A gate's own negative controls are triggered by that gate's source, not by what the gate judges: the
gate itself still judges every commit. A mutation such a control plants can go stale when its target
moves, and the full run is where that shows.

  python3 gates/leg_areas.py --self-test
"""
import sys

# Changing one of these changes how legs run at all, so every leg runs.
EVERYTHING = (".githooks/", "gates/check-parity.sh", "gates/run-legs.py", "gates/leg_areas.py",
              "gates/fixture_support.py")

# (area, the legs it holds, the paths that bring them in). A leg is named by the script it runs, with
# its first argument when only that form belongs here; a name ending in "/" holds every script under it.
# A leg two rows name runs when either row's paths change.
AREAS = (
    ("session-distill", ("session-distill/",),
     ("session-distill/", "learn/", "wrappers/", "benchmarks/", "launch/agent-launch.toml")),
    # The destination manifest is held against the source of every writer it names.
    ("session-distill writers", ("session-distill/runlib/destinations.py",),
     ("compose/", "launch/", "install.sh")),
    ("compose", ("gates/compose-tests.py", "gates/test-assemble.sh", "gates/test-slide-writing.py",
                 "compose/check-domains.py --self-test", "compose/instructions-state.py"),
     ("compose/", "launch/", "learn/", "wrappers/", "packages/", "install.sh", "package.json",
      "claude/CLAUDE.md", "claude/skills/", "claude/hooks/", "claude/guides/slide-writing/",
      "gates/compose-tests.py", "gates/test-assemble.sh", "gates/test-slide-writing.py")),
    ("launcher", ("gates/check_parity.py", "gates/capture-review-goldens.py"),
     ("launch/", "wrappers/", "compose/", "learn/", "install.sh", "package.json", "claude/agents/",
      "codex/agents/", "README.md", "CONTRIBUTING.md", "docs/advanced-launch.md", "ko/README.md",
      "ko/CONTRIBUTING.md", "ko/docs/advanced-launch.md", "gates/check_parity.py",
      "gates/capture-review-goldens.py", "gates/goldens/", "gates/fixtures/")),
    ("install scenarios", ("gates/test-install-guides.sh",),
     ("install.sh", "compose/", "gates/test-install-guides.sh")),
    ("package gate controls", ("gates/check-package.sh --self-test",), ("gates/check-package.sh",)),
    ("publish gate controls", ("gates/check-publish.sh --self-test",), ("gates/check-publish.sh",)),
    ("endpoint gate controls", ("gates/check-endpoints.py --self-test", "gates/check-seam-coverage.py --self-test"),
     ("gates/check-endpoints.py", "gates/check-seam-coverage.py", "learn/collect-learning.py")),
    ("hygiene gate controls", ("gates/check-hygiene.py --self-test",), ("gates/check-hygiene.py",)),
    ("global-file gate controls", ("gates/check-global-file.py --self-test",), ("gates/check-global-file.py",)),
)

# Paths known to bring in no area by themselves: the legs that run for every commit judge them.
QUIET = (".github/", ".gitignore", ".npmignore", "AGENTS.md", "CLAUDE.md", "DEPENDENCIES.md", "ENDPOINTS.md",
         "FINDINGS.md", "IMPLEMENTATION_MAP.html", "INSTALL.md", "LEXICON.md", "LICENSE", "SURFACES.md",
         "claude/", "codex/", "decisions/", "design/", "docs/", "gates/", "ko/", "ontology/", "research/",
         "session-cost.py")


def names(prefix, path):
    return path.startswith(prefix) if prefix.endswith("/") else path == prefix


def script_of(argv):
    """`(script, first argument)`: what a leg runs, past an interpreter and `env NAME=VALUE`."""
    at = next((n for n, word in enumerate(argv) if word.endswith((".py", ".sh"))), None)
    if at is None:
        return "", ""
    return argv[at].removeprefix("./"), argv[at + 1] if at + 1 < len(argv) else ""


def holds(leg, argv):
    script, first = script_of(argv)
    want, _, argument = leg.partition(" ")
    return bool(script) and names(want, script) and (not argument or argument == first)


def left_out(argv, changed, areas=AREAS):
    """The area that leaves this leg out of a commit changing `changed`, or None when the leg runs."""
    rows = [(area, triggers) for area, legs, triggers in areas if any(holds(leg, argv) for leg in legs)]
    if not rows or any(names(p, path) for _, triggers in rows for p in triggers for path in changed):
        return None
    return rows[0][0]


def unplaced(changed, areas=AREAS, quiet=QUIET):
    """The changed paths that make every leg run: a runner file, or one no table names."""
    known = quiet + tuple(p for _, _, triggers in areas for p in triggers)
    return [path for path in changed
            if any(names(p, path) for p in EVERYTHING) or not any(names(p, path) for p in known)]


def read_changed(data):
    """The paths `git diff --name-only -z` wrote. None at all is an error: a commit changes something."""
    if not data.endswith(b"\0"):
        raise ValueError("the changed-path list is empty or was cut short")
    return [part.decode("utf-8", "surrogateescape") for part in data.split(b"\0")[:-1]]


def self_test():
    import pathlib
    import subprocess
    failures, ran = [], []

    def control(name, got, want):
        ran.append(name)
        if got != want:
            failures.append(f"{name}: got {got!r}, want {want!r}")

    py = lambda *words: ["python3", *words]
    distill = py("session-distill/runlib/views.py", "--self-test")
    destinations = py("session-distill/runlib/destinations.py", "--self-test")
    compose = ["env", "AGENT_LAUNCH_VENV=/v", "/v/bin/python", "gates/compose-tests.py", "rest"]
    package = ["./gates/check-package.sh", "--self-test"]
    control("a-document-leaves-the-long-legs-out",
            [left_out(leg, ["design/x.md"]) for leg in (distill, compose, package)],
            ["session-distill", "compose", "package gate controls"])
    control("an-area-change-brings-its-legs-in", left_out(distill, ["design/x.md", "session-distill/distill.py"]), None)
    control("one-area-does-not-bring-in-another", left_out(package, ["session-distill/distill.py"]),
            "package gate controls")
    control("either-row-brings-a-leg-in", [left_out(leg, ["compose/x.py"]) for leg in (destinations, distill)],
            [None, "session-distill"])
    control("a-leg-no-row-names-always-runs", left_out(py("gates/check-new.py", "--self-test"), ["design/x.md"]), None)
    control("only-the-named-form-is-held", left_out(py("compose/check-domains.py"), ["design/x.md"]), None)
    control("a-leg-without-a-script-always-runs", left_out(["/bin/sh", "-c", "true"], ["design/x.md"]), None)
    control("a-file-trigger-is-exact", left_out(package, ["gates/check-package.sh.orig"]), "package gate controls")
    control("an-unknown-path-runs-everything", unplaced(["design/x.md", "brand-new/file"]), ["brand-new/file"])
    control("a-runner-file-runs-everything", unplaced(["gates/run-legs.py", "gates/check-lexicon.py"]),
            ["gates/run-legs.py"])
    for name, data in (("an-empty-list-is-refused", b""), ("a-cut-list-is-refused", b"a\0b")):
        try:
            control(name, read_changed(data), "refused")
        except ValueError:
            control(name, "refused", "refused")
    control("paths-are-read-whole", read_changed("a b\0ko/한.md\0".encode()), ["a b", "ko/한.md"])

    # The tables against the tree: a prefix naming nothing has gone stale, and would leave out a leg, or
    # stop bringing one in, without anybody noticing.
    root = pathlib.Path(__file__).resolve().parent.parent
    listed = subprocess.run(["git", "ls-files", "-z"], cwd=root, capture_output=True)
    tracked = listed.stdout.decode("utf-8", "surrogateescape").split("\0")[:-1]
    control("the-tree-has-files", listed.returncode == 0 and len(tracked) > 100, True)
    prefixes = EVERYTHING + QUIET + tuple(
        p for _, legs, triggers in AREAS for p in (*triggers, *(leg.partition(" ")[0] for leg in legs)))
    control("every-prefix-names-a-tracked-file",
            sorted({p for p in prefixes if not any(names(p, path) for path in tracked)}), [])
    control("every-tracked-path-is-placed",
            [p for p in unplaced(tracked) if not any(names(e, p) for e in EVERYTHING)][:5], [])
    for failure in failures:
        print(f"leg_areas --self-test [FAIL] {failure}")
    if not failures:
        print(f"leg_areas --self-test: OK ({len(ran)} controls)")
    return 1 if failures else 0


if __name__ == "__main__":
    if sys.argv[1:] != ["--self-test"]:
        sys.exit("usage: leg_areas.py --self-test")
    sys.exit(self_test())
