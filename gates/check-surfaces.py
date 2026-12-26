#!/usr/bin/env python3
"""Gate: SURFACES.md must still describe the delivery surfaces that exist.

SURFACES.md routes every promoted learning and every new tool. A catalog that has
drifted from the code routes them wrongly while reading as current — the exact decay
this repo already refuses in dated records, committed by the routing reference against
itself.

One direction is decidable: a surface that declares an authority path matching no file
describes a mechanism that is gone, and a surface that declares none is anchored to nothing.
What the private installer delivers is copied from the package's own file list rather than
named at a call site, so a surface the catalog does not know about is not something this
gate can see.

Everything else about this file — whether an admitted item met its surface's bar,
whether a router line is findable — is judgment and is deliberately NOT gated. Gate a
judgment call and people learn to route around the gate.

  --self-test   plant each failure kind and prove it fires, and prove a clean tree
                stays silent; exits 0 only if all hold.
"""
import pathlib
import re
import sys

REPO = pathlib.Path(__file__).resolve().parent.parent
CATALOG = REPO / "SURFACES.md"

# The per-surface blocks live under this heading; the catalog's other sections name
# paths too (the checked/unchecked list, the tools axis) and those are prose about
# gates rather than surface declarations.
SECTION = "## What each surface admits"
SURFACE_HEADING = re.compile(r"^### (.+)$")
AUTHORITY = re.compile(r"^- \*\*Authority\*\* — (.*)$")
# Continuation lines of a wrapped Authority bullet: indented, not a new bullet.
CONTINUATION = re.compile(r"^  \S")
BACKTICKED = re.compile(r"`([^`]+)`")
# A backticked span is a path claim only if it looks like one. The Authority prose names
# functions, constants and config keys in the same backticks (`verify_review_receipts`,
# `RECEIPT_KEYS`, `mcp_servers.*`), and reading those as paths failed every surface for a
# reason that was not drift. A path either carries a separator or ends in a known
# extension; an identifier does neither.
PATH_CHARS = re.compile(r"^[A-Za-z0-9_.\-*/]+$")
PATH_SUFFIXES = (".md", ".py", ".sh", ".json", ".toml", ".html", ".zsh")


def _is_path(span: str) -> bool:
    return bool(PATH_CHARS.match(span)) and (
        "/" in span or span.endswith(PATH_SUFFIXES)
    )


def _authority_blocks(text: str):
    """(surface name, raw authority prose) for each declared surface."""
    if SECTION not in text:
        return []
    body = text.split(SECTION, 1)[1]
    out, surface, collecting, buffer = [], None, False, []

    def flush():
        if surface and buffer:
            out.append((surface, " ".join(buffer)))

    for line in body.splitlines():
        heading = SURFACE_HEADING.match(line)
        if heading:
            flush()
            surface, collecting, buffer = heading.group(1).strip(), False, []
            continue
        if line.startswith("## "):  # the section ended
            break
        found = AUTHORITY.match(line)
        if found:
            collecting, buffer = True, [found.group(1)]
            continue
        if collecting and CONTINUATION.match(line):
            buffer.append(line.strip())
            continue
        collecting = False
    flush()
    return out


def declared_paths(text: str):
    """{surface: [path claim, ...]} — only the spans that look like paths."""
    claims = {}
    for surface, prose in _authority_blocks(text):
        paths = [span for span in BACKTICKED.findall(prose) if _is_path(span)]
        claims[surface] = paths
    return claims


def _resolves(claim: str) -> bool:
    if "*" in claim:
        parent = pathlib.Path(claim).parent
        return any((REPO / parent).glob(pathlib.Path(claim).name)) if (REPO / parent).is_dir() else False
    return (REPO / claim).exists()


def check(catalog_text=None):
    failures = []
    text = CATALOG.read_text(encoding="utf-8") if catalog_text is None else catalog_text

    claims = declared_paths(text)
    if not claims:
        return ["SURFACES.md declares no surface — the check ran over an empty subject"]

    without_paths = sorted(name for name, paths in claims.items() if not paths)
    if without_paths:
        failures.append(
            "surface(s) naming no authority path, so nothing anchors them to code: "
            + ", ".join(without_paths)
        )

    for surface, paths in sorted(claims.items()):
        for claim in paths:
            if not _resolves(claim):
                failures.append(
                    f"{surface!r} names authority {claim!r}, which matches no file — "
                    f"a stale declaration describes a mechanism that is gone"
                )

    return failures


def self_test():
    failures = []
    clean = CATALOG.read_text(encoding="utf-8")

    if check(clean):
        failures.append("the live tree does not pass, so no negative control means anything")

    # Planted in memory, never on disk: a control that edits a tracked file leaves the
    # plant behind if the process dies between the write and the restore.
    stale = clean.replace(
        "- **Authority** — `gates/`, umbrella at `gates/check-parity.sh`.",
        "- **Authority** — `gates/no-such-file-here.py`.", 1)
    if stale == clean:
        failures.append("could not plant a stale authority — the fixture anchor moved")
    elif not any("matches no file" in f for f in check(stale)):
        failures.append("a stale authority path did NOT fail")

    if not check("# nothing here"):
        failures.append("an empty catalog did NOT fail")

    hollow = clean.replace("- **Authority** — `gates/`, umbrella at `gates/check-parity.sh`.",
                           "- **Authority** — the gates, described in prose only.", 1)
    if not any("naming no authority path" in f for f in check(hollow)):
        failures.append("a surface with no path claim did NOT fail")

    if failures:
        print("check-surfaces --self-test: FAIL")
        for item in failures:
            print(f"  - {item}")
        return 1
    print("check-surfaces --self-test: OK (stale authority, empty catalog "
          "and path-less surface all caught; clean tree silent)")
    return 0


def main():
    if sys.argv[1:] == ["--self-test"]:
        return self_test()
    if sys.argv[1:]:
        print(f"check-surfaces: unknown argument: {' '.join(sys.argv[1:])}", file=sys.stderr)
        return 2
    failures = check()
    if failures:
        print("check-surfaces: FAILED")
        for item in failures:
            print(f"  - {item}")
        return 1
    claims = declared_paths(CATALOG.read_text(encoding="utf-8"))
    print(f"check-surfaces: OK ({len(claims)} surfaces declared, "
          f"{sum(len(p) for p in claims.values())} authority paths live)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
