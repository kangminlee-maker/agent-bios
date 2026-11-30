#!/usr/bin/env python3
"""Promote an already published, qualified bootstrap to a fixed Pages URL.

The fixed address serves a generated first stage that downloads that bootstrap
from its release and checks its pinned digest before invoking it. The site
contains distribution files only and never builds an application release.

Which release it serves comes from packages/windows/install-site.json:

  {"follow": "npm-latest"}   the newest Windows script release of the npm registry's
                             latest version whose release run succeeded, stable above
                             preview; until one exists, the newest older one. Its digest
                             is that release's checksums.json value, re-checked against
                             the downloaded asset.
  {"tag": ..., "bootstrap_sha256": ...}
                             a hold: exactly this release, whatever npm serves. Used to
                             roll back or to stop following.

GitHub's mutable latest-release selector is never consulted.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
from pathlib import Path
import re
import subprocess
import tempfile
import urllib.error
import urllib.request
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[2]
POSIX_BOOTSTRAP = ROOT / "packages/posix/install.sh"
POSIX_RUNTIME = ROOT / "packages/posix/python-runtime.json"


def release_identity(config: dict, repository: str) -> tuple[str, str, str]:
    repository = repository.removeprefix("git+").removesuffix(".git")
    if not re.fullmatch(r"https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository):
        raise ValueError("Expected a GitHub repository URL")
    tag = config.get("tag", "")
    if not re.fullmatch(r"windows-script-v\d+\.\d+\.\d+(?:-preview\.\d+)?", tag):
        raise ValueError("Expected an immutable Windows script release tag")
    if not re.fullmatch(r"[a-f0-9]{64}", config.get("bootstrap_sha256", "")):
        raise ValueError("Expected the published bootstrap SHA256")
    channel = "preview" if "-preview." in tag else "stable"
    return repository + "/releases/tag/" + tag, repository + "/releases/download/" + tag + "/install.ps1", channel


FOLLOW = {"follow": "npm-latest"}
RELEASE_TAG = re.compile(r"windows-script-v(\d+)\.(\d+)\.(\d+)(?:-preview\.(\d+))?")
RELEASE_ASSETS = frozenset({"install.ps1", "checksums.json", "release.json"})
NPM_LATEST = "https://registry.npmjs.org/agent-bios/latest"


def tag_version(tag: str) -> tuple[int, int, int] | None:
    match = RELEASE_TAG.fullmatch(tag)
    return tuple(int(part) for part in match.groups()[:3]) if match else None


def tag_rank(tag: str) -> tuple:
    """Order releases of one version: stable above every preview, later previews above earlier."""
    match = RELEASE_TAG.fullmatch(tag)
    return (tag_version(tag), 1 if match.group(4) is None else 0, int(match.group(4) or 0))


def choose_release(npm_version: str, releases: list[dict], qualified: set[str]) -> tuple[str, str]:
    """The release the fixed address should serve, and why.

    `releases` are GitHub release records (tag_name, draft, asset names); `qualified` is the
    set of tags whose Windows script release run succeeded, because a release page appears
    before the run's post-publication checks finish and can outlive their failure."""
    if not re.fullmatch(r"\d+\.\d+\.\d+", npm_version):
        raise ValueError(f"npm latest {npm_version!r} is not a release version")
    target = tuple(int(part) for part in npm_version.split("."))
    usable = [r["tag_name"] for r in releases
              if not r.get("draft") and tag_version(r.get("tag_name", "")) and r["tag_name"] in qualified
              and RELEASE_ASSETS <= set(r.get("assets", ()))]
    same = [tag for tag in usable if tag_version(tag) == target]
    if same:
        return max(same, key=tag_rank), f"the newest qualified Windows release of npm latest {npm_version}"
    older = [tag for tag in usable if tag_version(tag) < target]
    if older:
        tag = max(older, key=tag_rank)
        return tag, f"npm latest {npm_version} has no qualified Windows release yet, so the newest older one"
    raise ValueError(f"no qualified Windows script release at or below npm latest {npm_version}")


