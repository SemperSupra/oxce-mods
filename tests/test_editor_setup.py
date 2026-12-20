"""Offline checks for the Codespaces installer. Run with python3 -m unittest discover -s tests -p test_editor_setup.py."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / ".devcontainer/install-oxce-studio.sh"


class EditorSetupTest(unittest.TestCase):
    def run_installer(self, scenario):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            fixture = b"synthetic VSIX fixture"
            digest = hashlib.sha256(fixture).hexdigest()
            script = SCRIPT.read_text()
            script, n = re.subn(r"digest='[0-9a-f]{64}'", f"digest='{digest}'", script)
            self.assertEqual(n, 1)
            (root / "install.sh").write_text(script)
            (root / "fixture").write_bytes(fixture if scenario != "corrupt" else b"corrupted")
            (root / "curl").write_text('#!/bin/sh\nwhile [ "$1" != "-o" ]; do shift; done\ncp "$TEST_DIR/fixture" "$2"\n')
            (root / "code").write_text('''#!/bin/sh
echo "$*" >> "$TEST_DIR/calls"
case "$1" in
  --install-extension) [ "$SCENARIO" != "install-fails" ] ;;
  --list-extensions) [ "$SCENARIO" = "not-listed" ] || echo 'sempersupra.oxce-mod-studio@0.0.1' ;;
  *) exit 2 ;;
esac
''')
            for name in ("curl", "code"):
                (root / name).chmod(0o755)
            env = dict(os.environ, PATH=str(root) + os.pathsep + os.environ["PATH"],
                       TEST_DIR=d, SCENARIO=scenario)
            proc = subprocess.run(["bash", str(root / "install.sh")], env=env, capture_output=True, text=True)
            calls = (root / "calls").read_text() if (root / "calls").exists() else ""
            return proc.returncode, proc.stderr, calls

    def test_success(self):
        code, _, calls = self.run_installer("ok")
        self.assertEqual(code, 0)
        self.assertIn("--install-extension", calls)
        self.assertIn("--list-extensions", calls)

    def test_corruption_never_installs(self):
        code, error, calls = self.run_installer("corrupt")
        self.assertNotEqual(code, 0)
        self.assertIn("digest mismatch", error)
        self.assertEqual(calls, "")

    def test_install_failure(self):
        code, _, _ = self.run_installer("install-fails")
        self.assertNotEqual(code, 0)

    def test_missing_install_receipt(self):
        code, error, _ = self.run_installer("not-listed")
        self.assertNotEqual(code, 0)
        self.assertIn("did not report", error)

    def test_configuration(self):
        recommendations = json.loads((ROOT / ".vscode/extensions.json").read_text())["recommendations"]
        container = json.loads((ROOT / ".devcontainer/devcontainer.json").read_text())
        self.assertIn("openxcom.ruleset-tools", recommendations)
        self.assertIn("redhat.vscode-yaml", recommendations)
        self.assertEqual(container["customizations"]["vscode"]["extensions"], recommendations)
        self.assertIn("install-oxce-studio.sh", container["postAttachCommand"])


if __name__ == "__main__":
    unittest.main()
