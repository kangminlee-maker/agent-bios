#!/usr/bin/env python3
"""The project's installation page: its address, the command that installs from it on Windows, and
the version it installs there now.

The page names a release once its Windows build has passed its checks, so its version can be
installed on every system, and reading it needs no npm. The address is the GitHub Pages site of the
GitHub repository package.json names, so a fork there asks its own page and a fork elsewhere none.

Run as a script it prints the version, or nothing with status 1 when the page gave none.
"""
from __future__ import annotations

import http.client
import json
from pathlib import Path
import re
import ssl
import sys
import urllib.request
from urllib.parse import urlsplit

PACKAGE = Path(__file__).resolve().parents[1] / "package.json"
TIMEOUT_S = 10
ANSWER_LIMIT = 64 * 1024
# macOS and Alpine; Fedora and RHEL; Debian and Arch.
SYSTEM_BUNDLES = (Path("/etc/ssl/cert.pem"), Path("/etc/pki/tls/certs/ca-bundle.crt"),
                  Path("/etc/ssl/certs/ca-certificates.crt"))
# The tag of a Windows script release, as packages/windows/build-install-site.py serves it.
SERVED_TAG = re.compile(r"windows-script-v([0-9]+\.[0-9]+\.[0-9]+)(?:-preview\.[0-9]+)?")


def address() -> str:
    repository = urlsplit(json.loads(PACKAGE.read_text(encoding="utf-8"))["repository"]["url"].removeprefix("git+"))
    if repository.hostname != "github.com":
        raise ValueError("the repository is not on GitHub, so it has no installation page there")
    owner, name = repository.path.strip("/").removesuffix(".git").split("/")
    return f"https://{owner.lower()}.github.io/{name}"


def windows_command() -> str:
    return f"irm {address()}/install.ps1 | iex"


def trust() -> ssl.SSLContext:
    """Python's own certificates, or the system's where it holds none: python.org's Python on a Mac
    comes without any until its "Install Certificates" command has been run, and a Python built
    elsewhere can look for them where this system does not keep them."""
    context = ssl.create_default_context()
    bundle = next((path for path in SYSTEM_BUNDLES if path.is_file()), None)
    if bundle and not context.cert_store_stats()["x509_ca"]:
        context.load_verify_locations(str(bundle))
    return context


def served_version() -> str | None:
    """The version the page installs on Windows, or None when it gave no answer that names one."""
    try:
        request = urllib.request.Request(address() + "/bootstrap.json", headers={"User-Agent": "agent-bios"})
        with urllib.request.urlopen(request, timeout=TIMEOUT_S, context=trust()) as response:
            answer = response.read(ANSWER_LIMIT + 1)
        if len(answer) > ANSWER_LIMIT:
            return None
        served = SERVED_TAG.fullmatch(json.loads(answer)["tag"])
    except (OSError, http.client.HTTPException, ValueError, KeyError, TypeError):
        return None
    return served[1] if served else None


if __name__ == "__main__":
    version = served_version()
    if version is None:
        sys.exit(1)
    print(version)