def _get(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "agent-bios-install-site"})
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read()


def _gh_lines(path: str, jq: str) -> list[str]:
    done = subprocess.run(["gh", "api", "--paginate", path, "--jq", jq],
                          check=True, capture_output=True, text=True)
    return [line for line in done.stdout.splitlines() if line.strip()]


def repository_slug(repository: str) -> str:
    return urlsplit(repository.removeprefix("git+")).path.strip("/").removesuffix(".git")


def qualified_tags(runs: list[dict], tag_commits: dict[str, str]) -> set[str]:
    """Tags a successful Windows script release run published.

    A run's ref name alone is not enough: a branch can carry a tag's name. The workflow
    starts on a push only for tags, and a manual run publishes the tag it is dispatched on
    (or creates the named tag at its own commit), so a run counts for a tag when its ref
    name is the tag, it was a push or a manual run, and it ran the commit the tag names now."""
    return {run["head_branch"] for run in runs
            if run.get("conclusion") == "success" and run.get("event") in ("push", "workflow_dispatch")
            and run.get("head_branch") in tag_commits and run.get("head_sha") == tag_commits[run["head_branch"]]}


def release_state(repository: str) -> tuple[list[dict], set[str]]:
    """(releases, qualified tags) read from GitHub through the gh CLI."""
    slug = repository_slug(repository)
    releases = [json.loads(line) for line in _gh_lines(
        f"repos/{slug}/releases?per_page=100",
        ".[] | {tag_name, draft, assets: [.assets[].name]}")]
    runs = [json.loads(line) for line in _gh_lines(
        f"repos/{slug}/actions/workflows/release-windows.yml/runs?status=success&per_page=100",
        ".workflow_runs[] | {head_branch, head_sha, event, conclusion}")]
    tag_commits = {}
    for line in _gh_lines(f"repos/{slug}/git/matching-refs/tags/windows-script-v",
                          '.[] | "\\(.ref) \\(.object.type) \\(.object.sha)"'):
        ref, kind, sha = line.split()
        if kind == "tag":  # an annotated tag names a tag object; the commit is behind it
            sha = _gh_lines(f"repos/{slug}/git/tags/{sha}", ".object.sha")[0]
        tag_commits[ref.removeprefix("refs/tags/")] = sha
    return releases, qualified_tags(runs, tag_commits)


def served_release(site_url: str, fetch=_get) -> str | None:
    """The tag the public site serves now; None only when the site has never been deployed."""
    try:
        return json.loads(fetch(site_url.rstrip("/") + "/bootstrap.json")).get("tag")
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return None
        raise


def refuse_moving_back(chosen: str, served: str | None) -> None:
    """Following never moves the site to an older release than it serves: npm's latest
    moving backwards, or a newer release losing its qualification, needs a person, who
    sets a hold to roll back deliberately."""
    if served and tag_version(served) and tag_rank(chosen) < tag_rank(served):
        raise ValueError(f"following would move the site back from {served} to {chosen}; "
                         "set a hold in install-site.json to roll back deliberately")


def npm_latest_version() -> str:
    return str(json.loads(_get(NPM_LATEST))["version"])


def validate_config(config: dict, repository: str) -> str:
    """'follow' or 'hold', offline; anything else is refused."""
    if config == FOLLOW:
        return "follow"
    if isinstance(config, dict) and set(config) == {"tag", "bootstrap_sha256"}:
        release_identity(config, repository)
        return "hold"
    raise ValueError('install-site.json is either {"follow": "npm-latest"} or exactly a tag and bootstrap_sha256 hold')


