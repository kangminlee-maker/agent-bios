#!/usr/bin/env python3
"""Run the macOS/Linux install command the way a user pastes it, and check what it installed.

The install-site workflow runs this twice: before deployment against the built site
served on 127.0.0.1, and after deployment against the public address. Either way the
package comes from a loopback registry stub that serves this checkout packed with
`npm pack`, so what is judged is the bootstrap plus the package it would install next.

Every case runs from a PATH that holds the system's own tools and no python, node or
npm, after showing that PATH really lacks them, because a case that passes with a
Python or npm in reach proves nothing about installing without them.

  python3 packages/posix/check-install-site.py --work DIR [--serve dist/install-site | --site URL] [--live]

--live adds one case against the real npm registry, which says whether the release
published as latest already installs without npm. The loopback cases cannot say that:
they install this checkout, not what the registry serves.

Needs a checkout, npm (to pack it) and network access for the pinned Python download.
"""
from __future__ import annotations

import argparse
import base64
import functools
import hashlib
import http.server
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import threading

ROOT = Path(__file__).resolve().parents[2]
WITHOUT = ("python", "pip", "pydoc", "idle", "2to3", "node", "npm", "npx", "corepack")


def published(platform: str) -> str:
    out = subprocess.run([sys.executable, str(ROOT / "packages/windows/publish-install-command.py"),
                          "--platform", platform], check=True, capture_output=True, text=True)
    return out.stdout.strip()


def check(condition: bool, message: str, output: str = "") -> None:
    if not condition:
        if output:
            print(output, file=sys.stderr)
        raise SystemExit("FAIL: " + message)


def bare_path(work: Path) -> str:
    """The system's tool directories as symlinks, minus every interpreter and npm."""
    bare = work / "bare-bin"
    bare.mkdir(exist_ok=True)
    for directory in ("/usr/bin", "/bin", "/usr/sbin", "/sbin"):
        if not Path(directory).is_dir():
            continue
        for tool in sorted(Path(directory).iterdir()):
            if tool.name.startswith(WITHOUT) or (bare / tool.name).exists() or not os.access(tool, os.X_OK):
                continue
            (bare / tool.name).symlink_to(tool)
    for name in ("python3", "node", "npm"):
        check(shutil.which(name, path=str(bare)) is None, f"the bare PATH still reaches {name}")
    for name in ("bash", "curl", "tar"):
        check(shutil.which(name, path=str(bare)) is not None, f"the bare PATH lacks {name}")
    return str(bare)


def pack(work: Path) -> Path:
    destination = work / "pack"
    destination.mkdir()
    env = {**os.environ, "AGENT_BIOS_PACK_DIRTY": "1"}
    out = subprocess.run(["npm", "pack", "--silent", "--pack-destination", str(destination)], cwd=ROOT,
                         env=env, check=True, capture_output=True, text=True)
    tarball = destination / out.stdout.strip().splitlines()[-1]
    check(tarball.is_file(), "npm pack produced no tarball", out.stdout + out.stderr)
    return tarball


def without_marker(tarball: Path) -> bytes:
    """The same package as a release from before this route: no agentBiosStandalone."""
    output = io.BytesIO()
    with tarfile.open(tarball, "r:gz") as source, tarfile.open(fileobj=output, mode="w:gz") as target:
        for member in source.getmembers():
            data = source.extractfile(member).read() if member.isfile() else None
            if member.name == "package/package.json":
                manifest = json.loads(data)
                manifest.pop("agentBiosStandalone", None)
                data = json.dumps(manifest, indent=2).encode()
                member.size = len(data)
            target.addfile(member, io.BytesIO(data) if data is not None else None)
    return output.getvalue()


def integrity(data: bytes) -> str:
    return "sha512-" + base64.b64encode(hashlib.sha512(data).digest()).decode()


