import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "source_qualification", ROOT / "scripts/qualify-signal-frontier-source.py"
)
qualification = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(qualification)


class SourceBuildEnvironmentTests(unittest.TestCase):
    def test_explicit_controls_do_not_mutate_callers_environment(self):
        inherited = {
            "PATH": "retained",
            "GOFLAGS": "-overlay=unrecorded.json",
            "GOENV": "unrecorded-go-env",
            "GOWORK": "unrecorded-workspace",
            "GOTOOLCHAIN": "auto",
            "GOPROXY": "unrequested-provider",
            "GOSUMDB": "unrequested-provider",
        }
        before = dict(inherited)
        bounded = qualification.build_environment(inherited)
        self.assertEqual(inherited, before)
        self.assertEqual(bounded["PATH"], "retained")
        self.assertEqual(
            {key: bounded[key] for key in qualification.SOURCE_GO_ENV},
            {"GOFLAGS": "", "GOENV": "off", "GOWORK": "off",
             "GOTOOLCHAIN": "local", "GOPROXY": "off", "GOSUMDB": "off"},
        )

    def test_real_compiler_ignores_environment_and_persisted_source_overlays(self):
        compiler = shutil.which("go")
        if compiler is None:
            self.skipTest("Go compiler unavailable; native overlay rep not run")
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            fixture = base / "fixture"
            fixture.mkdir()
            (fixture / "go.mod").write_text("module example.invalid/source-env-test\n\ngo 1.18\n")
            original = b'package main\nimport "os"\nfunc main() { os.Stdout.WriteString("ORIGINAL\\n") }\n'
            source = fixture / "main.go"
            source.write_bytes(original)
            replacement = base / "replacement.go"
            replacement.write_bytes(original.replace(b"ORIGINAL", b"UNRECORDED"))
            (base / "overlay.json").write_text(json.dumps({
                "Replace": {str(source): str(replacement)}
            }))
            persisted = base / "go-env"
            persisted.write_text("GOFLAGS=-overlay=../overlay.json\n")

            def build_and_run(env, label):
                exe = base / (label + (".exe" if os.name == "nt" else ""))
                built = subprocess.run(
                    [compiler, "build", "-trimpath", "-buildvcs=false", "-o", str(exe), "."],
                    cwd=fixture, env=env, capture_output=True, text=True,
                )
                self.assertEqual(built.returncode, 0, built.stderr)
                return subprocess.run(
                    [str(exe)], check=True, capture_output=True, text=True
                ).stdout

            for injection in ("environment", "persisted-goenv"):
                with self.subTest(injection=injection):
                    inherited = os.environ.copy()
                    inherited.update(
                        GOPROXY="off", GOSUMDB="off", GOTOOLCHAIN="local", GOWORK="off"
                    )
                    if injection == "environment":
                        inherited.update(GOENV="off", GOFLAGS="-overlay=../overlay.json")
                    else:
                        inherited["GOENV"] = str(persisted)
                        inherited.pop("GOFLAGS", None)
                    # Reproduce the old inherited-environment behavior, then
                    # prove the production environment helper excludes it.
                    self.assertEqual(
                        build_and_run(inherited, injection + "-red"), "UNRECORDED\n"
                    )
                    self.assertEqual(
                        build_and_run(qualification.build_environment(inherited), injection + "-green"),
                        "ORIGINAL\n",
                    )
                    self.assertEqual(source.read_bytes(), original)

    def test_version_probe_also_receives_bounded_environment(self):
        with tempfile.TemporaryDirectory() as folder:
            with mock.patch.object(
                sys, "argv", ["qualify-source", "--go", "controlled-probe", "--out", str(Path(folder) / "new")]
            ), mock.patch.object(
                qualification.subprocess, "run",
                return_value=subprocess.CompletedProcess([], 1, "", "controlled failure"),
            ) as probe, contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit):
                    qualification.main()
            env = probe.call_args.kwargs["env"]
            self.assertEqual(env["GOENV"], "off")
            self.assertEqual(env["GOFLAGS"], "")
            self.assertEqual(env["GOTOOLCHAIN"], "local")
            self.assertFalse((Path(folder) / "new").exists())


class MissionArchiveIdentityTests(unittest.TestCase):
    def test_strict_stage_must_match_previously_recorded_source_digest(self):
        with tempfile.TemporaryDirectory() as folder:
            strict = Path(folder) / "strict.zip"
            digest = qualification.sha(b"original")
            def check():
                report = {"sourceArchiveSHA256": digest}
                qualification.verify_mission_archive(strict, report)
                return report

            with self.assertRaisesRegex(RuntimeError, "regular archive"):
                check()
            strict.mkdir()
            with self.assertRaisesRegex(RuntimeError, "regular archive"):
                check()
            strict.rmdir()
            strict.write_bytes(b"changed")
            with self.assertRaisesRegex(RuntimeError, "differs"):
                check()
            strict.write_bytes(b"original")
            self.assertEqual(check()["missionArchiveSHA256"], digest)
            strict.unlink()
            target = Path(folder) / "target.zip"
            target.write_bytes(b"original")
            try:
                strict.symlink_to(target)
            except OSError:
                return
            with self.assertRaisesRegex(RuntimeError, "regular archive"):
                check()


if __name__ == "__main__":
    unittest.main()
