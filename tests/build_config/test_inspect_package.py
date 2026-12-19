"""SDK-free package metadata tests; actual archive inspection is optional."""
import json
import unittest

from tests.build_config.inspect_package import inspect
from tests.build_config.validate import Invalid, ROOT


class PackageTests(unittest.TestCase):
    def setUp(self):
        self.contract = json.loads((ROOT / 'tests/build_config/contract.json').read_text())
        self.variant = 'prod'
        self.members = {'manifest.xml', 'device/app.prg', 'device/debug.xml'}
        self.id = self.contract['variants']['prod']['application_id'].replace('-', '')
        self.permissions = list(self.contract['variants']['prod']['permissions'])
        self.classes = ['RangeProductionDiagnostics']

    def read(self, name):
        if name == 'manifest.xml':
            permissions = ''.join(f'<iq:uses-permission id="{p}"/>' for p in self.permissions)
            return f'''<iq:manifest xmlns:iq="http://www.garmin.com/xml/connectiq">
              <iq:application id="{self.id}"><iq:permissions>{permissions}</iq:permissions>
              <iq:products><iq:product filename="device/app.prg"/></iq:products></iq:application>
              </iq:manifest>'''
        return '<debugInfo>' + ''.join(f'<dataEntry type="class" symbolId="{c}"/>'
                                      for c in self.classes) + '</debugInfo>'

    def check(self):
        return inspect('fixture.iq', self.variant, self.contract, self.read, self.members)

    def test_valid_production_metadata(self):
        self.assertEqual(self.check(), 1)

    def test_valid_beta_metadata(self):
        self.variant = 'beta'
        spec = self.contract['variants']['beta']
        self.id = spec['application_id']
        self.permissions = spec['permissions']
        self.classes = ['RangeBetaDiagnostics']
        self.assertEqual(self.check(), 1)

    def test_wrong_package_id(self):
        self.id = self.contract['variants']['beta']['application_id']
        with self.assertRaisesRegex(Invalid, 'application ID'):
            self.check()

    def test_package_permission_leak(self):
        self.permissions.append('SensorLogging')
        with self.assertRaisesRegex(Invalid, 'permissions'):
            self.check()

    def test_package_diagnostic_class_leak(self):
        self.classes.append('RangeBetaDiagnostics')
        with self.assertRaisesRegex(Invalid, 'expected only'):
            self.check()

    def test_package_missing_expected_class(self):
        self.classes = []
        with self.assertRaisesRegex(Invalid, 'expected only'):
            self.check()

    def test_package_without_debug_metadata_fails_explicitly(self):
        self.members.remove('device/debug.xml')
        with self.assertRaisesRegex(Invalid, 'cannot verify'):
            self.check()

    def test_package_missing_program(self):
        self.members.remove('device/app.prg')
        with self.assertRaisesRegex(Invalid, 'Missing compiled program'):
            self.check()
