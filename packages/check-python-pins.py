#!/usr/bin/env python3
"""Whether the private Pythons the install commands download are still current.

Two pins decide which CPython a machine without a usable one receives:
`packages/posix/python-runtime.json` (python-build-standalone, macOS and Linux) and
`packages/windows/python-runtime.json` (python.org's embeddable zip). Both are copied
onto users' machines and never update themselves, so a security release upstream
reaches nobody until a pin moves. This is the check that says when.

STRUCTURE is decidable from the repo alone and BLOCKS (default mode, run from the commit
hook): each pin parses, names an exact 3.x.y, carries the four POSIX triples or the
Windows zip of the same version, and both name the same series. The owner chose one
series for both platforms (2026-11-29); two series would be two upgrade clocks. The
Windows pin also names the publisher identities the bootstrap approves Python files by
(owner, 2026-12-01): a root thumbprint and a publisher's own identity-validation usage,
four numbers under 1.3.6.1.4.1.311.97, since the arc's shorter values are shared by every
customer of Microsoft's identity-verified signing service.

CURRENCY needs the network, so it runs only under `--online`, from the scheduled
`.github/workflows/python-pins.yml`, where a failure is a notification rather than a
blocked commit. It FAILS when upstream has a newer fix of a pinned series that the pin
could move to (python-build-standalone's latest release for POSIX; a published python.org
release with an embeddable zip for Windows) or when the series has reached end of life.
A series that is security-only, or a newer fix with no Windows binary, is DISCLOSED: both
mean "plan the move to the next series", which is a decision, not a version bump.

    python3 packages/check-python-pins.py               # structure, offline
    python3 packages/check-python-pins.py --online      # + currency against upstream
    python3 packages/check-python-pins.py --self-test   # offline controls
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
POSIX_PIN = ROOT / "packages/posix/python-runtime.json"
WINDOWS_PIN = ROOT / "packages/windows/python-runtime.json"
TRIPLES = ("aarch64-apple-darwin", "x86_64-apple-darwin",
           "x86_64-unknown-linux-gnu", "aarch64-unknown-linux-gnu")
RELEASE_CYCLE = "https://peps.python.org/api/release-cycle.json"
PBS_LATEST = "https://api.github.com/repos/astral-sh/python-build-standalone/releases/latest"
PYTHON_RELEASES = "https://www.python.org/api/v2/downloads/release/?is_published=true"
PYTHON_RELEASE_FILES = "https://www.python.org/api/v2/downloads/release_file/?release={id}"
VERSION = re.compile(r"3\.(\d+)\.(\d+)")


def version_of(text: str) -> tuple[int, int, int] | None:
    match = VERSION.fullmatch(str(text))
    return (3, int(match.group(1)), int(match.group(2))) if match else None


def series_text(version: tuple[int, int, int]) -> str:
    return f"{version[0]}.{version[1]}"


def structure_problems(posix: dict, windows: dict) -> list[str]:
    problems = []
    pv, wv = version_of(posix.get("version", "")), version_of(windows.get("version", ""))
    if pv is None:
        problems.append("the POSIX pin names no exact CPython 3.x.y version")
    if wv is None:
        problems.append("the Windows pin names no exact CPython 3.x.y version")
    if pv:
        build = str(posix.get("build", ""))
        assets = posix.get("assets") or {}
        if set(assets) != set(TRIPLES):
            problems.append("the POSIX pin must carry exactly " + ", ".join(TRIPLES))
        for triple in TRIPLES:
            asset = assets.get(triple) or {}
            name = f"cpython-{posix['version']}+{build}-{triple}-{posix.get('flavor', '')}.tar.gz"
            if asset.get("name") != name:
                problems.append(f"the POSIX {triple} asset is not {name}")
            if not re.fullmatch(r"[0-9a-f]{64}", str(asset.get("sha256", ""))) or not isinstance(asset.get("size"), int):
                problems.append(f"the POSIX {triple} asset lacks a size and SHA-256")
    if wv:
        url = f"https://www.python.org/ftp/python/{windows['version']}/python-{windows['version']}-embed-amd64.zip"
        if windows.get("url") != url:
            problems.append(f"the Windows pin's url is not the official {windows['version']} embeddable zip")
        if not re.fullmatch(r"[0-9a-f]{64}", str(windows.get("sha256", ""))) or not isinstance(windows.get("size"), int):
            problems.append("the Windows pin lacks a size and SHA-256")
        identities = windows.get("publisher_identities")
        if not isinstance(identities, list) or not identities:
            problems.append("the Windows pin names no publisher identity, so no installed CPython of the series "
                            "can be approved")
        for identity in identities if isinstance(identities, list) else []:
            name = str(identity.get("publisher", "")).strip() if isinstance(identity, dict) else ""
            if not name:
                problems.append("a Windows publisher identity names no publisher")
                continue
            if not re.fullmatch(r"[0-9A-F]{40}", str(identity.get("root", ""))):
                problems.append(f"the {name} identity's root is not an uppercase SHA-1 thumbprint")
            if not re.fullmatch(r"1\.3\.6\.1\.4\.1\.311\.97(?:\.\d+){4}", str(identity.get("eku", ""))):
                problems.append(f"the {name} identity's eku is not a publisher's own identity-validation usage "
                                "(four numbers under 1.3.6.1.4.1.311.97)")
    if pv and wv and pv[:2] != wv[:2]:
        problems.append(f"the POSIX pin is CPython {series_text(pv)} and the Windows pin {series_text(wv)}; "
                        "both platforms follow one series")
    return problems


def pbs_newest(assets: list[str], series: str, flavor: str) -> tuple[tuple[int, int, int], str] | None:
    """The newest `series` fix in one python-build-standalone release, read from its asset
    names for the first POSIX triple (every triple is built together)."""
    best = None
    pattern = re.compile(r"cpython-(3\.\d+\.\d+)\+(\d+)-" + re.escape(TRIPLES[0]) + "-" + re.escape(flavor) + r"\.tar\.gz")
    for name in assets:
        match = pattern.fullmatch(name)
        version = version_of(match.group(1)) if match else None
        if version and series_text(version) == series and (best is None or version > best[0]):
            best = (version, match.group(2))
    return best


def currency(posix: dict, windows: dict, cycle: dict, pbs: dict, python_releases: list[dict],
             has_embed) -> tuple[list[str], list[str]]:
    """(failures, disclosures) from upstream state already fetched; `has_embed(name)` says
    whether a python.org release carries an embeddable amd64 zip."""
    failures, notes = [], []
    pv, wv = version_of(posix["version"]), version_of(windows["version"])
    for label, version in (("POSIX", pv), ("Windows", wv)):
        status = (cycle.get(series_text(version)) or {}).get("status")
        if status == "end-of-life":
            failures.append(f"the {label} pin's CPython {series_text(version)} has reached end of life; move to a supported series")
        elif status == "security":
            notes.append(f"CPython {series_text(version)} takes security fixes only (end of life "
                         f"{cycle[series_text(version)].get('end_of_life')}); plan the move to the next series")
        elif status is None:
            notes.append(f"the release cycle does not list CPython {series_text(version)}")
    newest = pbs_newest([a.get("name", "") for a in pbs.get("assets", [])], series_text(pv), posix.get("flavor", ""))
    if newest is None:
        notes.append(f"python-build-standalone {pbs.get('tag_name')} carries no CPython {series_text(pv)}")
    elif newest[0] > pv:
        failures.append(f"python-build-standalone {newest[1]} has CPython {'.'.join(map(str, newest[0]))}; "
                        f"the POSIX pin is {posix['version']}+{posix.get('build')}")
    published = []
    for release in python_releases:
        version = version_of(str(release.get("name", "")).removeprefix("Python "))
        if version and version[:2] == wv[:2] and version > wv and not release.get("pre_release"):
            published.append((version, release))
    for version, release in sorted(published, key=lambda item: item[0], reverse=True):
        text = ".".join(map(str, version))
        if has_embed(release):
            failures.append(f"python.org has CPython {text} with an embeddable zip; the Windows pin is {windows['version']}")
            break
        notes.append(f"python.org has CPython {text} without a Windows embeddable zip; only a move to "
                     "the next series brings its fixes to Windows")
    return failures, notes


def _fetch(url: str):
    request = urllib.request.Request(url, headers={"User-Agent": "agent-bios-python-pins",
                                                   "Accept": "application/json"})
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)


def online(posix: dict, windows: dict) -> tuple[list[str], list[str]]:
    cycle = _fetch(RELEASE_CYCLE)
    pbs = _fetch(PBS_LATEST)
    releases = _fetch(PYTHON_RELEASES)

    def has_embed(release: dict) -> bool:
        identifier = str(release.get("resource_uri", "")).rstrip("/").rsplit("/", 1)[-1]
        if not identifier.isdigit():
            return False
        files = _fetch(PYTHON_RELEASE_FILES.format(id=identifier))
        return any(str(f.get("url", "")).endswith("-embed-amd64.zip") for f in files)

    failures, notes = currency(posix, windows, cycle, pbs, releases, has_embed)
    return failures, list(dict.fromkeys(notes))


def self_test() -> int:
    results = []

    def control(name, ok):
        results.append(ok)
        print(("  ok  " if ok else "  CONTROL FAILED: ") + name)

    sha = "a" * 64
    posix = {"version": "3.14.10", "build": "20261124", "flavor": "install_only_stripped",
             "assets": {t: {"name": f"cpython-3.14.10+20261124-{t}-install_only_stripped.tar.gz",
                            "size": 1, "sha256": sha} for t in TRIPLES}}
    psf = {"publisher": "Python Software Foundation", "root": "F" * 40,
           "eku": "1.3.6.1.4.1.311.97.608394634.79987812.305991749.578777327"}
    windows = {"version": "3.14.10", "size": 1, "sha256": sha, "publisher_identities": [psf],
               "url": "https://www.python.org/ftp/python/3.14.10/python-3.14.10-embed-amd64.zip"}
    control("a well-formed pair has no structure problem", structure_problems(posix, windows) == [])
    unnamed = {k: v for k, v in windows.items() if k != "publisher_identities"}
    control("a Windows pin without a publisher identity is refused",
            any("no publisher identity" in p for p in structure_problems(posix, unnamed)))
    shared = {**windows, "publisher_identities": [{**psf, "eku": "1.3.6.1.4.1.311.97.1.0"}]}
    control("the signing service's shared usage is refused as an identity",
            any("identity-validation usage" in p for p in structure_problems(posix, shared)))
    lower = {**windows, "publisher_identities": [{**psf, "root": "f" * 40}]}
    control("a root that is not an uppercase thumbprint is refused",
            any("root" in p for p in structure_problems(posix, lower)))
    other = {**windows, "version": "3.13.15", "url": windows["url"].replace("3.14.10", "3.13.15")}
    control("two series are refused", any("one series" in p for p in structure_problems(posix, other)))
    short = {**posix, "assets": {k: v for k, v in posix["assets"].items() if k != TRIPLES[-1]}}
    control("a missing POSIX triple is refused", any("exactly" in p for p in structure_problems(short, windows)))
    renamed = json.loads(json.dumps(posix))
    renamed["assets"][TRIPLES[0]]["name"] = "cpython-3.14.9+20261124-aarch64-apple-darwin-install_only_stripped.tar.gz"
    control("an asset name that disagrees with the version is refused",
            any(TRIPLES[0] in p for p in structure_problems(renamed, windows)))
    control("a Windows url for another version is refused",
            any("url" in p for p in structure_problems(posix, {**windows, "url": other["url"]})))
    control("a non-exact version is refused",
            any("exact" in p for p in structure_problems({**posix, "version": "3.14"}, windows)))

    cycle = {"3.14": {"status": "bugfix", "end_of_life": "2030-10"},
             "3.13": {"status": "security", "end_of_life": "2029-10"}}

    def pbs_with(*versions):
        return {"tag_name": "20270101", "assets": [
            {"name": f"cpython-{v}+20270101-{t}-install_only_stripped.tar.gz"} for v in versions for t in TRIPLES]}

    def py(*names, pre=()):
        return [{"name": "Python " + n, "resource_uri": f"/api/v2/downloads/release/{i}/",
                 "pre_release": n in pre} for i, n in enumerate(names)]

    fails, notes = currency(posix, windows, cycle, pbs_with("3.13.18", "3.14.10", "3.15.2"),
                            py("3.14.10", "3.15.2"), lambda r: True)
    control("current pins raise no failure", fails == [] and notes == [])
    fails, _ = currency(posix, windows, cycle, pbs_with("3.14.11"), py("3.14.10"), lambda r: True)
    control("a newer POSIX fix of the series fails, naming the build",
            any("3.14.11" in f and "20270101" in f for f in fails))
    fails, _ = currency(posix, windows, cycle, pbs_with("3.14.10"), py("3.14.11"), lambda r: True)
    control("a newer python.org fix with an embeddable zip fails the Windows pin", any("3.14.11" in f for f in fails))
    fails, notes = currency(posix, windows, cycle, pbs_with("3.14.10"), py("3.14.11"), lambda r: False)
    control("a newer fix without a Windows binary is disclosed, not failed",
            fails == [] and any("without a Windows embeddable zip" in n for n in notes))
    fails, _ = currency(posix, windows, cycle, pbs_with("3.14.10"), py("3.14.12", "3.14.11"),
                        lambda r: r["name"].endswith("3.14.11"))
    control("the newest fix that has a binary is the one named", any("3.14.11" in f for f in fails))
    fails, _ = currency(posix, windows, cycle, pbs_with("3.14.10"), py("3.14.11", pre=("3.14.11",)), lambda r: True)
    control("a pre-release is not a fix to move to", fails == [])
    old = {**posix, "version": "3.13.18"}
    old_w = {**windows, "version": "3.13.15"}
    _, notes = currency(old, old_w, cycle, pbs_with("3.13.18"), py("3.13.18"), lambda r: False)
    control("a security-only series is disclosed with its end of life", any("2029-10" in n for n in notes))
    fails, _ = currency(old, old_w, {"3.13": {"status": "end-of-life"}}, pbs_with("3.13.18"), [], lambda r: True)
    control("an end-of-life series fails", sum("end of life" in f for f in fails) == 2)
    _, notes = currency(posix, windows, cycle, pbs_with("3.15.2"), [], lambda r: True)
    control("a POSIX release without the series is disclosed rather than read as current",
            any("carries no CPython 3.14" in n for n in notes))
    print(f"python-pins self-test: {sum(results)}/{len(results)} controls passed")
    return 0 if all(results) else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--online", action="store_true", help="also compare the pins with upstream releases")
    parser.add_argument("--self-test", action="store_true", help="run the offline controls")
    args = parser.parse_args()
    if args.self_test:
        return self_test()
    posix = json.loads(POSIX_PIN.read_text(encoding="utf-8"))
    windows = json.loads(WINDOWS_PIN.read_text(encoding="utf-8"))
    problems = structure_problems(posix, windows)
    for problem in problems:
        print("PYTHON PINS: " + problem)
    if problems:
        return 1
    print(f"python-pins: POSIX {posix['version']}+{posix['build']}, Windows {windows['version']}")
    if not args.online:
        return 0
    failures, notes = online(posix, windows)
    for note in notes:
        print("  note: " + note)
    for failure in failures:
        print("PYTHON PINS BEHIND: " + failure)
    if failures:
        print("Move the pin (sizes and SHA-256 from two sources), let install-site.yml qualify it, and "
              "cut the next Windows script release; see packages/windows/INSTALL-SITE.md.")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
