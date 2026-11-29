#!/usr/bin/env python3
"""Print the installation page's command for one platform, exactly as published.

The page, the README and this script all take the command from the same builder,
so a caller that runs what this prints is running what a user would paste.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def commands(config_path: Path | None = None) -> dict[str, str]:
    spec = importlib.util.spec_from_file_location(
        "agent_bios_install_site_command", ROOT / "packages/windows/build-install-site.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    raw = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))["repository"]["url"]
    repository = raw.removeprefix("git+").removesuffix(".git")
    owner, name = repository.split("/")[-2:]
    site = f"https://{owner.lower()}.github.io/{name}"
    # A follow config names no release; the deployment's build job resolves it once and hands
    # the resolved hold to the jobs that serve and verify, so they all judge the same bytes.
    config, _ = module.resolve(json.loads((config_path or ROOT / "packages/windows/install-site.json")
                                          .read_text(encoding="utf-8")), repository)
    return {"windows": module.install_command(site),
            "windows-cmd": module.cmd_install_command(site),
            "posix": module.posix_install_command(site),
            # Not commands: what a check needs to run them somewhere else and to know
            # which bytes the fixed address must serve.
            "site": site,
            "first-stage-sha256": hashlib.sha256(module.first_stage(config, repository, site)).hexdigest(),
            "posix-bootstrap-sha256": hashlib.sha256(module.posix_bootstrap(site)).hexdigest()}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--platform", choices=("windows", "windows-cmd", "posix", "site", "first-stage-sha256",
                                                  "posix-bootstrap-sha256"),
                        default="windows")
    parser.add_argument("--config", type=Path, help="a resolved install-site config (default: the checked-in one)")
    args = parser.parse_args()
    print(commands(args.config)[args.platform])


if __name__ == "__main__":
    main()