def resolve(config: dict, repository: str, state=None, npm_version=None, fetch=_get,
            served: str | None | bool = False) -> tuple[dict, dict]:
    """A hold config as given, or the follow config resolved to a pinned tag and digest.
    `served` is the tag the site serves now; False reads it from the site."""
    if validate_config(config, repository) == "hold":
        return dict(config), {"mode": "hold"}
    npm_version = npm_version or npm_latest_version()
    releases, qualified = state or release_state(repository)
    tag, reason = choose_release(npm_version, releases, qualified)
    if served is False:
        owner, name = repository_slug(repository).split("/")
        served = served_release(f"https://{owner.lower()}.github.io/{name}", fetch)
    refuse_moving_back(tag, served)
    base = repository.removeprefix("git+").removesuffix(".git") + "/releases/download/" + tag + "/"
    checksums = json.loads(fetch(base + "checksums.json"))
    manifest = json.loads(fetch(base + "release.json"))
    if ".".join(map(str, tag_version(tag))) != manifest.get("version"):
        raise ValueError(f"{tag}'s release.json names version {manifest.get('version')!r}")
    resolved = {"tag": tag, "bootstrap_sha256": str(checksums.get("install.ps1", ""))}
    release_identity(resolved, repository)
    return resolved, {"mode": "follow", "npm_latest": npm_version, "reason": reason}


def _windows_program(site_url: str) -> str:
    # Keep the URL safe inside a PowerShell literal and an HTML attribute.
    if not re.fullmatch(r"https://[A-Za-z0-9.-]+(?:/[A-Za-z0-9._/-]+)?", site_url):
        raise ValueError("Expected an HTTPS site URL without query, credentials or fragments")
    # Evaluated as text, so no execution policy applies to it and nothing is saved by
    # the caller. What it evaluates is first_stage(): that script saves the release
    # installer, checks it against its pinned digest, and invokes the checked file.
    return "irm " + site_url.rstrip("/") + "/install.ps1 | iex"


def install_command(site_url: str) -> str:
    """The command for an open PowerShell window, where the installed commands then work at once."""
    return _windows_program(site_url)


def cmd_install_command(site_url: str) -> str:
    """The same program started from the Command Prompt or the Run box."""
    program = _windows_program(site_url)
    # cmd.exe ends the quoted argument at an inner double quote, and a `$` would be a
    # variable to any PowerShell the line is pasted into instead.
    for forbidden in ('"', "$"):
        if forbidden in program:
            raise ValueError(f"The quoted PowerShell program cannot contain {forbidden!r}")
    return 'powershell -c "' + program + '"'


# `irm | iex` cannot pass arguments, so the first stage reads the installer's options
# from the environment, as other `irm | iex` installers do.
FIRST_STAGE_OPTIONS = (("AGENT_BIOS_INSTALL_ROOT", "InstallRoot", "install into this folder instead of the default"),
                       ("AGENT_BIOS_NO_LAUNCH", "NoLaunch", "set to any value to skip opening setup afterwards"))

FIRST_STAGE = r"""# agent-bios for Windows, first stage. Generated by packages/windows/build-install-site.py
# for release @TAG@.
#
#     irm @INSTALL_URL@ | iex
#
# It downloads that release's installer, refuses it unless its SHA-256 matches the
# value pinned below, and runs it in this PowerShell session, so the installed
# commands work here at once. Options are environment variables:
@OPTION_HELP@
& {
    $ErrorActionPreference = 'Stop'
    $ProgressPreference = 'SilentlyContinue'
    $release = '@TAG@'
    $source = '@ASSET_URL@'
    $expected = '@SHA256@'
    $preview = @PREVIEW@
    $arguments = @{}
    if ($preview) { $arguments['AcceptUnsignedPreview'] = $true }
@OPTION_CODE@
    $directory = Join-Path ([IO.Path]::GetTempPath()) ('agent-bios-' + [guid]::NewGuid().ToString('N'))
    $installer = Join-Path $directory 'install.ps1'
    New-Item -ItemType Directory -Path $directory | Out-Null
    try {
        Write-Host "Downloading the agent-bios installer for $release."
        Invoke-WebRequest -Uri $source -UseBasicParsing -OutFile $installer
        $actual = (Get-FileHash -LiteralPath $installer -Algorithm SHA256).Hash
        if ($actual -ine $expected) {
            throw "The downloaded installer does not match the SHA-256 pinned for $release; nothing was run."
        }
        if ($preview) {
            Write-Warning "$release is an unsigned preview. Use it only where your organization accepts unsigned scripts from this source."
        }
        # The default Restricted policy refuses script files. This relaxes it for this
        # PowerShell window only, which the installed commands then run under; the
        # machine's saved policy is not edited. A policy set by Group Policy overrides
        # it, and then the installer's own refusal names that policy.
        try { Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass -Force } catch { }
        & $installer @arguments
    } finally {
        Remove-Item -LiteralPath $directory -Recurse -Force -ErrorAction SilentlyContinue
    }
}
"""


