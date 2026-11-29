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


def value(platform: str, config_path: Path | None = None) -> str:
    spec = importlib.util.spec_from_file_location(
        "agent_bios_install_site_command", ROOT / "packages/windows/build-install-site.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    raw = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))["repository"]["url"]
    repository = raw.removeprefix("git+").removesuffix(".git")
    owner, name = repository.split("/")[-2:]
    site = f"https://{owner.lower()}.github.io/{name}"
    config = json.loads((config_path or ROOT / "packages/windows/install-site.json").read_text(encoding="utf-8"))
    if platform == "first-stage-sha256":
        # The only value that depends on which Windows release is served. A follow config
        # names none, so this one resolves it (GitHub and the npm registry); the deployment's
        # build job resolves once and passes the result here as --config instead.
        config, _ = module.resolve(config, repository)
        return hashlib.sha256(module.first_stage(config, repository, site)).hexdigest()
    module.validate_config(config, repository)
    return {"windows": lambda: module.install_command(site),
            "windows-cmd": lambda: module.cmd_install_command(site),
            "posix": lambda: module.posix_install_command(site),
            # Not commands: what a check needs to run them somewhere else and to know
            # which bytes the fixed address must serve.
            "site": lambda: site,
            "posix-bootstrap-sha256": lambda: hashlib.sha256(module.posix_bootstrap(site)).hexdigest()}[platform]()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--platform", choices=("windows", "windows-cmd", "posix", "site", "first-stage-sha256",
                                                  "posix-bootstrap-sha256"),
                        default="windows")
    parser.add_argument("--config", type=Path, help="a resolved install-site config (default: the checked-in one)")
    args = parser.parse_args()
    print(value(args.platform, args.config))


if __name__ == "__main__":
    main()
