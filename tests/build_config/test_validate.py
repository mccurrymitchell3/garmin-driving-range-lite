"""Mutation fixtures exercise failures without changing the working project."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from tests.build_config.validate import Invalid, ROOT, validate


class ContractTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / 'project with spaces'
        shutil.copytree(ROOT, self.root, ignore=shutil.ignore_patterns(
            '.git', '__pycache__', 'exports', 'bin', 'img', '*.iq', 'developer_key'))

    def change(self, file, old, new):
        path = self.root / file
        text = path.read_text()
        self.assertIn(old, text)
        path.write_text(text.replace(old, new))

    def append(self, file, text):
        path = self.root / file
        path.write_text(path.read_text() + text)

    def bad(self, message):
        with self.assertRaisesRegex((Invalid, ValueError), message):
            validate(self.root)

    def test_unterminated_comment(self):
        self.append('source/RangeApp.mc', '\n/* unfinished')
        self.bad('Unterminated source comment')

    def test_unsupported_build_annotation(self):
        self.append('source/RangeApp.mc', '\n(:debug) function onlyDebug() {}')
        self.bad('Unsupported SDK build-mode')

    def test_production_constructor_alias_leak(self):
        self.append('source/RangeApp.mc', '\nusing Toybox.SensorLogging.SensorLogger as Hidden; function leak() { var x = new Hidden({}); }')
        self.bad('Production diagnostic')

    def test_symbol_logging_leak(self):
        self.append('source/RangeApp.mc', '\nfunction leak() { var logger = method(:println); }')
        self.bad('Production logging')

    def test_base_inheritance_rejected(self):
        self.change('source/RangeDiagnostics.mc', 'class RangeDiagnosticsBase {',
                    'class RangeDiagnosticsBase extends Other {')
        self.bad('must not inherit')

    def test_production_inheritance_rejected(self):
        self.change('source/RangeDiagnostics.mc', 'class RangeProductionDiagnostics extends RangeDiagnosticsBase',
                    'class RangeProductionDiagnostics extends Other')
        self.bad('inherit the no-op')

    def test_base_state_initializer_rejected(self):
        self.change('source/RangeDiagnostics.mc', 'class RangeDiagnosticsBase {',
                    'class RangeDiagnosticsBase { var injected = other();')
        self.bad('initialize state')

    def test_current_builds_pass(self):
        validate(self.root)

    def test_swapped_ids(self):
        contract = validate(self.root)['variants']
        for a, b in [('prod', 'beta'), ('beta', 'prod')]:
            self.change(contract[a]['manifest'], contract[a]['application_id'], contract[b]['application_id'])
        self.bad('application ID')

    def test_same_ids(self):
        c = validate(self.root)['variants']
        self.change('manifest-beta.xml', c['beta']['application_id'], c['prod']['application_id'])
        self.bad('application ID')

    def test_contract_ids_must_differ(self):
        p = self.root / 'tests/build_config/contract.json'
        c = json.loads(p.read_text())
        c['variants']['beta']['application_id'] = c['variants']['prod']['application_id']
        p.write_text(json.dumps(c))
        self.bad('distinct')

    def test_production_permission_leak(self):
        self.change('manifest.xml', '<iq:permissions>', '<iq:permissions><iq:uses-permission id="SensorLogging"/>')
        self.bad('permissions')

    def test_beta_permission_missing(self):
        self.change('manifest-beta.xml', '<iq:uses-permission id="SensorLogging"/>', '')
        self.bad('permissions')

    def test_unknown_permission_requires_review(self):
        self.change('manifest.xml', '<iq:permissions>', '<iq:permissions><iq:uses-permission id="Communications"/>')
        self.bad('permissions')

    def test_manifest_swap(self):
        self.change('monkey.jungle', 'manifest.xml', 'manifest-beta.xml')
        self.bad('unexpected manifest')

    def test_wrong_exclusion(self):
        self.change('monkey.jungle', '= beta', '= production')
        self.bad('exclusions')

    def test_duplicate_jungle_key(self):
        self.append('monkey.jungle', '\nproject.manifest=manifest.xml\n')
        self.bad('Duplicate Jungle')

    def test_device_override(self):
        self.append('monkey.jungle', '\nfr265.excludeAnnotations=production\n')
        self.bad('override')

    def test_source_path_override(self):
        self.append('monkey.jungle', '\nbase.sourcePath=other\n')
        self.bad('override')

    def test_variable_reference(self):
        self.change('monkey.jungle', 'manifest.xml', '$(other.manifest)')
        self.bad('Unsupported Jungle')

    def test_multiple_jungles(self):
        self.change('build.sh', '-f monkey.jungle', '-f monkey.jungle;monkey-beta.jungle')
        self.bad('compiler Jungle')

    def test_wrong_build_selection(self):
        self.change('build-beta.sh', '-f monkey-beta.jungle', '-f monkey.jungle')
        self.bad('compiler Jungle')

    def test_missing_annotation(self):
        self.change('source/RangeDiagnostics.mc', '(:beta)', '')
        self.bad('Production diagnostic|exactly one')

    def test_wrong_factory(self):
        self.change('source/RangeDiagnostics.mc', 'return new RangeProductionDiagnostics();', 'return new RangeBetaDiagnostics();')
        self.bad('factory')

    def test_noop_beta(self):
        self.change('source/RangeDiagnostics.mc', 'new SensorLogging.SensorLogger(', 'new OtherLogger(')
        self.bad('Beta instrumentation')

    def test_missing_beta_fit(self):
        self.change('source/RangeDiagnostics.mc', 'session.createField(', 'session.otherField(')
        self.bad('Beta instrumentation')

    def test_missing_beta_write(self):
        self.change('source/RangeDiagnostics.mc', '_lastSwingTimestampField.setData(', '_lastSwingTimestampField.other(')
        self.bad('Beta instrumentation')

    def test_missing_beta_console(self):
        self.change('source/RangeDiagnostics.mc', 'System.println(', 'System.other(')
        self.bad('Beta instrumentation')

    def test_disconnected_hook(self):
        self.change('source/RangeView.mc', '_diagnostics.logSample(', '_diagnostics.other(')
        self.bad('Missing shared diagnostic hook')

    def test_production_console_leak(self):
        self.append('source/RangeApp.mc', '\nfunction debugLeak() { Toybox.System.println("leak"); }\n')
        self.bad('Production logging')

    def test_production_sensor_alias_leak(self):
        self.append('source/RangeApp.mc', '\nusing Toybox.SensorLogging as SL; function leak() { var x = new SL.SensorLogger({}); }\n')
        self.bad('Production diagnostic')

    def test_production_noop_modified(self):
        self.change('source/RangeDiagnostics.mc', 'class RangeProductionDiagnostics extends RangeDiagnosticsBase {',
                    'class RangeProductionDiagnostics extends RangeDiagnosticsBase { function logSample() { foo(); }')
        self.bad('no-op subclass')

    def test_base_instrumentation(self):
        self.change('source/RangeDiagnostics.mc', 'function createFitFields(session) as Void {}',
                    'function createFitFields(session) as Void { foo(); }')
        self.bad('Base diagnostics')

    def test_unknown_production_fit(self):
        self.append('source/RangeApp.mc', '\nfunction leak(s) { s.createField("new diagnostic", 44, 0, {}); }\n')
        self.bad('unclassified')

    def test_duplicate_production_fit(self):
        self.append('source/RangeApp.mc', '\nfunction leak(s) { s.createField("replacement diagnostic", 0, 0, {}); }\n')
        self.bad('duplicate FIT')

    def test_unresolved_fit_id(self):
        self.change('source/RangeView.mc', '"Swing Count", FIT_FIELD_SWING_COUNT_RECORD,', '"Swing Count", computeId(),')
        self.bad('Unsupported FIT')

    def test_normal_fit_missing(self):
        self.change('source/RangeView.mc', 'FIT_FIELD_SWING_COUNT_SESSION = 1', 'FIT_FIELD_SWING_COUNT_SESSION = 5')
        self.bad('normal activity FIT')

    def test_normal_recording_missing(self):
        self.change('source/RangeView.mc', 'ActivityRecording.createSession(', 'ActivityRecording.other(')
        self.bad('activity recording')

    def test_shared_fit_resource_leak(self):
        self.change('resources/fitfields.xml', '<fitContributions>', '<fitContributions><fitField id="2"/>')
        self.bad('shared FIT')

    def test_implicit_device_override(self):
        (self.root / 'resources-fr265').mkdir()
        self.bad('implicit device')

    def test_device_divergence(self):
        self.change('manifest.xml', '<iq:product id="fr265"/>', '')
        self.bad('device lists differ')

    def test_matching_device_addition(self):
        for name in ['manifest.xml', 'manifest-beta.xml']:
            self.change(name, '<iq:products>', '<iq:products><iq:product id="future-device"/>')
        validate(self.root)

    def test_threshold_changes_allowed(self):
        self.change('source/RangeView.mc', '2500.0', '1234.0')
        validate(self.root)

    def test_isolated_new_beta_diagnostics_allowed(self):
        self.append('source/RangeDiagnostics.mc', '''
(:beta)
class FutureDiagnostics {
  function extra(s) { System.println("new"); s.createField("new diagnostic", 50, 0, {}); }
}
''')
        validate(self.root)

    def test_comments_strings_and_whitespace(self):
        self.append('source/RangeApp.mc', '\n// System.println("fake"); (:beta) {\n/* SensorLogging { */\nfunction label() { return "System.println( \\"quoted\\" { SensorLogger"; }\n')
        self.change('source/RangeDiagnostics.mc', '(:beta)', '( : beta ) /* comment */')
        self.append('monkey.jungle', '\n# fr265.excludeAnnotations=production\n')
        validate(self.root)

    def test_malformed_source(self):
        self.append('source/RangeApp.mc', '\nfunction broken() {')
        self.bad('Unclosed')

    def test_cli_from_other_directory(self):
        p = subprocess.run([sys.executable, str(self.root / 'tests/build_config/validate.py')],
                           cwd=self.temp.name, capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn('passed', p.stdout)

    def test_cli_missing_manifest_is_clean_failure(self):
        (self.root / 'manifest.xml').unlink()
        p = subprocess.run([sys.executable, '-m', 'tests.build_config.validate'],
                           cwd=self.root, capture_output=True, text=True)
        self.assertEqual(p.returncode, 1)
        self.assertIn('FAILED', p.stderr)
        self.assertNotIn('Traceback', p.stderr)

    def fake_compiler(self):
        sdk = Path(self.temp.name) / 'sdk'
        java = Path(self.temp.name) / 'java'
        (sdk / 'bin').mkdir(parents=True)
        (sdk / 'bin/monkeybrains.jar').touch()
        (java / 'bin').mkdir(parents=True)
        executable = java / 'bin/java'
        executable.write_text('''#!/bin/sh
printf '%s\\n' "$@" > "$COMPILER_LOG"
while [ "$#" -gt 0 ]; do
  if [ "$1" = -o ]; then shift; printf 'fake package' > "$1"; fi
  shift
done
''')
        executable.chmod(0o755)
        key = Path(self.temp.name) / 'fake-key'
        key.write_text('not a signing key')
        log = Path(self.temp.name) / 'compiler.log'
        env = dict(os.environ, CONNECTIQ_SDK=str(sdk), JAVA_HOME=str(java),
                   GARMIN_DEVELOPER_KEY=str(key), COMPILER_LOG=str(log))
        return env, log

    def test_export_wrappers_select_validated_jungles(self):
        env, log = self.fake_compiler()
        for script, jungle in [('export.sh', 'monkey.jungle'), ('export-beta.sh', 'monkey-beta.jungle')]:
            with self.subTest(script=script):
                p = subprocess.run(['sh', str(self.root / script)], cwd=self.temp.name,
                                   env=env, capture_output=True, text=True)
                self.assertEqual(p.returncode, 0, p.stderr)
                args = log.read_text().splitlines()
                self.assertEqual(args[args.index('-f')+1], jungle)
                self.assertIn('Export complete:', p.stdout)
        self.assertEqual(len(list((self.root / 'exports').glob('*.iq'))), 2)

    def test_invalid_export_stops_before_compiler(self):
        env, log = self.fake_compiler()
        self.change('monkey.jungle', '= beta', '= production')
        for script in ['export.sh', 'export-beta.sh']:
            p = subprocess.run(['sh', str(self.root / script)], env=env,
                               capture_output=True, text=True)
            self.assertNotEqual(p.returncode, 0)
            self.assertIn('Build contract FAILED', p.stderr)
            self.assertFalse(log.exists())
            self.assertFalse((self.root / 'exports').exists())


if __name__ == '__main__':
    unittest.main()