def first_stage(config: dict, repository: str, site_url: str) -> bytes:
    """The script served at the fixed address: ASCII, no BOM, for `irm | iex`.

    The response carries no charset (Pages serves .ps1 as application/octet-stream),
    so anything outside ASCII would decode differently between PowerShell editions.
    Every substituted value is already constrained to a safe alphabet by
    release_identity() and _windows_program(), so none can close a quoted literal."""
    _, asset_url, channel = release_identity(config, repository)
    _windows_program(site_url)
    help_lines = "\n".join(f"#     {name:<24} {text}" for name, _, text in FIRST_STAGE_OPTIONS)
    code_lines = "\n".join(
        f"    if ($env:{name}) {{ $arguments['{parameter}'] = "
        + ("$env:" + name if parameter == "InstallRoot" else "$true") + " }"
        for name, parameter, _ in FIRST_STAGE_OPTIONS)
    text = (FIRST_STAGE.replace("@OPTION_HELP@", help_lines).replace("@OPTION_CODE@", code_lines)
            .replace("@TAG@", config["tag"]).replace("@ASSET_URL@", asset_url)
            .replace("@SHA256@", config["bootstrap_sha256"])
            .replace("@INSTALL_URL@", site_url.rstrip("/") + "/install.ps1")
            .replace("@PREVIEW@", "$true" if channel == "preview" else "$false"))
    if re.search(r"@[A-Z_]+@", text):
        raise ValueError("first stage template has an unfilled placeholder")
    return text.encode("ascii")


def posix_install_command(site_url: str) -> str:
    if not re.fullmatch(r"https://[A-Za-z0-9.-]+(?:/[A-Za-z0-9._/-]+)?", site_url):
        raise ValueError("Expected an HTTPS site URL without query, credentials or fragments")
    return "curl -fsSL " + site_url.rstrip("/") + "/install.sh | bash"


POSIX_TRIPLES = ("aarch64-apple-darwin", "x86_64-apple-darwin",
                 "aarch64-unknown-linux-gnu", "x86_64-unknown-linux-gnu")


def posix_runtime() -> dict:
    """The pinned private Python for the macOS and Linux bootstrap, checked for shape.

    One python-build-standalone build per supported machine, each named by the
    build's own file-naming rule, so a pin edited for one triple cannot silently
    point another triple at a different interpreter.
    """
    data = json.loads(POSIX_RUNTIME.read_text(encoding="utf-8"))
    version, build, flavor = data.get("version", ""), data.get("build", ""), data.get("flavor", "")
    if not re.fullmatch(r"3\.1[2-9]\.\d+", version) or not re.fullmatch(r"\d{8}", build) \
            or flavor not in ("install_only", "install_only_stripped"):
        raise ValueError("The POSIX Python pin needs a CPython 3.12+ version, a build date and a flavor")
    if data.get("base_url") != f"https://github.com/astral-sh/python-build-standalone/releases/download/{build}":
        raise ValueError("The POSIX Python pin must download from that build's python-build-standalone release")
    assets = data.get("assets")
    if not isinstance(assets, dict) or set(assets) != set(POSIX_TRIPLES):
        raise ValueError("The POSIX Python pin must cover exactly " + ", ".join(POSIX_TRIPLES))
    for triple, asset in assets.items():
        if asset.get("name") != f"cpython-{version}+{build}-{triple}-{flavor}.tar.gz" \
                or not isinstance(asset.get("size"), int) or asset["size"] <= 0 \
                or not re.fullmatch(r"[0-9a-f]{64}", str(asset.get("sha256", ""))):
            raise ValueError(f"The POSIX Python pin for {triple} is malformed")
    return data


