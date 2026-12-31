#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Phosphor Works Team
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tests of tools/watch-state.py, with a gh of their own and the real rebuild-watch.yml.

  python3 -I tools/test_watch_state.py

They use no network and start no workflow.
"""

import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

import yaml

sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
WORKFLOW = HERE.parent / '.github' / 'workflows' / 'rebuild-watch.yml'
REPO = 'phosphorworks/packaging'
PATH = '.github/workflows/rebuild-watch.yml'
STATE = {'arch': {'kwin': '6.8.4', 'qt': '6.12.1', 'qt-exact': '6.12.1'}}

spec = importlib.util.spec_from_file_location('rebuild_plan', HERE / 'rebuild-plan.py')
rp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rp)

# Answers "gh api [--paginate] PATH [--jq FILTER]" from the files in the folder FAKE_GH. A list comes in pages of two.
# It knows only the filter that the tool uses, so another one fails here.
FAKE_GH = '''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
root = Path(os.environ['FAKE_GH'])
args = sys.argv[1:]
if args[:1] != ['api']:
    sys.exit(f'unexpected: {args}')
args = args[1:]
pages = '--paginate' in args
if pages:
    args.remove('--paginate')
jq = None
if '--jq' in args:
    at = args.index('--jq')
    jq = args[at + 1]
    del args[at:at + 2]
if len(args) != 1:
    sys.exit(f'unexpected: {args}')
with (root / 'calls').open('a') as calls:
    calls.write(args[0] + '\\n')
path, _, query = args[0].partition('?')
prefix = 'repos/phosphorworks/packaging/actions/'
if not path.startswith(prefix):
    sys.exit(f'unexpected: {path}')
path = path[len(prefix):]
if path == 'artifacts':
    if (root / 'list-fails').exists():
        print('gh: Server Error (HTTP 502)', file=sys.stderr)
        sys.exit(1)
    if jq != '.artifacts[]' or 'name=rebuild-watch-state' not in query.split('&'):
        sys.exit(f'unexpected: {jq} {query}')
    found = json.loads((root / 'artifacts.json').read_text())
    for artifact in found if pages else found[:2]:
        print(json.dumps(artifact))
elif path.startswith('runs/'):
    print((root / f'run-{path[5:]}.json').read_text())
elif path.startswith('artifacts/') and path.endswith('/zip'):
    file = root / f'{path[10:-4]}.zip'
    if not file.exists():
        print('gh: Not Found (HTTP 404)', file=sys.stderr)
        sys.exit(1)
    sys.stdout.buffer.write(file.read_bytes())
else:
    sys.exit(f'unexpected: {path}')
'''


def zipped(text, name='state.json'):
    data = io.BytesIO()
    with zipfile.ZipFile(data, 'w') as archive:
        archive.writestr(name, text)
    return data.getvalue()


class WatchStateTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        gh = self.root / 'bin' / 'gh'
        gh.parent.mkdir()
        gh.write_text(FAKE_GH)
        gh.chmod(0o755)
        self.artifacts = []
        self.out = self.root / 'state.json'

    def saved(self, number, created, content=None, *, expired=False, repository=1, head_repository=1, branch='main',
              path=PATH, event='schedule', conclusion='success'):
        """An artifact of run @p number with the id number + 1000."""
        self.artifacts.append({'id': number + 1000, 'name': 'rebuild-watch-state', 'created_at': created,
                               'expired': expired,
                               'workflow_run': {'id': number, 'repository_id': repository,
                                                'head_repository_id': head_repository, 'head_branch': branch}})
        (self.root / f'run-{number}.json').write_text(json.dumps(
            {'id': number, 'path': path, 'event': event, 'conclusion': conclusion, 'head_branch': branch}))
        data = zipped(json.dumps(STATE)) if content is None else content
        (self.root / f'{number + 1000}.zip').write_bytes(data)

    def restore(self):
        (self.root / 'artifacts.json').write_text(json.dumps(self.artifacts))
        environment = {'PATH': f'{self.root / "bin"}:{os.environ["PATH"]}', 'FAKE_GH': str(self.root)}
        return subprocess.run([sys.executable, '-I', str(HERE / 'watch-state.py'), '--repo', REPO, '--workflow', PATH,
                               '--branch', 'main', '--out', str(self.out)],
                              env=environment, capture_output=True, text=True)

    def assertRestores(self, number, state=None):
        done = self.restore()
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertNotIn('::warning::', done.stdout)
        self.assertIn(f'/actions/runs/{number}', done.stdout)
        self.assertEqual(json.loads(self.out.read_text()), STATE if state is None else state)

    def assertMissing(self):
        done = self.restore()
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertIn('::warning::', done.stdout)
        self.assertFalse(self.out.exists())

    def assertFails(self, reason):
        done = self.restore()
        self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
        self.assertIn('::error::', done.stdout)
        self.assertIn(reason, done.stdout)
        self.assertFalse(self.out.exists())

    def test_reads_the_newest_state(self):
        old = {'arch': {'qt': '6.11.0'}}
        self.saved(1, '2026-12-01T00:00:00Z', zipped(json.dumps(old)))
        self.saved(3, '2026-12-03T00:00:00Z')
        self.saved(2, '2026-12-02T00:00:00Z', zipped(json.dumps(old)))
        self.assertRestores(3)

    def test_reads_the_state_of_a_run_that_failed_after_its_save(self):
        self.saved(1, '2026-12-01T00:00:00Z', zipped('{"arch": {"qt": "6.11.0"}}'))
        self.saved(2, '2026-12-02T00:00:00Z', conclusion='failure')
        self.assertRestores(2)

    def test_reads_the_state_of_a_run_that_was_started_by_hand(self):
        self.saved(1, '2026-12-01T00:00:00Z', event='workflow_dispatch')
        self.assertRestores(1)

    def test_no_state(self):
        self.assertMissing()

    def test_a_state_with_no_channel_is_missing(self):
        self.saved(1, '2026-12-01T00:00:00Z', zipped('{}'))
        self.assertMissing()

    def test_an_expired_state_is_missing(self):
        self.saved(1, '2026-09-01T00:00:00Z', expired=True)
        self.assertMissing()

    def test_trusts_only_the_runs_of_this_workflow_on_main(self):
        cases = {
            'a fork, from its branch main': {'head_repository': 2, 'event': 'pull_request'},
            'a fork that gives the name of another event': {'head_repository': 2},
            'a pull request from a branch': {'branch': 'topic', 'event': 'pull_request'},
            'a pull request from a branch with the name main': {'event': 'pull_request'},
            'a run by hand on a branch': {'branch': 'topic', 'event': 'workflow_dispatch'},
            'another workflow': {'path': '.github/workflows/app-packages.yml'},
        }
        evil = zipped('{"arch": {"qt": "1.0.0"}}')
        for number, (name, case) in enumerate(cases.items(), start=10):
            with self.subTest(name):
                self.artifacts = []
                self.saved(number, '2026-12-09T00:00:00Z', evil, **case)
                self.assertMissing()
                self.saved(1, '2026-12-01T00:00:00Z')
                self.assertRestores(1)
                self.out.unlink()

    def test_looks_at_each_page(self):
        for number in range(10, 15):
            self.saved(number, f'2026-12-{number}T00:00:00Z', head_repository=2, event='pull_request')
        self.saved(1, '2026-12-01T00:00:00Z')
        self.assertRestores(1)

    def test_a_broken_state_fails(self):
        cases = {
            'no archive': (b'no zip', 'zip'),
            'an archive with another file': (zipped('{}', 'other.json'), 'state.json'),
            'no JSON': (zipped('{"arch": '), 'JSON'),
            'a list': (zipped('[]'), 'channel'),
            'no UTF-8': (zipped(b'\xff\xfe\x00'), 'JSON'),
            'a channel with no versions': (zipped('{"arch": {}}'), 'arch'),
            'a channel that is a text': (zipped('{"arch": "6.12.1"}'), 'arch'),
            'a version that is a number': (zipped('{"arch": {"qt": 6.12}}'), 'arch'),
            'a version that is empty': (zipped('{"arch": {"qt": ""}}'), 'arch'),
        }
        for number, (name, (content, reason)) in enumerate(cases.items(), start=10):
            with self.subTest(name):
                self.artifacts = []
                self.saved(1, '2026-12-01T00:00:00Z')
                self.saved(number, '2026-12-02T00:00:00Z', content)
                self.assertFails(reason)
                self.assertIn(f'/actions/runs/{number}', self.restore().stdout)

    def test_a_question_that_fails_is_not_a_missing_state(self):
        (self.root / 'list-fails').touch()
        self.assertFails('HTTP 502')

    def test_a_download_that_fails_is_not_a_missing_state(self):
        self.saved(1, '2026-12-01T00:00:00Z')
        (self.root / '1001.zip').unlink()
        self.assertFails('HTTP 404')

    def test_the_state_of_a_plan_comes_back(self):
        graph = rp.load_graph(HERE.parent / 'graph.yml')
        seen = {channel: {trigger: '6.12.1' for trigger in graph['triggers']} for channel in graph['channels']}
        first = rp.plan(graph, seen, {}, None)
        self.saved(1, '2026-12-01T00:00:00Z', zipped(json.dumps(first['state'])))
        self.assertRestores(1, first['state'])
        moved = {channel: {trigger: '6.12.2' for trigger in graph['triggers']} for channel in graph['channels']}
        second = rp.plan(graph, moved, {}, json.loads(self.out.read_text()))
        self.assertEqual(second['packages']['lambent']['action'], 'build')


class WorkflowTest(unittest.TestCase):
    """The save step of the workflow must write what the tool reads."""

    def setUp(self):
        self.job = yaml.safe_load(WORKFLOW.read_text())['jobs']['decide']

    def step(self, name):
        return next(s for s in self.job['steps'] if s.get('name') == name)

    def test_save(self):
        save = self.step('Save what this run saw')
        self.assertTrue(save['uses'].startswith('actions/upload-artifact@'))
        self.assertEqual(save['with'], {'name': 'rebuild-watch-state', 'path': 'state.json', 'if-no-files-found': 'error',
                                        'overwrite': True, 'retention-days': 90})
        self.assertEqual(save['if'], "env.ACT == 'true' && !inputs.publish")

    def test_restore(self):
        run = ' '.join(self.step('Restore what the previous run saw')['run'].split())
        self.assertIn(f'--workflow {PATH} --branch main --out state.json', run)

    def test_save_comes_after_the_builds_started(self):
        names = [s.get('name') for s in self.job['steps']]
        build = names.index('Build the packages that have no release')
        self.assertEqual(names[build + 1:build + 4], ['Keep what this run saw', 'Save what this run saw',
                                                      'Publish the revision rebuilds'])

    def test_nothing_uses_the_cache(self):
        self.assertFalse([s for s in self.job['steps'] if 'actions/cache' in s.get('uses', '')])


if __name__ == '__main__':
    unittest.main()