class Registry:
    """/<scenario>/agent-bios/<latest|version> and the tarball each document names."""

    def __init__(self, version: str, good: bytes, legacy: bytes):
        self.version = version
        self.files = {"good": good, "legacy": legacy, "tampered": good[:-64] + bytes(64)}
        self.claims = {"good": integrity(good), "legacy": integrity(legacy), "tampered": integrity(good)}
        registry = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *_args):
                pass

            def do_GET(self):
                parts = self.path.strip("/").split("/")
                if len(parts) == 3 and parts[0] in registry.files and parts[1] == "agent-bios" \
                        and parts[2] in ("latest", registry.version):
                    host = f"http://127.0.0.1:{self.server.server_address[1]}"
                    body = json.dumps({"name": "agent-bios", "version": registry.version, "dist": {
                        "tarball": f"{host}/{parts[0]}/agent-bios/-/agent-bios-{registry.version}.tgz",
                        "integrity": registry.claims[parts[0]]}}).encode()
                elif len(parts) == 4 and parts[0] in registry.files and parts[2] == "-":
                    body = registry.files[parts[0]]
                else:
                    self.send_error(404)
                    return
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"


class QuietSite(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_args):
        pass


def serve_site(directory: Path) -> str:
    handler = functools.partial(QuietSite, directory=str(directory))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{server.server_address[1]}"


PATH_BEGIN = "# >>> agent-bios PATH >>>"


def path_blocks(file: Path) -> int:
    return file.read_text().splitlines().count(PATH_BEGIN) if file.is_file() else 0


class Case:
    def __init__(self, work: Path, name: str, path: str):
        self.home = work / name / "home"
        self.home.mkdir(parents=True)
        self.root = self.home / ".local/share/agent-bios-standalone"
        self.command = self.home / ".local/bin/agent-bios"
        # SHELL is set: bash fills an unset one from the account's login shell, which
        # would decide the startup file from the machine running this, not the case.
        self.env = {"HOME": str(self.home), "PATH": path, "TMPDIR": str(work / name), "SHELL": "/bin/sh",
                    "LANG": os.environ.get("LANG", "C.UTF-8"), "AGENT_BIOS_NO_LAUNCH": "1",
                    "AGENT_BIOS_UPDATE_CHECK": "0"}

    def run(self, argv, extra=None, timeout=900):
        result = subprocess.run(argv, env={**self.env, **(extra or {})}, stdin=subprocess.DEVNULL,
                                capture_output=True, text=True, timeout=timeout)
        return result.returncode, result.stdout + result.stderr

    def paste(self, line, registry, scenario="good", extra=None):
        return self.run(["/bin/bash", "-c", line],
                        {"AGENT_BIOS_REGISTRY": f"{registry.url}/{scenario}", **(extra or {})})

    def agent_bios(self, *args):
        return self.run([str(self.command), *args], timeout=300)


def installed(case: Case, version: str, output: str, python: str | None = None) -> str:
    check(case.command.is_file(), "no command was written", output)
    text = case.command.read_text()
    bound = next((line.split("=", 1)[1].strip("'") for line in text.splitlines()
                  if line.startswith("AGENT_BIOS_PYTHON=")), "")
    check(bound.startswith("/") and os.access(bound, os.X_OK), "the command binds no runnable Python", text)
    if python is not None:
        check(os.path.realpath(bound) == python, f"the command binds {bound}, not {python}", text)
    check(f"releases/{version}/install.sh" in text, "the command does not run the installed release", text)
    receipt = json.loads((case.root / "installation.json").read_text())
    check(receipt["version"] == version and receipt["python"]["path"] == bound, "the receipt disagrees", output)
    return bound


