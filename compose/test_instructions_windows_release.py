"""Public-command construction contracts; Windows CI exercises actual PowerShell rejection."""
from __future__ import annotations

import hashlib
import importlib.util
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest


BUILDER_PATH = Path(__file__).resolve().parents[1] / "packages/windows/build-script-bundle.py"
SPEC = importlib.util.spec_from_file_location("windows_script_release_builder", BUILDER_PATH)
builder = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(builder)

SITE_SPEC = importlib.util.spec_from_file_location(
    "windows_install_site", BUILDER_PATH.with_name("build-install-site.py"))
site = importlib.util.module_from_spec(SITE_SPEC)
SITE_SPEC.loader.exec_module(site)


class WindowsReleaseCommandTests(unittest.TestCase):
    base = "https://releases.example.invalid/windows-script-v1.2.3"
    bootstrap = b"# approved bootstrap fixture\r\nWrite-Output 'approved'\r\n"
    digest = hashlib.sha256(bootstrap).hexdigest()
    signer = "A1" * 20

    def command(self, *, unsigned=True, digest=None, signers=None):
        return builder.one_line_command(
            self.base, unsigned, bootstrap_sha256=self.digest if digest is None else digest,
            signer_thumbprints=(() if unsigned else (self.signer,)) if signers is None else signers,
        )

    def test_preview_rejects_transfer_or_hash_failure_before_invocation(self):
        command = self.command()
        steps = ("curl.exe ", "if ($LASTEXITCODE -ne 0)", "Get-FileHash -LiteralPath",
                 "throw 'bootstrap SHA256 mismatch'", '& "$d\\install.ps1" -AcceptUnsignedPreview')
        positions = [command.index(step) for step in steps]
        self.assertEqual(positions, sorted(positions))
        self.assertIn("-Algorithm SHA256 -ErrorAction Stop", command)
        self.assertIn("-ine '" + self.digest + "'", command)
        self.assertNotIn("Get-AuthenticodeSignature", command)
        self.assertNotIn("Invoke-Expression", command)
        self.assertEqual(len(command.splitlines()), 1)

    def test_signed_command_requires_hash_and_approved_signature_before_invocation(self):
        command = self.command(unsigned=False)
        steps = ("Get-FileHash -LiteralPath", "Get-AuthenticodeSignature -LiteralPath",
                 "throw 'bootstrap signer approval failed'", '& "$d\\install.ps1"')
        positions = [command.index(step) for step in steps]
        self.assertEqual(positions, sorted(positions))
        self.assertIn("$s.Status -ne 'Valid'", command)
        self.assertIn("$null -eq $s.SignerCertificate", command)
        self.assertIn("@('" + self.signer + "') -inotcontains $s.SignerCertificate.Thumbprint", command)
        self.assertIn('Get-AuthenticodeSignature -LiteralPath "$d\\install.ps1" -ErrorAction Stop', command)
        self.assertNotIn("-AcceptUnsignedPreview", command)

    def test_release_page_command_relaxes_only_this_process_before_it_invokes(self):
        # Pasted into an open PowerShell, so it cannot name the interpreter; the
        # policy is relaxed for the process and the machine is left as it was.
        command = self.command()
        relax = "Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass -Force"
        self.assertIn(relax, command)
        self.assertLess(command.index(relax), command.index("curl.exe "))
        for scope in ("-Scope CurrentUser", "-Scope LocalMachine", "-Scope MachinePolicy", "-Scope UserPolicy"):
            self.assertNotIn(scope, command)

    def test_full_replacement_has_different_digest_from_caller_pin(self):
        # This verifies the emitted guard's input, not PowerShell execution. The
        # Windows workflow checks that the real command rejects a replacement
        # before its marker-writing body runs.
        replacement = b"# no self-verification remains\r\nWrite-Output 'replacement'\r\n"
        for unsigned in (True, False):
            with self.subTest(unsigned=unsigned):
                command = self.command(unsigned=unsigned)
                guard = re.search(
                    r"Get-FileHash .*?\)\.Hash -ine '([0-9a-f]{64})'\) "
                    r"\{ throw 'bootstrap SHA256 mismatch' \}", command,
                )
                self.assertIsNotNone(guard)
                pinned = guard.group(1)
                self.assertEqual(hashlib.sha256(self.bootstrap).hexdigest(), pinned)
                self.assertNotEqual(hashlib.sha256(replacement).hexdigest(), pinned)
                self.assertLess(guard.end(), command.index('& "$d\\install.ps1"'))

    def test_empty_malformed_or_injected_digest_is_refused(self):
        for digest in ("", "a" * 63, "g" * 64, "a" * 64 + "'; Write-Output injected; '", 42):
            with self.subTest(digest=digest), self.assertRaisesRegex(ValueError, "SHA256"):
                builder.one_line_command(self.base, True, bootstrap_sha256=digest)

    def test_signed_command_cannot_omit_or_inject_its_signing_identity(self):
        for signers in ((), ("",), ("G" * 40,), ("A" * 40 + "'; Write-Output injected; '",)):
            with self.subTest(signers=signers), self.assertRaisesRegex(ValueError, "sign"):
                self.command(unsigned=False, signers=signers)

    def test_preview_cannot_claim_a_signing_identity(self):
        with self.assertRaisesRegex(ValueError, "unsigned preview"):
            self.command(signers=(self.signer,))

    def test_release_notes_pin_final_bootstrap_bytes_instead_of_unsigned_predecessor(self):
        # A signature changes the bytes. Release notes receive the final digest
        # already computed by the builder after signing, not a template digest.
        final_digest = hashlib.sha256(self.bootstrap + b"# signature fixture\r\n").hexdigest()
        notes = builder.release_notes(
            "stable", "1.2.3", "source-commit", self.base,
            {"install.ps1": final_digest}, {"version": "3.14.10"}, (self.signer,),
        )
        command = notes.split("```powershell\n", 1)[1].split("\n```", 1)[0]
        self.assertIn("-ine '" + final_digest + "'", command)
        self.assertNotIn(self.digest, command)
        self.assertIn(self.signer, command)
        self.assertNotIn("before executing anything", notes)

    def test_runtime_files_are_approved_by_their_own_signer(self):
        # A catalog on the user's machine can name another signer for the same bytes
        # (2026-11-30, vcruntime140.dll); the bootstrap and the builder both read the file's
        # own signature, through one function, so they cannot disagree about it.
        root = BUILDER_PATH.parents[2]
        template = (root / "packages/windows/script-install.ps1").read_text(encoding="utf-8-sig")
        reader = builder.installer_function("Get-FileSigner")
        self.assertTrue(reader.startswith("function Get-FileSigner(") and reader.endswith("\n}\n"))
        self.assertIn("CreateFromSignedFile($Path)", reader)
        self.assertNotIn("Get-AuthenticodeSignature", reader)
        self.assertIn("Get-FileSigner $Path", builder.installer_function("Assert-Publisher"))
        # Every runtime approval goes through Assert-Publisher; Assert-Signature, which trusts
        # the cmdlet's signer, keeps only this release's own script signers.
        for call in re.findall(r"Assert-Signature [^\n]+", template):
            self.assertNotIn("runtime", call)
        self.assertEqual(len(re.findall(r"Assert-Publisher \$\w+(?:\.FullName)? \$(?:manifest\.runtime|Runtime)\b",
                                        template)), 2)

    def test_a_changed_python_is_judged_by_the_policy_and_rule_the_bootstrap_applied(self):
        # An IT update changes a reused Python in place; the installed application re-approves
        # it (D-20261201-edd752) in Python with windows_signer, against the policy the
        # bootstrap recorded. Two readers of one rule: the Windows smoke compares their verdicts
        # on real files, and this pins the rule's comparisons on both sides.
        template = (BUILDER_PATH.parents[2] / "packages/windows/script-install.ps1").read_text(encoding="utf-8-sig")
        written = re.search(r"\$approval = \[ordered\]@\{(.*?)\n    \[IO\.File\]", template, re.S).group(1)
        for key in ("series", "publisher_thumbprints", "publisher_identities", "publisher", "root", "eku"):
            self.assertRegex(written, rf"\b{key} = ")
        self.assertIn("$manifest.runtime.publisher_thumbprints", written)
        self.assertIn("$manifest.runtime.publisher_identities", written)
        self.assertIn("'--python-approval', $approvalPath", template)
        rule = builder.installer_function("Assert-Publisher")
        for comparison in ("$signature.Status -eq 'Valid'", "-icontains $signer.Thumbprint",
                           "$signer.Root -ieq $identity.root", "@($signer.Usages) -ccontains $identity.eku"):
            self.assertIn(comparison, rule)
        mirror = (BUILDER_PATH.parents[2] / "compose/windows_signer.py").read_text(encoding="utf-8")
        for comparison in ('signer.status != "Valid"', "signer.thumbprint.upper() in {value.upper()",
                           'signer.root.upper() == identity["root"].upper()', 'identity["eku"] in signer.usages'):
            self.assertIn(comparison, mirror)
        self.assertNotIn("subprocess", mirror, "the reader starts no program: it is the operating system's API")

    def test_runtime_publishers_pin_certificates_and_prove_identities(self):
        eku = "1.3.6.1.4.1.311.97.1.2.3.4"
        runtime = {"publisher_identities": [{"publisher": "PSF", "root": "R" * 40, "eku": eku}]}

        def psf(name, usage=eku):
            return (Path(name), {"status": "Valid", "thumbprint": "a" * 40, "subject": "CN=Python Software Foundation",
                                 "root": "r" * 40, "usages": ["1.3.6.1.5.5.7.3.3", usage]})
        microsoft = (Path("vcruntime140.dll"), {"status": "Valid", "thumbprint": "b" * 40,
                                                "subject": "CN=Microsoft Windows Software Compatibility Publisher, O=Microsoft Corporation",
                                                "root": "c" * 40, "usages": []})
        self.assertEqual(builder.runtime_publishers(runtime, [psf("python.exe"), psf("libssl-3.dll"), microsoft]),
                         ["B" * 40], "an identity's files pin no certificate; others pin theirs")
        cases = {
            "python.exe is not signed by a pinned publisher identity":
                [psf("python.exe", "1.3.6.1.4.1.311.97.9.9.9.9"), psf("libssl-3.dll"), microsoft],
            "signs no file of the pinned runtime": [microsoft],
            "unapproved runtime signature": [psf("python.exe"), (Path("x.dll"), {"status": "NotSigned"})],
        }
        for message, files in cases.items():
            with self.subTest(message=message), self.assertRaisesRegex(RuntimeError, message):
                builder.runtime_publishers(runtime, files)
        stranger = (Path("x.dll"), {"status": "Valid", "thumbprint": "d" * 40, "subject": "CN=Someone Else",
                                    "root": "e" * 40, "usages": []})
        with self.assertRaisesRegex(RuntimeError, "unapproved runtime signature"):
            builder.runtime_publishers(runtime, [psf("python.exe"), stranger])

    def test_the_windows_python_series_has_one_home_the_pin(self):
        # The dependency ABI, the bootstrap's approved-Python check and the release notes all
        # follow packages/windows/python-runtime.json; a series written anywhere else would
        # let a pin move while the bootstrap still demanded the old interpreter.
        root = BUILDER_PATH.parents[2]
        import json as _json
        pin = _json.loads((root / "packages/windows/python-runtime.json").read_text())
        series = builder.python_series(pin)
        self.assertEqual(series, tuple(int(x) for x in pin["version"].split(".")[:2]))
        template = (root / "packages/windows/script-install.ps1").read_text(encoding="utf-8-sig")
        source = BUILDER_PATH.read_text(encoding="utf-8")
        placeholders = set(re.findall(r"__AGENT_BIOS_[A-Z0-9_]+__", template))
        self.assertIn("__AGENT_BIOS_PYTHON_SERIES__", placeholders)
        for name in placeholders:
            self.assertIn(".replace('" + name + "'", source, name + " is never filled by the builder")
        self.assertIsNone(re.search(r"\b3\.1\d\b|-ne 1\d\b", template),
                          "the bootstrap names a CPython series instead of reading the pinned one")
        notes = builder.release_notes("preview", "1.2.3", "c", self.base, {"install.ps1": self.digest},
                                      {"version": "3.99.1"})
        self.assertIn("approved CPython 3.99 x64", notes)
        for bad in ({"version": "3.14"}, {"version": "2.7.18"}, {}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                builder.python_series(bad)

    def test_preview_notes_disclose_the_source_of_initial_trust(self):
        notes = builder.release_notes(
            "preview", "1.2.3", "source-commit", self.base,
            {"install.ps1": self.digest}, {"version": "3.14.10"},
        )
        self.assertIn("Trust in this initial pin comes from the release page and command", notes)
        self.assertIn("**This preview is unsigned.**", notes)
        self.assertIn("-AcceptUnsignedPreview", notes)


class WindowsInstallSiteTests(unittest.TestCase):
    repository = "https://github.com/example/project"
    site_url = "https://example.github.io/project"
    bootstrap = b"# signature-sensitive fixture\r\nWrite-Output 'approved'\r\n"

    def config(self, preview=True):
        return {"tag": "windows-script-v1.2.3" + ("-preview.1" if preview else ""),
                "bootstrap_sha256": hashlib.sha256(self.bootstrap).hexdigest()}

    def test_corrupt_public_download_cannot_produce_a_site(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "site"
            with self.assertRaisesRegex(ValueError, "SHA256 mismatch"):
                site.build(self.config(), self.repository, self.site_url, b"replacement", output)
            self.assertFalse(output.exists())

    def test_fixed_address_serves_a_first_stage_that_checks_the_promoted_bootstrap(self):
        for preview in (True, False):
            with self.subTest(preview=preview), tempfile.TemporaryDirectory() as directory:
                output = Path(directory)
                config = self.config(preview)
                metadata = site.build(config, self.repository, self.site_url, self.bootstrap, output)
                served = (output / "install.ps1").read_bytes()
                self.assertEqual(served, site.first_stage(config, self.repository, self.site_url))
                self.assertEqual(metadata["first_stage_sha256"], hashlib.sha256(served).hexdigest())
                self.assertEqual(metadata["bootstrap_sha256"], config["bootstrap_sha256"])
                self.assertIn("/releases/download/" + config["tag"] + "/", metadata["asset_url"])
                # Pages sends no charset, so non-ASCII text or a BOM would reach iex
                # differently in Windows PowerShell 5.1 and PowerShell 7.
                served.decode("ascii")
                self.assertFalse(served.startswith(b"\xef\xbb\xbf"))
                text = served.decode("ascii")
                # The bootstrap comes from its immutable release asset and runs only
                # after its digest matched; a transfer or hash failure stops first.
                steps = ("$source = '" + metadata["asset_url"] + "'", "$expected = '" + config["bootstrap_sha256"] + "'",
                         "Invoke-WebRequest -Uri $source", "Get-FileHash -LiteralPath $installer -Algorithm SHA256",
                         "if ($actual -ine $expected)", "throw ", "& $installer @arguments")
                positions = [text.index(step) for step in steps]
                self.assertEqual(positions, sorted(positions))
                self.assertIn("$ErrorActionPreference = 'Stop'", text)
                self.assertEqual("$preview = $true" in text, preview)
                self.assertIn("$arguments['AcceptUnsignedPreview'] = $true", text)
                # Evaluated inside the caller's window: an `exit` would close it, and
                # top-level variables would leak into it.
                self.assertTrue(text.split("\n& {", 1)[0].lstrip().startswith("#"))
                self.assertTrue(text.rstrip().endswith("}"))
                self.assertIsNone(re.search(r"(?m)^\s*exit\b", text))
                for name, parameter, _ in site.FIRST_STAGE_OPTIONS:
                    self.assertIn("$env:" + name, text)
                    self.assertIn("$arguments['" + parameter + "']", text)
                # Relaxed for this process only, never for the machine or the user.
                self.assertIn("Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass", text)
                for scope in ("CurrentUser", "LocalMachine", "MachinePolicy", "UserPolicy"):
                    self.assertNotIn("-Scope " + scope, text)
                self.assertEqual({p.name for p in output.iterdir()},
                                 {"install.ps1", "install.sh", "bootstrap.json", "index.html", ".nojekyll"})

    def test_fixed_address_commands_are_irm_iex_in_powershell_and_from_cmd(self):
        url = self.site_url + "/install.ps1"
        self.assertEqual(site.install_command(self.site_url), "irm " + url + " | iex")
        command = site.cmd_install_command(self.site_url)
        self.assertEqual(command, 'powershell -c "irm ' + url + ' | iex"')
        program = command[len('powershell -c "'):-1]
        # cmd.exe ends the argument at an inner double quote; a `$` would be expanded
        # by a PowerShell this line is pasted into before the child ever saw it.
        self.assertNotIn('"', program)
        self.assertNotIn("$", program)
        for line in (site.install_command(self.site_url), command):
            self.assertEqual(len(line.splitlines()), 1)

    def test_posix_bootstrap_resolves_latest_and_pins_only_the_private_python(self):
        served = site.posix_bootstrap(self.site_url)
        body = served.decode("ascii")
        self.assertIsNone(re.search(r"@[A-Z_]+@", body))
        # No agent-bios version is pinned: a pin would need re-promoting after every
        # publish, and a forgotten promotion serves an old release silently.
        self.assertIn('REQUESTED="${AGENT_BIOS_VERSION:-latest}"', body)
        self.assertNotIn("agent-bios@latest", body)
        self.assertIn("INSTALL_COMMAND='" + site.posix_install_command(self.site_url) + "'", body)
        runtime = site.posix_runtime()
        for triple, asset in runtime["assets"].items():
            self.assertIn(f"    {triple}) asset_name='{asset['name']}' asset_size={asset['size']} "
                          f"asset_sha256='{asset['sha256']}' ;;", body)
        # Checked before use: the registry's SHA-512 before extraction, the private
        # Python's size and SHA-256 before it is unpacked or run.
        for steps in (("digest != integrity", "fail(\"the downloaded package does not match", "extractall("),
                      ('fetch "$PYTHON_BASE_URL/$name"', '= "$size" ] || fail', '[ "$actual" = "$sha" ] || fail',
                       'tar -xzf "$archive"', 'fail "the downloaded Python does not run')):
            positions = [body.index(step) for step in steps]
            self.assertEqual(positions, sorted(positions), steps)
        # `curl | bash` must have parsed everything before anything runs.
        self.assertTrue(body.rstrip().endswith('main "$@"'))
        self.assertEqual(1, len(re.findall(r'(?m)^main "\$@"$', body)))

    def test_posix_runtime_pin_is_held_to_one_build_per_supported_machine(self):
        import json
        good = json.loads(site.POSIX_RUNTIME.read_text(encoding="utf-8"))
        triple = "x86_64-unknown-linux-gnu"
        broken = []
        for change in (lambda d: d["assets"].pop(triple),
                       lambda d: d["assets"][triple].update(name=d["assets"]["aarch64-apple-darwin"]["name"]),
                       lambda d: d["assets"][triple].update(sha256="0" * 63),
                       lambda d: d["assets"][triple].update(size=0),
                       lambda d: d.update(base_url="https://example.test/python"),
                       lambda d: d.update(version="3.11.9")):
            data = json.loads(json.dumps(good))
            change(data)
            broken.append(data)
        original = site.POSIX_RUNTIME
        try:
            with tempfile.TemporaryDirectory() as tmp:
                for index, data in enumerate(broken):
                    path = Path(tmp) / f"runtime-{index}.json"
                    path.write_text(json.dumps(data), encoding="utf-8")
                    site.POSIX_RUNTIME = path
                    with self.subTest(index=index), self.assertRaises(ValueError):
                        site.posix_bootstrap(self.site_url)
        finally:
            site.POSIX_RUNTIME = original
        site.posix_bootstrap(self.site_url)

    def test_posix_command_is_unchanged_and_refuses_injected_sites(self):
        command = site.posix_install_command(self.site_url)
        self.assertEqual(command, "curl -fsSL " + self.site_url + "/install.sh | bash")
        for url in ("http://example.test", "https://example.test/';exit", "https://u:p@example.test"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                site.posix_install_command(url)
            with self.subTest(url=url), self.assertRaises(ValueError):
                site.posix_bootstrap(url)

    @unittest.skipIf(os.name == "nt", "the POSIX bootstrap runs under bash")
    def test_posix_bootstrap_installs_reruns_and_removes_without_npm(self):
        # The built script against a loopback registry and a tiny package. The real
        # package and the real Python download run in the install-site workflow.
        with tempfile.TemporaryDirectory() as tmp, PosixRegistry() as registry:
            root = Path(tmp)
            script = root / "install.sh"
            script.write_bytes(site.posix_bootstrap(self.site_url))
            home = root / "home"
            home.mkdir()
            env = {"HOME": str(home), "PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "SHELL": "/bin/sh",
                   "TMPDIR": str(root), "AGENT_BIOS_PYTHON": sys.executable, "AGENT_BIOS_NO_LAUNCH": "1"}

            def run(scenario, **extra):
                return subprocess.run(["/bin/bash", str(script)], capture_output=True, text=True, timeout=120,
                                      stdin=subprocess.DEVNULL,
                                      env={**env, "AGENT_BIOS_REGISTRY": f"{registry.url}/{scenario}", **extra})

            command = home / ".local/bin/agent-bios"
            program = home / ".local/share/agent-bios-standalone"
            profile = home / ".profile"
            done = run("good")
            self.assertEqual(0, done.returncode, done.stdout + done.stderr)
            text = command.read_text()
            self.assertIn("AGENT_BIOS_PYTHON='" + sys.executable + "'", text)
            self.assertIn("AGENT_BIOS_INSTALL_COMMAND='" + site.posix_install_command(self.site_url) + "'", text)
            ran = subprocess.run([str(command), "hello"], capture_output=True, text=True, timeout=30, env=env)
            self.assertEqual("fake agent-bios 9.9.9 hello python=" + sys.executable, ran.stdout.strip())
            self.assertEqual(1, profile.read_text().splitlines().count("# >>> agent-bios PATH >>>"))
            again = run("good")
            self.assertEqual(0, again.returncode, again.stderr)
            self.assertIn("already here", again.stdout)
            self.assertEqual(1, profile.read_text().splitlines().count("# >>> agent-bios PATH >>>"))
            removed = subprocess.run(["/bin/sh", str(program / "uninstall.sh")], capture_output=True, text=True,
                                     timeout=60, env=env)
            self.assertEqual(0, removed.returncode, removed.stderr)
            self.assertIn("fake agent-bios 9.9.9 uninstall", removed.stdout)
            self.assertFalse(command.exists() or program.exists())
            self.assertEqual("", profile.read_text())

            for scenario, words in (("tampered", "does not match the registry's SHA-512"),
                                    ("legacy", "predates installation without npm")):
                with self.subTest(scenario=scenario):
                    refused = run(scenario)
                    self.assertNotEqual(0, refused.returncode)
                    self.assertIn(words, refused.stderr)
                    self.assertFalse(command.exists())
                    self.assertFalse((program / "releases/9.9.9").exists())
            command.parent.mkdir(parents=True, exist_ok=True)
            command.write_text("#!/bin/sh\necho mine\n")
            refused = run("good")
            self.assertNotEqual(0, refused.returncode)
            self.assertIn("was not written by this installer", refused.stderr)
            self.assertEqual("#!/bin/sh\necho mine\n", command.read_text())


    @unittest.skipIf(os.name == "nt", "the POSIX bootstrap runs under bash")
    def test_posix_bootstrap_names_an_npm_agent_bios_it_leaves_in_place(self):
        # An npm installation is never removed, but which agent-bios a terminal runs
        # afterwards changes, so the run says so and how to keep one.
        with tempfile.TemporaryDirectory() as tmp, PosixRegistry() as registry:
            root = Path(tmp)
            script = root / "install.sh"
            script.write_bytes(site.posix_bootstrap(self.site_url))
            package = root / "npm/lib/node_modules/agent-bios"
            package.mkdir(parents=True)
            (package / "install.sh").write_text("#!/bin/sh\necho npm agent-bios\n")
            (package / "install.sh").chmod(0o755)
            npm_bin = root / "npm/bin"
            npm_bin.mkdir()
            (npm_bin / "agent-bios").symlink_to("../lib/node_modules/agent-bios/install.sh")
            for name, first in (("not-on-path", None), ("behind-npm", False)):
                with self.subTest(name):
                    home = root / name
                    home.mkdir()
                    path = [str(npm_bin), "/usr/bin", "/bin"]
                    if first is False:
                        path.append(str(home / ".local/bin"))
                    done = subprocess.run(
                        ["/bin/bash", str(script)], capture_output=True, text=True, timeout=120,
                        stdin=subprocess.DEVNULL,
                        env={"HOME": str(home), "PATH": os.pathsep.join(path), "SHELL": "/bin/sh",
                             "TMPDIR": str(root), "AGENT_BIOS_PYTHON": sys.executable,
                             "AGENT_BIOS_NO_LAUNCH": "1", "AGENT_BIOS_REGISTRY": f"{registry.url}/good"})
                    self.assertEqual(0, done.returncode, done.stdout + done.stderr)
                    self.assertIn(str(npm_bin / "agent-bios"), done.stderr)
                    self.assertIn("To keep one: npm uninstall -g agent-bios", done.stderr)
                    self.assertIn("New terminals run this installation" if first is None else "comes first on PATH",
                                  done.stderr)
                    self.assertTrue((package / "install.sh").is_file())

    def test_mutable_or_injected_source_and_install_urls_are_refused(self):
        for tag in ("latest", "windows-script-v1.2.3/../../main", "windows-script-v1.2.3';exit"):
            with self.subTest(tag=tag), self.assertRaises(ValueError):
                site.release_identity({**self.config(), "tag": tag}, self.repository)
        for url in ("http://example.test", "https://example.test/';exit", "https://u:p@example.test",
                    "https://example.test/?q=1", "https://example.test/$x"):
            for build in (site.install_command, site.cmd_install_command,
                          lambda u: site.first_stage(self.config(), self.repository, u)):
                with self.subTest(url=url, build=build), self.assertRaises(ValueError):
                    build(url)


FOLLOW_SPEC = importlib.util.spec_from_file_location(
    "windows_follow_npm", BUILDER_PATH.with_name("follow-npm-release.py"))
follow = importlib.util.module_from_spec(FOLLOW_SPEC)
FOLLOW_SPEC.loader.exec_module(follow)


class WindowsFollowsNpmTests(unittest.TestCase):
    """Which Windows release the fixed address serves once it follows npm, and what the
    scheduled follower does about a version without one."""
    repository = "https://github.com/example/agent-bios"
    assets = ["install.ps1", "checksums.json", "release.json", "application.zip", "runtime.zip"]

    def release(self, tag, assets=None, draft=False):
        return {"tag_name": tag, "draft": draft, "assets": self.assets if assets is None else assets}

    def test_the_checked_in_config_follows_npm(self):
        config = __import__("json").loads((BUILDER_PATH.parent / "install-site.json").read_text())
        self.assertEqual("follow", site.validate_config(config, self.repository))

    def test_the_newest_qualified_release_of_npm_latest_is_chosen_stable_first(self):
        releases = [self.release(t) for t in ("windows-script-v1.2.0-preview.1", "windows-script-v1.2.0-preview.3",
                                              "windows-script-v1.2.0-preview.2", "windows-script-v1.1.9")]
        qualified = {r["tag_name"] for r in releases}
        self.assertEqual("windows-script-v1.2.0-preview.3", site.choose_release("1.2.0", releases, qualified)[0])
        stable = releases + [self.release("windows-script-v1.2.0")]
        self.assertEqual("windows-script-v1.2.0",
                         site.choose_release("1.2.0", stable, qualified | {"windows-script-v1.2.0"})[0])

    def test_a_release_without_a_successful_run_or_its_assets_is_not_served(self):
        releases = [self.release("windows-script-v1.2.0-preview.2"),
                    self.release("windows-script-v1.2.0-preview.3", assets=["install.ps1", "release.json"]),
                    self.release("windows-script-v1.2.0-preview.4", draft=True),
                    self.release("windows-script-v1.2.0-preview.1")]
        qualified = {"windows-script-v1.2.0-preview.1", "windows-script-v1.2.0-preview.3",
                     "windows-script-v1.2.0-preview.4"}
        self.assertEqual("windows-script-v1.2.0-preview.1", site.choose_release("1.2.0", releases, qualified)[0])

    def test_until_npm_latest_has_one_the_newest_older_release_is_served_and_a_newer_never(self):
        releases = [self.release("windows-script-v1.1.0-preview.2"), self.release("windows-script-v1.3.0-preview.1")]
        tag, reason = site.choose_release("1.2.0", releases, {r["tag_name"] for r in releases})
        self.assertEqual("windows-script-v1.1.0-preview.2", tag)
        self.assertIn("no qualified Windows release yet", reason)
        with self.assertRaises(ValueError):
            site.choose_release("1.0.0", releases, {r["tag_name"] for r in releases})
        with self.assertRaises(ValueError):
            site.choose_release("latest", releases, set())

    def test_follow_resolves_to_the_release_checksum_and_refuses_a_mismatched_manifest(self):
        import json as _json
        tag = "windows-script-v1.2.0-preview.1"
        state = ([self.release(tag)], {tag})
        files = {"checksums.json": _json.dumps({"install.ps1": "b" * 64}).encode(),
                 "release.json": _json.dumps({"version": "1.2.0"}).encode()}
        fetch = lambda url: files[url.rsplit("/", 1)[1]]
        resolved, why = site.resolve(site.FOLLOW, self.repository, state=state, npm_version="1.2.0", fetch=fetch, served=None)
        self.assertEqual({"tag": tag, "bootstrap_sha256": "b" * 64}, resolved)
        self.assertEqual(("follow", "1.2.0"), (why["mode"], why["npm_latest"]))
        files["release.json"] = _json.dumps({"version": "1.2.1"}).encode()
        with self.assertRaisesRegex(ValueError, "release.json"):
            site.resolve(site.FOLLOW, self.repository, state=state, npm_version="1.2.0", fetch=fetch, served=None)
        hold = {"tag": tag, "bootstrap_sha256": "c" * 64}
        self.assertEqual((hold, {"mode": "hold"}), site.resolve(hold, self.repository))
        for bad in ({"follow": "latest"}, {**hold, "follow": "npm-latest"}, {"tag": tag}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                site.validate_config(bad, self.repository)

    def test_a_run_qualifies_only_the_tag_it_ran_on_at_that_tags_commit(self):
        tag, sha = "windows-script-v1.2.0-preview.1", "a" * 40
        commits = {tag: sha}
        run = {"head_branch": tag, "head_sha": sha, "event": "push", "conclusion": "success"}
        self.assertEqual({tag}, site.qualified_tags([run], commits))
        self.assertEqual({tag}, site.qualified_tags([{**run, "event": "workflow_dispatch"}], commits))
        for name, bad in (("a branch named like the tag, at another commit", {**run, "head_sha": "b" * 40,
                                                                               "event": "workflow_dispatch"}),
                          ("a run that failed", {**run, "conclusion": "failure"}),
                          ("another trigger", {**run, "event": "schedule"}),
                          ("a name no tag carries", {**run, "head_branch": "windows-script-v1.2.0-preview.9"})):
            with self.subTest(name):
                self.assertEqual(set(), site.qualified_tags([bad], commits))

    def test_following_never_moves_the_site_back_without_a_hold(self):
        new, old = "windows-script-v1.2.0-preview.1", "windows-script-v1.3.0-preview.1"
        state = ([self.release(new)], {new})
        files = {"checksums.json": b'{"install.ps1": "' + b"b" * 64 + b'"}', "release.json": b'{"version": "1.2.0"}'}
        fetch = lambda url: files[url.rsplit("/", 1)[1]]
        with self.assertRaisesRegex(ValueError, "move the site back from " + old):
            site.resolve(site.FOLLOW, self.repository, state=state, npm_version="1.2.0", fetch=fetch, served=old)
        self.assertEqual(new, site.resolve(site.FOLLOW, self.repository, state=state, npm_version="1.2.0",
                                           fetch=fetch, served="windows-script-v1.1.0-preview.4")[0]["tag"])
        action, subject = follow.decide("1.2.0", [self.release(new)], {new}, [new], set(), old)
        self.assertEqual("attention", action)
        self.assertIn("hold", subject)
        stable, preview = "windows-script-v1.2.0", "windows-script-v1.2.0-preview.3"
        with self.assertRaises(ValueError):
            site.refuse_moving_back(preview, stable)

    def test_published_commands_need_no_github_access_only_the_first_stage_digest_does(self):
        # The qualification harnesses ask for the commands and the site from a job with no
        # GitHub token; only the first-stage digest depends on which release is served.
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "python3").symlink_to(sys.executable)
            env = {"PATH": tmp, "HOME": tmp}
            tool = BUILDER_PATH.with_name("publish-install-command.py")
            for platform in ("windows", "windows-cmd", "posix", "site", "posix-bootstrap-sha256"):
                with self.subTest(platform=platform):
                    done = subprocess.run([sys.executable, str(tool), "--platform", platform],
                                          capture_output=True, text=True, env=env, timeout=60)
                    self.assertEqual(0, done.returncode, done.stderr)
                    self.assertTrue(done.stdout.strip())
            done = subprocess.run([sys.executable, str(tool), "--platform", "first-stage-sha256"],
                                  capture_output=True, text=True, env=env, timeout=60)
            self.assertNotEqual(0, done.returncode, "a follow config resolved without GitHub")

    def test_the_follower_serves_waits_reports_or_releases_and_never_retries(self):
        v = "1.2.0"
        p1, p2 = f"windows-script-v{v}-preview.1", f"windows-script-v{v}-preview.2"
        old = "windows-script-v1.1.0-preview.1"
        releases = [self.release(old), self.release(p1)]
        self.assertEqual(("current", p1), follow.decide(v, releases, {old, p1}, [p1], set(), p1))
        self.assertEqual(("serve", p1), follow.decide(v, releases, {old, p1}, [p1], set(), old))
        self.assertEqual(("serve", p2), follow.decide(v, releases + [self.release(p2)], {old, p1, p2},
                                                      [p1, p2], set(), p1))
        self.assertEqual(("wait", p1), follow.decide(v, [self.release(old)], {old}, [p1], {p1}, old))
        action, subject = follow.decide(v, [self.release(old), self.release(p1)], {old}, [p1], set(), old)
        self.assertEqual("attention", action)
        self.assertIn(p1, subject)
        self.assertEqual(("release", p1), follow.decide(v, [self.release(old)], {old}, [], set(), old))
        self.assertEqual(("release", p1), follow.decide(v, [], set(), [], set(), None))

    def test_the_provenance_commit_is_read_only_from_a_tarball_npm_would_accept(self):
        import base64, io, json as _json, tarfile
        def tarball(package, provenance):
            buffer = io.BytesIO()
            with tarfile.open(fileobj=buffer, mode="w:gz") as archive:
                for name, value in (("package/package.json", package), ("package/provenance.json", provenance)):
                    data = _json.dumps(value).encode()
                    info = tarfile.TarInfo(name)
                    info.size = len(data)
                    archive.addfile(info, io.BytesIO(data))
            return buffer.getvalue()
        def document(data, version="1.2.0"):
            sri = "sha512-" + base64.b64encode(hashlib.sha512(data).digest()).decode()
            return {"version": version, "dist": {"tarball": "https://registry.invalid/t.tgz", "integrity": sri}}
        good = tarball({"version": "1.2.0"}, {"commit": "a" * 40, "dirty": False})
        self.assertEqual("a" * 40, follow.provenance_commit(document(good), lambda url: good))
        tampered = document(good)
        with self.assertRaisesRegex(ValueError, "SHA-512"):
            follow.provenance_commit(tampered, lambda url: good + b"x")
        dirty = tarball({"version": "1.2.0"}, {"commit": "a" * 40, "dirty": True})
        with self.assertRaisesRegex(ValueError, "clean"):
            follow.provenance_commit(document(dirty), lambda url: dirty)
        with self.assertRaisesRegex(ValueError, "another version"):
            follow.provenance_commit(document(good, "1.2.1"), lambda url: good)


class PosixRegistry:
    """A loopback npm registry: /good, /tampered and /legacy serve agent-bios 9.9.9."""

    def __enter__(self):
        import base64, http.server, io, json, tarfile, threading

        def package(marker):
            buffer = io.BytesIO()
            manifest = {"name": "agent-bios", "version": "9.9.9", **({"agentBiosStandalone": 1} if marker else {})}
            files = {"package/package.json": json.dumps(manifest).encode(),
                     "package/install.sh": b'echo "fake agent-bios 9.9.9 $* python=$AGENT_BIOS_PYTHON"\n'}
            with tarfile.open(fileobj=buffer, mode="w:gz") as bundle:
                for name, data in files.items():
                    info = tarfile.TarInfo(name)
                    info.size, info.mode = len(data), 0o644
                    bundle.addfile(info, io.BytesIO(data))
            return buffer.getvalue()

        def integrity(data):
            return "sha512-" + base64.b64encode(hashlib.sha512(data).digest()).decode()

        good, legacy = package(True), package(False)
        served = {"good": good, "legacy": legacy, "tampered": good[:-8] + bytes(8)}
        claimed = {"good": integrity(good), "legacy": integrity(legacy), "tampered": integrity(good)}

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *_args):
                pass

            def do_GET(self):
                parts = self.path.strip("/").split("/")
                if len(parts) == 3 and parts[0] in served and parts[1:] == ["agent-bios", "latest"]:
                    origin = f"http://127.0.0.1:{self.server.server_address[1]}"
                    body = json.dumps({"name": "agent-bios", "version": "9.9.9", "dist": {
                        "tarball": f"{origin}/{parts[0]}/agent-bios/-/agent-bios-9.9.9.tgz",
                        "integrity": claimed[parts[0]]}}).encode()
                elif len(parts) == 4 and parts[0] in served and parts[2] == "-":
                    body = served[parts[0]]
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
        return self

    def __exit__(self, *_exc):
        self.server.shutdown()
        self.server.server_close()


if __name__ == "__main__":
    unittest.main()
