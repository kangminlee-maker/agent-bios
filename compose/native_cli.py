"""Bash-free entrypoint for the installed Windows application and direct Python use."""
from __future__ import annotations
import json
import os
from pathlib import Path
import runpy
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'compose'))
sys.dont_write_bytecode = True


def update(args: list[str]) -> int:
    """`update` names the install command to run again, to an installation that command made;
    `update --check` records the version the installation page serves, where the launcher reads it,
    as install.sh does."""
    import install_page
    if not args:
        try:
            # windows_command.py sets this for what the install command deployed. The EXE installer's
            # copy and a checkout have another place, where that command would add a second copy.
            command = install_page.windows_command() if os.environ.get('AGENT_BIOS_WINDOWS_BINDING') else None
        except ValueError:
            command = None
        if command is None:
            print('Update this copy the way it was installed: with a newer setup program, or with git pull '
                  'in a checkout, and then run agent-bios install.')
            return 0
        print(f'Update by running the install command again in PowerShell:\n  {command}\n'
              'If you installed into another folder, set AGENT_BIOS_INSTALL_ROOT to it first.\n'
              'It keeps your saved selection and personal instructions.')
        return 0
    if args != ['--check']:
        print(f'agent-bios update: unknown arguments: {" ".join(args)}', file=sys.stderr)
        return 2
    if os.environ.get('AGENT_BIOS_UPDATE_CHECK') == '0':
        print('update check disabled (AGENT_BIOS_UPDATE_CHECK=0)')
        return 0
    installed = json.loads((ROOT / 'package.json').read_text(encoding='utf-8'))['version']
    latest = install_page.served_version()
    code = runpy.run_path(str(ROOT / 'compose/write-update-cache.py'))['main'](
        ['write-update-cache.py',
         os.environ.get('AGENT_BIOS_UPDATE_CHECK_STATE') or str(Path.home() / '.local/share/agent-bios/update-check.json'),
         str(int(time.time())), latest or '', installed])
    print(f'update check: latest {latest} (installed {installed})' if latest else
          'update check: could not reach the installation page; recorded the attempt')
    return code


def main(args=None):
    args = list(sys.argv[1:] if args is None else args)
    os.environ.setdefault('HOME', str(Path.home()))
    os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
    if args and args[0] in ('--version', '-V'):
        print(json.loads((ROOT / 'package.json').read_text(encoding='utf-8'))['version'])
        return 0
    command = args.pop(0) if args else ('instructions' if (Path(os.environ.get('AGENT_BIOS_STATE_DIR', str(Path.home()/'.local/share/agent-bios'))) / 'runtime/private-install.json').exists() else 'install')
    if command in ('help', '--help', '-h'):
        print('agent-bios: install | instructions | setup | app | import | learn | understand | launch | shell | verify | status | update | uninstall | reset')
        return 0
    modules = {'instructions':'instructions', 'corpus':'instructions', 'setup':'instructions_setup_cli',
               'app':'instructions_app', 'import':'instructions_import', 'understand':'instructions_understand'}
    if command in ('install', 'onboard', 'verify', 'status', 'uninstall', 'reset'):
        import instructions_install
        return instructions_install.main(['--repo', str(ROOT), command, *args])
    if command == 'update':
        return update(args)
    if command in modules:
        import importlib
        module = importlib.import_module(modules[command])
        if command in ('instructions', 'corpus'):
            return module.main(['--repo', str(ROOT), *args], bundled_ui=True)
        return module.main(['--repo', str(ROOT), *args])
    if command == 'launch':
        os.environ['AGENT_BIOS_PACKAGE_ROOT'] = str(ROOT)
        os.environ['AGENT_BIOS_PRIVATE_INSTRUCTIONS'] = '1'
        os.environ.pop('AGENT_BIOS_PRIVATE_CORPUS', None)
        sys.argv = [str(ROOT / 'launch/agent-launch.py'), *args]
        runpy.run_path(sys.argv[0], run_name='__main__')
        return 0
    if command == 'shell':
        sys.path.insert(0, str(ROOT / 'launch'))
        import shell_integration
        return shell_integration.main(args)
    if command == 'learn':
        sys.argv = [str(ROOT / 'learn/collect-learning.py'), *args]
        runpy.run_path(sys.argv[0], run_name='__main__')
        return 0
    print(f'Unknown or unsupported native command: {command}', file=sys.stderr)
    return 2


if __name__ == '__main__':
    raise SystemExit(main())