def posix_bootstrap(site_url: str) -> bytes:
    """The macOS and Linux bootstrap with its public command and Python pin filled in.

    No agent-bios version is pinned: the script resolves the registry's latest at
    install time and checks the tarball against the registry's SHA-512, so this site
    has no per-release promotion to forget. What it pins is the private Python, by
    size and SHA-256, because nothing else vouches for that download. ASCII only, so
    no transfer or locale can change the bytes a shell parses.
    """
    runtime = posix_runtime()
    arms = "\n".join(
        f"    {triple}) asset_name='{asset['name']}' asset_size={asset['size']} asset_sha256='{asset['sha256']}' ;;"
        for triple, asset in sorted(runtime["assets"].items()))
    text = (POSIX_BOOTSTRAP.read_text(encoding="utf-8")
            .replace("@INSTALL_COMMAND@", posix_install_command(site_url))
            .replace("@PYTHON_VERSION@", runtime["version"])
            .replace("@PYTHON_BUILD@", runtime["build"])
            .replace("@PYTHON_BASE_URL@", runtime["base_url"])
            .replace("@PYTHON_ASSETS@", arms))
    if re.search(r"@[A-Z_]+@", text):
        raise ValueError("POSIX bootstrap template has an unfilled placeholder")
    return text.encode("ascii")


