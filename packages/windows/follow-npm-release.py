#!/usr/bin/env python3
"""Keep the fixed Windows install address on the npm registry's latest release.

An npm publication makes no Windows release: that is a `windows-script-v<version>-preview.<n>`
tag, a Windows script release run, and a redeployment of the install site. This does those
steps, from `.github/workflows/windows-follow.yml` on a schedule:

  current    the site already serves the release `build-install-site.py` would choose
  serve      a qualified release of npm latest exists but the site serves another: redeploy
  wait       a release run for npm latest is still running
  release    npm latest has no Windows tag yet: tag the commit the npm package names in its
             provenance.json, run the release workflow on that tag, then redeploy
  attention  npm latest has a Windows tag but no successful run and none running (nothing is
             retried: a deterministic build failure would otherwise mint a tag per tick), or
             serving it would move the site back to an older release than it serves
  held       install-site.json holds one release, so nothing is followed

Only the first tag of a version is minted here. A later preview (a Python pin move, a builder
fix) is pushed by a person, and the next tick serves it once its run succeeds.

    python3 packages/windows/follow-npm-release.py            # decide and act (needs GH_TOKEN)
    python3 packages/windows/follow-npm-release.py --dry-run  # decide and print only
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("agent_bios_install_site", ROOT / "packages/windows/build-install-site.py")
site = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(site)


def decide(npm_version: str, releases: list[dict], qualified: set[str], version_tags: list[str],
           running: set[str], served: str | None) -> tuple[str, str]:
    """(action, subject) from state already read; no network, so the controls can drive it."""
    try:
        desired, _ = site.choose_release(npm_version, releases, qualified)
    except ValueError:
        desired = None
    if desired and site.tag_version(desired) == tuple(map(int, npm_version.split("."))):
        if served == desired:
            return "current", desired
        try:
            site.refuse_moving_back(desired, served)
        except ValueError as refusal:
            return "attention", str(refusal)
        return "serve", desired
    in_flight = sorted(tag for tag in version_tags if tag in running)
    if in_flight:
        return "wait", in_flight[-1]
    if version_tags:
        return "attention", (f"{', '.join(sorted(version_tags))} exist for npm {npm_version} without a "
                             "successful Windows script release run; fix the cause and push the next preview")
    return "release", f"windows-script-v{npm_version}-preview.1"


def provenance_commit(document: dict, fetch) -> str:
    """The commit the published tarball says it was packed from, after npm's own check."""
    data = fetch(document["dist"]["tarball"])
    algorithm, _, expected = document["dist"]["integrity"].partition("-")
    if algorithm != "sha512" or base64.b64encode(hashlib.sha512(data).digest()).decode() != expected:
        raise ValueError("the npm tarball does not match the registry's SHA-512")
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
        package = json.load(archive.extractfile("package/package.json"))
        provenance = json.load(archive.extractfile("package/provenance.json"))
    if package.get("version") != document["version"]:
        raise ValueError("the tarball's package.json names another version")
    if provenance.get("dirty") is not False or not isinstance(provenance.get("commit"), str):
        raise ValueError("the tarball was not packed from a clean commit")
    return provenance["commit"]


def _gh(*args: str, capture: bool = True) -> str:
    done = subprocess.run(["gh", *args], check=True, capture_output=capture, text=True)
    return done.stdout if capture else ""


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dry-run", action="store_true", help="print the decision without acting")
    args = parser.parse_args()
    repository = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))["repository"]["url"]
    slug = site.repository_slug(repository)
    owner, name = slug.split("/")
    site_url = f"https://{owner.lower()}.github.io/{name}"
    config = json.loads((ROOT / "packages/windows/install-site.json").read_text(encoding="utf-8"))
    if site.validate_config(config, repository) == "hold":
        print(f"install-site.json holds {config['tag']}; following is off until it is {site.FOLLOW}")
        return 0
    document = json.loads(site._get(site.NPM_LATEST))
    version = str(document["version"])

    def read_state():
        releases, qualified = site.release_state(repository)
        tags = [line.removeprefix("refs/tags/") for line in site._gh_lines(
            f"repos/{slug}/git/matching-refs/tags/windows-script-v{version}", ".[].ref")]
        tags = [tag for tag in tags if site.tag_version(tag) == tuple(map(int, version.split(".")))]
        running = set(site._gh_lines(
            f"repos/{slug}/actions/workflows/release-windows.yml/runs?per_page=50",
            '.workflow_runs[] | select(.status != "completed") | .head_branch'))
        return releases, qualified, tags, running

    releases, qualified, tags, running = read_state()
    served = site.served_release(site_url)
    action, subject = decide(version, releases, qualified, tags, running, served)
    print(f"npm latest {version}; the site serves {served}; decision: {action} {subject}")
    if args.dry_run or action in ("current", "wait"):
        return 0
    if action == "attention":
        print("ATTENTION: " + subject)
        return 1
    if action == "release":
        commit = provenance_commit(document, site._get)
        status = json.loads(_gh("api", f"repos/{slug}/compare/{commit}...main", "--jq", "{status}"))["status"]
        if status not in ("ahead", "identical"):
            print(f"ATTENTION: npm {version} was packed from {commit}, which main does not contain ({status})")
            return 1
        _gh("api", "-X", "POST", f"repos/{slug}/git/refs", "-f", f"ref=refs/tags/{subject}", "-f", f"sha={commit}")
        # A tag created with the workflow token starts no push run, so the release runs by dispatch,
        # on the tag itself, which release-windows.yml accepts as a tag that already exists.
        _gh("workflow", "run", "release-windows.yml", "--repo", slug, "--ref", subject,
            "-f", f"tag={subject}", "-f", "channel=preview", capture=False)
        print(f"tagged {commit} as {subject} and started its release run")
        started, seen = time.monotonic(), False
        while time.monotonic() - started < 75 * 60:
            time.sleep(60)
            releases, qualified, tags, running = read_state()
            if subject in qualified:
                break
            if subject in running:
                seen = True
            elif seen or time.monotonic() - started > 10 * 60:
                break  # finished without success, or never started
        action, subject = decide(version, releases, qualified, tags, running, served)
        print(f"after the release run: {action} {subject}")
        if action == "attention":
            print("ATTENTION: " + subject)
            return 1
        if action != "serve":
            return 0
    _gh("workflow", "run", "install-site.yml", "--repo", slug, "--ref", "main", capture=False)
    print(f"started the install-site deployment for {subject}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
