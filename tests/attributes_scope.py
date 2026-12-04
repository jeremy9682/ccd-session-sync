#!/usr/bin/env python3
"""Check that plugin attributes and Claude metadata do not block index sync."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

SAFETY = Path(__file__).resolve().parents[1] / 'bin/ccd-safety.py'
ACCOUNT = '11111111-1111-1111-1111-111111111111'
ORG = '22222222-2222-2222-2222-222222222222'

class GuardScopeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='ccd-guard-')
        self.addCleanup(self.tmp.cleanup)
        base = Path(self.tmp.name).resolve()
        self.gd, self.wt = base/'registry', base/'Claude'
        subprocess.run(['git', 'init', '--bare', str(self.gd)], check=True, capture_output=True)
        subprocess.run(['git', '--git-dir='+str(self.gd), 'config', 'core.bare', 'false'],
                       check=True, capture_output=True)
        self.sessions = self.wt/'claude-code-sessions'/ACCOUNT/ORG
        self.payloads = self.wt/'local-agent-mode-sessions'/ACCOUNT/ORG
        self.sessions.mkdir(parents=True)
        self.payloads.mkdir(parents=True)
        (self.wt/'cowork-enabled-cli-ops.json').write_text(json.dumps({'ownerAccountId': ACCOUNT}))
        (self.sessions/'local_example.json').write_text(json.dumps({'cliSessionId': 'example'}))

    def guard(self):
        return subprocess.run(['python3', '-I', str(SAFETY), str(self.gd), str(self.wt),
                               'preinstall'], text=True, capture_output=True)

    def test_nested_plugin_attributes_are_ignored(self):
        plugin = self.payloads/'rpm'/'plugin_example'
        plugin.mkdir(parents=True)
        (plugin/'.gitattributes').write_text('*.json text eol=lf\n')
        result = self.guard()
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_index_ancestor_attributes_are_rejected(self):
        for parent in (self.wt, self.wt/'claude-code-sessions',
                       self.sessions.parent, self.sessions, self.payloads):
            with self.subTest(parent=parent):
                attributes = parent/'.gitattributes'
                attributes.write_text('*.json filter=example\n')
                result = self.guard()
                self.assertNotEqual(result.returncode, 0)
                self.assertIn('custom Git attributes', result.stderr)
                attributes.unlink()

    def test_auxiliary_metadata_is_ignored_but_unknown_files_are_not(self):
        (self.sessions/'account-plugins-sent.json').write_text('[]')
        result = self.guard()
        self.assertEqual(result.returncode, 0, result.stderr)
        (self.sessions/'unexpected.json').write_text('{}')
        result = self.guard()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('unsupported file in staged session tree', result.stderr)

if __name__ == '__main__':
    unittest.main()
