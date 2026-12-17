"""Exercise the gate using disposable copies of the checkout, never real keys."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

from tests.build_config.validate import ROOT, ValidationError, validate


class ValidatorTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        for name in ("source", "resources", "tests"):
            shutil.copytree(ROOT / name, self.root / name,
                            ignore=shutil.ignore_patterns("__pycache__"))
        for name in ("monkey.jungle", "monkey-beta.jungle", "manifest.xml",
                     "manifest-beta.xml", "export.sh", "export-beta.sh",
                     "export-common.sh", "VERSION"):
            shutil.copy2(ROOT / name, self.root / name)

    def edit(self, path, old, new):
        p = self.root / path
        contents = p.read_text()
        self.assertIn(old, contents)
        p.write_text(contents.replace(old, new, 1))

    def append(self, path, text):
        with (self.root / path).open("a") as output:
            output.write(text)

    def rejects(self, message):
        with self.assertRaisesRegex(ValidationError, message):
            validate(self.root)

    def test_baseline(self):
        validate(self.root)

    def test_formatting_and_comments(self):
        self.edit("monkey.jungle", "project.manifest = ", "  project.manifest= ")
        self.edit("source/RangeDiagnostics.mc", "(:beta)", "(: /* comment */ beta)")
        self.append("source/RangeView.mc", '\n// System.println("ACCEL");\n')
        validate(self.root)

    def test_new_device_both_variants(self):
        for path in ("manifest.xml", "manifest-beta.xml"):
            self.edit(path, "</iq:products>", '<iq:product id="newdevice"/></iq:products>')
        validate(self.root)

    def test_new_beta_only_logging(self):
        self.append("source/RangeDiagnostics.mc",
                    '\n(:beta) function extraDebug() { System.println("new diagnostic"); }\n')
        validate(self.root)

    def test_wrong_prod_manifest(self):
        self.edit("monkey.jungle", "manifest.xml", "manifest-beta.xml")
        self.rejects("incorrect project.manifest")

    def test_wrong_beta_manifest(self):
        self.edit("monkey-beta.jungle", "manifest-beta.xml", "manifest.xml")
        self.rejects("incorrect project.manifest")

    def test_wrong_annotation(self):
        self.edit("monkey.jungle", "= beta", "= production")
        self.rejects("incorrect base.excludeAnnotations")

    def test_device_override(self):
        self.append("monkey.jungle", "\nfr265.excludeAnnotations = production\n")
        self.rejects("unsupported Jungle setting")

    def test_duplicate_setting(self):
        self.append("monkey.jungle", "\nproject.manifest = manifest-beta.xml\n")
        self.rejects("duplicate project.manifest")

    def test_swapped_ids(self):
        prod = "179e0db0-ebe3-4f14-8f03-f8cd0b559e9c"
        beta = "ecb1119e-bc2d-4d05-b1d7-68496a5b6480"
        self.edit("manifest.xml", prod, beta)
        self.edit("manifest-beta.xml", beta, prod)
        self.rejects("application ID")

    def test_same_ids(self):
        self.edit("manifest-beta.xml", "ecb1119e-bc2d-4d05-b1d7-68496a5b6480",
                  "179e0db0-ebe3-4f14-8f03-f8cd0b559e9c")
        self.rejects("application ID")

    def test_uuid_format_normalized(self):
        self.edit("manifest.xml", "179e0db0-ebe3-4f14-8f03-f8cd0b559e9c",
                  "179E0DB0EBE34F148F03F8CD0B559E9C")
        validate(self.root)

    def test_beta_permission_missing(self):
        self.edit("manifest-beta.xml", '<iq:uses-permission id="SensorLogging"/>', "")
        self.rejects("permissions must equal")

    def test_production_permission_leak(self):
        self.edit("manifest.xml", "</iq:permissions>",
                  '<iq:uses-permission id="SensorLogging"/></iq:permissions>')
        self.rejects("beta-only permission")

    def test_normal_permission_missing(self):
        self.edit("manifest.xml", '<iq:uses-permission id="Fit"/>', "")
        self.rejects("missing shared activity permissions")

    def test_device_mismatch(self):
        self.edit("manifest-beta.xml", '<iq:product id="fr265"/>', "")
        self.rejects("device lists differ")

    def test_malformed_manifest(self):
        self.append("manifest.xml", "<")
        with self.assertRaises(ET.ParseError):
            validate(self.root)

    def test_beta_sensor_logger_missing(self):
        self.edit("source/RangeDiagnostics.mc", "options[:sensorLogger] = _sensorLogger;", "")
        self.rejects("missing sensor_logging")

    def test_beta_sensor_logging_disabled(self):
        self.edit("source/RangeDiagnostics.mc", ":enabled => true", ":enabled => false")
        self.rejects("missing sensor_logging")

    def test_beta_console_missing(self):
        self.edit("source/RangeDiagnostics.mc", "System.println(", "someOtherCall(")
        self.rejects("missing console_logging")

    def test_beta_fit_field_missing(self):
        self.edit("source/RangeDiagnostics.mc", "_lastSwingTimestampField.setData(",
                  "_lastSwingTimestampField.otherMethod(")
        self.rejects("missing diagnostic_fit_field")

    def test_beta_factory_wrong(self):
        self.edit("source/RangeDiagnostics.mc", "return new RangeBetaDiagnostics();",
                  "return new RangeProductionDiagnostics();")
        self.rejects("factory must construct")

    def test_beta_annotation_removed(self):
        self.edit("source/RangeDiagnostics.mc", "(:beta)", "")
        self.rejects("production contains")

    def test_shared_console_leak(self):
        self.append("source/Extra.mc", '\nfunction debug() { System.println("sample"); }\n')
        self.rejects("production contains console")

    def test_shared_sensor_leak(self):
        self.append("source/Extra.mc", "\nfunction debug() { return new SensorLogging.SensorLogger({}); }\n")
        self.rejects("production contains sensor")

    def test_shared_fit_leak(self):
        self.append("source/Extra.mc", '\nfunction debug(session) { session.createField("Debug", 8, 0, {}); }\n')
        self.rejects("unapproved FIT fields")

    def test_normal_fit_fields_preserved(self):
        self.edit("source/RangeView.mc", '"Swing Count", FIT_FIELD_SWING_COUNT_RECORD',
                  '"Debug", FIT_FIELD_SWING_COUNT_RECORD')
        self.rejects("normal FIT fields missing|conflicting FIT field")

    def test_prod_diagnostics_not_noop(self):
        self.edit("source/RangeDiagnostics.mc", "RangeDiagnosticsBase.initialize();",
                  "RangeDiagnosticsBase.initialize(); doSomething();")
        self.rejects("must remain a no-op")

    def test_shared_hook_missing(self):
        self.edit("source/RangeView.mc", "_diagnostics.logSample(", "other.logSample(")
        self.rejects("missing diagnostics hook")

    def test_unapproved_resource(self):
        self.edit("resources/fitfields.xml", 'id="0"', 'id="8"')
        self.rejects("unapproved shared FIT field resource")

    def test_export_variant_mismatch(self):
        with self.assertRaisesRegex(ValidationError, "wrong Jungle"):
            validate(self.root, "prod", "monkey-beta.jungle")

    def test_cli_exit_codes(self):
        command = [sys.executable, "-m", "tests.build_config.validate"]
        good = subprocess.run(command, cwd=self.root, capture_output=True, text=True)
        self.assertEqual(good.returncode, 0, good.stderr)
        self.edit("monkey.jungle", "manifest.xml", "manifest-beta.xml")
        bad = subprocess.run(command, cwd=self.root, capture_output=True, text=True)
        self.assertNotEqual(bad.returncode, 0)
        self.assertIn("incorrect project.manifest", bad.stderr)

    def fake_export_env(self):
        # Fake compiler only tests shell routing and the validation barrier;
        # never use a real SDK or private key in these tests.
        sdk = self.root / "sdk"
        (sdk / "bin").mkdir(parents=True)
        (sdk / "bin/monkeybrains.jar").touch()
        key = self.root / "test-key"
        key.touch()
        java = self.root / "jdk/bin/java"
        java.parent.mkdir(parents=True)
        java.write_text("""#!/bin/sh