def deploy_and_verify(case: Case, bound: str, public_command: str) -> None:
    code, output = case.agent_bios("install", "--non-interactive")
    check(code == 0, "agent-bios install --non-interactive failed", output)
    code, output = case.agent_bios("verify")
    check(code == 0, "agent-bios verify failed", output)
    launcher = case.home / ".local/bin/agent-launch"
    check(launcher.is_file(), "no agent-launch launcher was deployed", output)
    check(f"AGENT_BIOS_PYTHON={bound}" in launcher.read_text() or f"AGENT_BIOS_PYTHON='{bound}'" in launcher.read_text(),
          "the agent-launch launcher is not bound to the installation's Python", launcher.read_text())
    code, output = case.run([str(launcher), "--help"], timeout=120)
    check(code == 0 and "PATH-PYTHON" not in output, "agent-launch --help failed from the bare PATH", output)
    code, output = case.agent_bios("update")
    check(code == 0 and public_command in output, "agent-bios update does not name the install command", output)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--work", type=Path, required=True)
    where = parser.add_mutually_exclusive_group()
    where.add_argument("--serve", type=Path, help="serve this built site locally and paste against it")
    where.add_argument("--site", help="paste against this site instead of the published address")
    parser.add_argument("--live", action="store_true",
                        help="also install the registry's real latest release and report whether it uses this route")
    args = parser.parse_args()
    work = args.work.resolve()
    check(not work.exists() or not any(work.iterdir()), f"{work} must be empty")
    work.mkdir(parents=True, exist_ok=True)

    site = published("site")
    public_command = published("posix")
    line = public_command
    if args.serve:
        line = public_command.replace(site, serve_site(args.serve.resolve()))
    elif args.site:
        line = public_command.replace(site, args.site.rstrip("/"))
    check(line.startswith("curl -fsSL ") and line.endswith("/install.sh | bash"), f"unexpected command: {line}")

    tarball = pack(work)
    version = json.loads((ROOT / "package.json").read_text())["version"]
    registry = Registry(version, tarball.read_bytes(), without_marker(tarball))
    bare = bare_path(work)
    host_python = Path(sys.executable).resolve()
    with_python = work / "python-bin"
    with_python.mkdir()
    (with_python / "python3").symlink_to(host_python)
    existing_path = str(with_python) + os.pathsep + bare

    print(f"== private Python: {line}  (PATH has no python3, node or npm)")
    case = Case(work, "private", bare)
    code, output = case.paste(line, registry)
    check(code == 0, "the install command failed", output)
    check("downloading the pinned CPython" in output, "no private Python was downloaded", output)
    bound = installed(case, version, output)
    check(bound.startswith(str(case.root / "python") + "/"), "the private Python is outside the program root", bound)
    profile = case.home / ".profile"  # SHELL=/bin/sh: the POSIX startup file
    check(path_blocks(profile) == 1, "the PATH block was not added to ~/.profile once", output)
    deploy_and_verify(case, bound, public_command)
    code, output = case.paste(line, registry)
    check(code == 0 and "already here" in output and "refreshing your work environment" in output
          and "downloading" not in output, "a same-version rerun did not reuse and refresh", output)
    check(path_blocks(profile) == 1, "a rerun added a second PATH block", profile.read_text())
    profile.write_text("# the user's own line\n" + profile.read_text() + "alias kept=yes\n")
    code, output = case.run(["/bin/sh", str(case.root / "uninstall.sh")], timeout=300)
    check(code == 0 and not case.root.exists() and not case.command.exists(), "uninstall.sh left the program", output)
    check(profile.read_text() == "# the user's own line\nalias kept=yes\n", "uninstall.sh did not remove exactly its PATH block",
          profile.read_text())
    print("private Python: installed, PATH added once, deployed, verified, rerun, removed with its PATH block")

    print("== existing Python 3.12+ on PATH is reused, not downloaded; a new bash terminal finds the command")
    case = Case(work, "existing", existing_path)
    case.env["SHELL"] = "/bin/bash"
    code, output = case.paste(line, registry)
    check(code == 0 and "downloading the pinned" not in output, "the existing Python was not reused", output)
    bound = installed(case, version, output, python=str(host_python))
    check(not (case.root / "python").exists(), "a private Python was installed beside a usable one", output)
    login = ["/bin/bash", "-l", "-c"] if sys.platform == "darwin" else ["/bin/bash", "-i", "-c"]
    code, found = case.run([*login, "command -v agent-bios"], timeout=60)
    check(str(case.command) in found, "a new bash terminal does not find agent-bios", found + output)
    deploy_and_verify(case, bound, public_command)
    print("existing Python: reused, found by a new terminal, deployed, verified")

    print("== AGENT_BIOS_NO_MODIFY_PATH=1 prints the PATH line and edits no startup file")
    case = Case(work, "no-path-edit", existing_path)
    code, output = case.paste(line, registry, extra={"AGENT_BIOS_NO_MODIFY_PATH": "1", "SHELL": "/bin/zsh"})
    check(code == 0 and "Add this line" in output, "the PATH line was not printed", output)
    check(not any((case.home / name).exists() for name in (".zshrc", ".profile", ".bashrc", ".bash_profile")),
          "a startup file was written despite AGENT_BIOS_NO_MODIFY_PATH=1", output)
    print("no PATH edit: line printed, no startup file written")

    print("== a tarball that does not match the registry's SHA-512 is refused")
    case = Case(work, "tampered", existing_path)
    code, output = case.paste(line, registry, "tampered")
    check(code != 0 and "does not match the registry's SHA-512" in output, "a tampered tarball was not refused", output)
    check(not case.command.exists() and not (case.root / "releases" / version).exists(), "a refused run installed files", output)
    print("tampered tarball: refused, nothing installed")

    print("== a release from before this route, with no npm here, stops and says what it needs")
    case = Case(work, "legacy", existing_path)
    code, output = case.paste(line, registry, "legacy")
    check(code != 0 and "predates installation without npm" in output and "npm" in output,
          "a release without the standalone marker was not routed to npm", output)
    check(not case.command.exists(), "a legacy release wrote the standalone command", output)
    print("legacy release: refused with the prerequisite named")

    print("== an agent-bios command this installer did not write is kept")
    case = Case(work, "foreign", existing_path)
    case.command.parent.mkdir(parents=True)
    case.command.write_text("#!/bin/sh\necho user-owned\n")
    code, output = case.paste(line, registry)
    check(code != 0 and "was not written by this installer" in output, "a foreign command was not refused", output)
    check(case.command.read_text() == "#!/bin/sh\necho user-owned\n", "the foreign command was changed", output)
    print("foreign command: refused and kept")

    print("Every macOS/Linux case installed or refused as published, from a PATH without python, node or npm.")
    if args.live:
        live(work, line, existing_path, public_command)


def live(work: Path, line: str, path: str, public_command: str) -> None:
    """The public registry's latest, through the same command: a disclosure of which route it takes."""
    import urllib.request
    with urllib.request.urlopen("https://registry.npmjs.org/agent-bios/latest", timeout=60) as response:
        latest = json.load(response)
    version = latest["version"]
    print(f"== live: the registry's latest agent-bios {version}, from a PATH with python3 and no npm")
    case = Case(work, "live", path)
    code, output = case.run(["/bin/bash", "-c", line])
    if "predates installation without npm" in output:
        check(code != 0 and not case.command.exists(), "a release without the marker was installed this way", output)
        print(f"LIVE: agent-bios {version} predates the npm-free route, so the public command still needs npm "
              "and python3 for it. Publishing a release that declares agentBiosStandalone: 1 turns the route on.")
        return
    check(code == 0, "the public command failed against the real registry", output)
    check(latest.get("agentBiosStandalone") in (1, None), "unexpected registry document", json.dumps(latest)[:400])
    bound = installed(case, version, output)
    deploy_and_verify(case, bound, public_command)
    print(f"LIVE: agent-bios {version} installs without npm from the public registry, deployed and verified.")


if __name__ == "__main__":
    main()
