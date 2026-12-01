"""The installed `agent-bios` and `agent-launch` commands on Windows.

bin/agent-bios.cmd and bin/agent-launch.cmd run the bound Python on this file through
runtime_entry.py, which has already put the release's dependencies on sys.path:

    windows_command.py --root <deployment root> agent-bios|agent-launch [arguments...]

Before anything runs it checks, with windows_deploy's own validators, that the root is an
owned deployment, that its binding still names this release and this interpreter, and
that every saved private root is present and agrees with the caller's environment. It
then selects those roots for this process and runs the command. No PowerShell script runs
here, so no execution policy applies (2026-12-01).

These checks run inside the bound Python after the cmd file has started it, so they keep
the binding true; they are not a filter before execution, which installation is. When an
external Python's file changed in place, as an IT update does, windows_deploy re-checks
it by installation's rules, reading its signature with windows_signer in this process,
and re-links it (D-20261201-edd752).
"""
from __future__ import annotations

import os
from pathlib import Path
import platform
import struct
import sys

try:
    from . import windows_deploy
except ImportError:
    import windows_deploy

USAGE = ("agent-bios: this command file is not one the installer writes; "
         "run the approved installer to repair it.")


def interpreter() -> dict[str, object]:
    """What the running Python is, in the terms the bootstrap's probe uses."""
    return {"version": list(sys.version_info[:3]), "bits": struct.calcsize("P") * 8,
            "machine": platform.machine(), "implementation": sys.implementation.name}


def prepare(root: Path, *, environ: dict[str, str] | None = None, executable: str | None = None,
            here: Path | None = None, running: dict[str, object] | None = None,
            check_publisher=None, probe=None) -> dict[str, str]:
    """The environment the command runs with, after every check, or DeploymentError."""
    environ = dict(os.environ if environ is None else environ)
    # Reading the deployment touches no PATH, shortcut or private installer state.
    deployment = windows_deploy.Deployment(root, environ=environ, integration=object(),
                                           installer_factory=lambda package, env: None, probe=probe)
    deployment._owned()
    binding = deployment._binding()
    here = (here or Path(__file__)).resolve()
    if not windows_deploy._within(here, Path(binding["application_root"])):
        raise windows_deploy.DeploymentError(
            "this command belongs to a release the deployment no longer binds; run the approved installer to repair it")
    python = Path(binding["python"]["path"])
    executable = executable or sys.executable
    if not windows_deploy._same_path(executable, str(python)) or not python.is_file():
        raise windows_deploy.DeploymentError(
            "the bound Python is missing or changed; run the approved installer to repair the binding")
    if windows_deploy._hash(python) != binding["python"]["sha256"]:
        running = running or interpreter()
        binding = deployment.reapprove_python(running, check_publisher=check_publisher)
        print(f"agent-bios: {python} changed since installation; it is still approved CPython "
              f"{binding['python']['approval']['series']} x64 ({'.'.join(map(str, running['version']))}), "
              "so this installation now uses it.", file=sys.stderr)
    saved = binding.get("private_environment")
    if not isinstance(saved, dict) or set(saved) != set(windows_deploy.PRIVATE_ENVIRONMENT):
        raise windows_deploy.DeploymentError("the saved private environment binding is incomplete")
    # Deployment() has refused any of these the caller set to another root.
    environ.update({name: saved[name] for name in windows_deploy.PRIVATE_ENVIRONMENT})
    environ["AGENT_BIOS_WINDOWS_BINDING"] = str(deployment.binding_path)
    return environ


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) < 3 or args[0] != "--root" or args[2] not in ("agent-bios", "agent-launch"):
        print(USAGE, file=sys.stderr)
        return 2
    root, command, rest = Path(args[1]), args[2], args[3:]
    try:
        environ = prepare(root)
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"{command}: {exc}", file=sys.stderr)
        return 1
    os.environ.update(environ)
    if command == "agent-bios" and rest[:1] == ["uninstall"]:
        return windows_deploy.main(["uninstall", "--root", str(root), *rest[1:]])
    try:
        from . import native_cli
    except ImportError:
        import native_cli
    return native_cli.main(["launch", *rest] if command == "agent-launch" else rest)


if __name__ == "__main__":
    raise SystemExit(main())