set -eu
while [ "$#" -gt 0 ]; do
  case "$1" in
    -f) shift; printf '%s' "$1" > compiler-called ;;
    -o) shift; printf 'fake package' > "$1" ;;
  esac
  shift
done
""")
        java.chmod(0o755)
        return dict(os.environ, CONNECTIQ_SDK=str(sdk), GARMIN_DEVELOPER_KEY=str(key),
                    JAVA_HOME=str(java.parent.parent))

    def test_export_routing(self):
        env = self.fake_export_env()
        for script, jungle in (("export.sh", "monkey.jungle"),
                               ("export-beta.sh", "monkey-beta.jungle")):
            with self.subTest(script=script):
                result = subprocess.run(["sh", script], cwd=self.root, env=env,
                                        capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual((self.root / "compiler-called").read_text(), jungle)

    def test_bad_config_blocks_both_exports_before_compiler(self):
        env = self.fake_export_env()
        self.edit("monkey-beta.jungle", "manifest-beta.xml", "manifest.xml")
        for script in ("export.sh", "export-beta.sh"):
            result = subprocess.run(["sh", script], cwd=self.root, env=env,
                                    capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("incorrect project.manifest", result.stderr)
            self.assertFalse((self.root / "compiler-called").exists())
            self.assertFalse((self.root / "exports").exists())


if __name__ == "__main__":
    unittest.main()