def build(config: dict, repository: str, site_url: str, bootstrap: bytes, output: Path,
          resolution: dict | None = None) -> dict:
    release_url, asset_url, channel = release_identity(config, repository)
    command = install_command(site_url)
    cmd_command = cmd_install_command(site_url)
    digest = hashlib.sha256(bootstrap).hexdigest()
    if digest != config["bootstrap_sha256"]:
        raise ValueError("Published bootstrap SHA256 mismatch; refusing to promote it")
    stage = first_stage(config, repository, site_url)
    posix = posix_bootstrap(site_url)
    posix_command = posix_install_command(site_url)
    runtime = posix_runtime()
    metadata = {**config, "channel": channel, "release_url": release_url,
                "asset_url": asset_url, "install_url": site_url.rstrip("/") + "/install.ps1",
                "first_stage_sha256": hashlib.sha256(stage).hexdigest(),
                "posix_install_url": site_url.rstrip("/") + "/install.sh",
                "posix_bootstrap_sha256": hashlib.sha256(posix).hexdigest(),
                "posix_private_python": {"version": runtime["version"], "build": runtime["build"],
                                         "assets": runtime["assets"]}}
    if resolution is not None:
        metadata["windows_resolution"] = resolution
    notice = ("This is an unsigned preview, and the script says so before it installs. "
              "Run it only where your organization permits unsigned scripts."
              if channel == "preview" else "This is the signed stable distribution.")
    page = f'''<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Install agent-bios</title>
<style>body{{font:17px/1.6 system-ui,sans-serif;max-width:850px;margin:4rem auto;padding:0 1.5rem;color:#182b2b}}pre{{padding:1rem;background:#eef3f2;white-space:pre-wrap;overflow-wrap:anywhere}}a{{color:#006b60}}h2{{margin-top:2.5rem}}</style>
<main><h1>Install agent-bios</h1>
<h2>Windows</h2>
<p>In PowerShell, run this one line. It needs no manual download, npm or preinstalled Python, and the installed commands work in that window at once.</p>
<pre><code>{html.escape(command)}</code></pre>
<p>From the Command Prompt or the Run box, run this instead; open a new window afterwards to use the commands.</p>
<pre><code>{html.escape(cmd_command)}</code></pre>
<p>{notice} It relaxes the execution policy for that PowerShell window only and leaves the machine's policy unchanged.</p>
<p>Current release: <a href="{html.escape(release_url)}">{html.escape(config['tag'])}</a>.</p>
<h2>macOS and Linux</h2>
<p>Run this one line in a terminal. It needs no npm, Node.js or preinstalled Python, and opens first-time setup when it finishes.</p>
<pre><code>{html.escape(posix_command)}</code></pre>
<p>It installs the latest published release after checking it against the npm registry's SHA-512. An existing Python 3.12 or newer is used; otherwise a pinned CPython {html.escape(runtime["version"])} is downloaded into agent-bios's own folder and checked by SHA-256 first. The command goes to <code>~/.local/bin</code>; when that folder is not on PATH, one marked block is added to the shell's startup file (<code>AGENT_BIOS_NO_MODIFY_PATH=1</code> prints the line instead). Releases from before this route still install with npm.</p>
<h2>What these commands trust</h2>
<p>Each convenience command trusts this HTTPS site for the initial script and does not pin or verify that script before execution. On Windows that script is a short first stage: it downloads the release installer and runs it only if its SHA-256 matches the value pinned inside, and the installer then verifies every dependent download the same way. On macOS and Linux the script checks the package against the npm registry's SHA-512, as npm does, and the private Python against the SHA-256 pinned inside. For a command that verifies the initial script too, use the version-specific release instructions.</p>
<p><a href="install.ps1">Windows script</a> · <a href="install.sh">macOS and Linux script</a> · <a href="bootstrap.json">Versions and SHA256</a></p>
</main></html>
'''
    # The release bootstrap itself is not served here: the first stage downloads it
    # from its immutable release asset, so its signed bytes are never re-hosted.
    output.mkdir(parents=True, exist_ok=True)
    (output / "install.ps1").write_bytes(stage)
    (output / "install.sh").write_bytes(posix)
    (output / "bootstrap.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    (output / "index.html").write_text(page, encoding="utf-8")
    (output / ".nojekyll").touch()
    return metadata


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=ROOT / "packages/windows/install-site.json")
    parser.add_argument("--bootstrap", type=Path, help="Use a local copy of the pinned published asset")
    parser.add_argument("--site-url", help="Override the repository's default GitHub Pages URL")
    parser.add_argument("--output", type=Path, default=ROOT / "dist/install-site")
    parser.add_argument("--write-config", type=Path,
                        help="Also write the resolved hold config, so later jobs serve and verify the same release")
    args = parser.parse_args()
    repository = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))["repository"]["url"]
    config, resolution = resolve(json.loads(args.config.read_text(encoding="utf-8")), repository)
    if args.write_config:
        args.write_config.parent.mkdir(parents=True, exist_ok=True)
        args.write_config.write_text(json.dumps(config, separators=(",", ":")) + "\n", encoding="utf-8")
    _, asset_url, _ = release_identity(config, repository)
    owner, name = urlsplit(repository.removeprefix("git+")).path.strip("/").removesuffix(".git").split("/")
    site_url = args.site_url or f"https://{owner.lower()}.github.io/{name}"
    with tempfile.TemporaryDirectory(prefix="agent-bios-install-site-") as directory:
        bootstrap = args.bootstrap or Path(directory) / "install.ps1"
        if args.bootstrap is None:
            subprocess.run(["curl", "--fail", "--silent", "--show-error", "--location",
                            "--proto", "=https", "--proto-redir", "=https", "--retry", "3",
                            "--connect-timeout", "20", "--max-time", "120",
                            "--output", str(bootstrap), asset_url], check=True)
        metadata = build(config, repository, site_url, bootstrap.read_bytes(), args.output, resolution)
    print(json.dumps(metadata, indent=2))


if __name__ == "__main__":
    main()
