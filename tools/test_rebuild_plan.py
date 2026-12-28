#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Phosphor Works Team
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tests of tools/rebuild-plan.py, against the real graph.yml.

  python3 -I tools/test_rebuild_plan.py
"""

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
GRAPH = HERE.parent / 'graph.yml'
spec = importlib.util.spec_from_file_location('rebuild_plan', HERE / 'rebuild-plan.py')
rp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rp)

GRAPH_DATA = rp.load_graph(GRAPH)
CHANNELS = list(GRAPH_DATA['channels'])
KWIN, QT = '6.7.4', '6.10.1'


def everywhere(kwin=KWIN, qt=QT):
    return {c: {'kwin': kwin, 'qt': qt} for c in CHANNELS}


def baseline(kwin=KWIN, qt=QT):
    return {'kwin': {c: kwin for c in CHANNELS}, 'qt': {c: qt for c in CHANNELS}}


def actions(result):
    return {name: p['action'] for name, p in result['packages'].items()}


class PlanTest(unittest.TestCase):
    def run_plan(self, current, baselines=None, state=None):
        return rp.plan(GRAPH_DATA, current, {'plasmazones': baseline()} if baselines is None else baselines,
                       everywhere() if state is None else state)

    def test_nothing_moved(self):
        self.assertEqual(set(actions(self.run_plan(everywhere())).values()), {'none'})

    def test_kwin_release_rebuilds_its_dependents_and_nothing_else(self):
        current = everywhere()
        current['arch']['kwin'] = '6.7.5'
        result = self.run_plan(current)
        self.assertEqual(actions(result),
                         {'plasmazones': 'rebuild', 'lambent': 'none', 'afterglow': 'none', 'phosphor': 'none',
                          'mullion': 'none', 'lanthorn': 'none', 'facet': 'none'})
        self.assertEqual(result['packages']['plasmazones']['moved'],
                         [{'channel': 'arch', 'trigger': 'kwin', 'built': KWIN, 'current': '6.7.5'}])

    def test_qt_minor_release_rebuilds_every_package_that_uses_qt(self):
        current = everywhere()
        current['fedora-45']['qt'] = '6.11.0'
        self.assertEqual(actions(self.run_plan(current)),
                         {'plasmazones': 'rebuild', 'lambent': 'build', 'afterglow': 'build', 'phosphor': 'build',
                          'mullion': 'build', 'lanthorn': 'build', 'facet': 'build'})

    def test_qt_patch_release_is_no_rebuild(self):
        current = everywhere(qt='6.10.2')
        self.assertEqual(set(actions(self.run_plan(current)).values()), {'none'})

    def test_kwin_patch_release_is_a_rebuild(self):
        self.assertEqual(actions(self.run_plan(everywhere(kwin='6.7.4.1')))['plasmazones'], 'rebuild')

    def test_unreadable_channel_is_not_counted(self):
        current = everywhere()
        del current['debian-unstable']
        result = self.run_plan(current, baselines={'plasmazones': baseline(kwin='6.7.0')} | {})
        self.assertEqual(result['unreadable'], ['debian-unstable'])
        self.assertNotIn('debian-unstable', {m['channel'] for m in result['packages']['plasmazones']['moved']})

    def test_unreadable_channel_keeps_its_state(self):
        state = everywhere(qt='6.9.0')
        current = everywhere()
        del current['arch']
        result = self.run_plan(current, state=state)
        self.assertEqual(result['state']['arch'], {'kwin': KWIN, 'qt': '6.9.0'})
        self.assertEqual(result['state']['fedora-44'], {'kwin': KWIN, 'qt': QT})

    def test_release_without_qt_baseline_compares_kwin_only(self):
        old = {'plasmazones': {'kwin': baseline()['kwin']}}
        result = self.run_plan(everywhere(qt='6.11.0'), baselines=old)
        self.assertEqual(result['packages']['plasmazones']['action'], 'none')
        self.assertTrue(any('qt' in n for n in result['packages']['plasmazones']['notes']))

    def test_release_without_baseline_is_no_rebuild(self):
        result = self.run_plan(everywhere(kwin='6.8.0'), baselines={})
        self.assertEqual(result['packages']['plasmazones']['action'], 'none')

    def test_channel_missing_from_baseline_reads_as_moved(self):
        b = baseline()
        del b['kwin']['fedora-45']
        result = self.run_plan(everywhere(), baselines={'plasmazones': b})
        self.assertEqual([(m['channel'], m['trigger']) for m in result['packages']['plasmazones']['moved']],
                         [('fedora-45', 'kwin')])

    def test_first_run_without_state_builds_nothing(self):
        result = self.run_plan(everywhere(qt='6.11.0'), state={})
        self.assertEqual(actions(result)['lambent'], 'none')
        self.assertEqual(result['state'], everywhere(qt='6.11.0'))


class NormalizeTest(unittest.TestCase):
    def test_distribution_versions(self):
        cases = {
            '6.7.4-1': '6.7.4',              # Arch
            '1:6.7.4-2': '6.7.4',            # an epoch
            '6.10.1+dfsg-3': '6.10.1',       # Debian
            '6.10.1~rc1-1': '6.10.1',        # Debian pre-release
            '6.7.4': '6.7.4',                # Fedora, openSUSE
            'garbage': None,
            '': None,
        }
        for raw, want in cases.items():
            self.assertEqual(rp.normalize(raw), want, raw)

    def test_read_current_drops_unreadable_channel(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / 'arch.json').write_text(json.dumps({'kwin': '6.7.4-1', 'qt': '6.10.1-2'}))
            (Path(d) / 'fedora-44.json').write_text(json.dumps({'kwin': '6.7.4', 'qt': ''}))
            self.assertEqual(rp.read_current(d, GRAPH_DATA), {'arch': {'kwin': '6.7.4', 'qt': '6.10.1'}})


class GraphTest(unittest.TestCase):
    def test_libraries_of_a_pin_file(self):
        pins = '\n'.join([
            'set(APP_DEP_phosphor-libs_URL "${PHOSPHOR_FORGE}/phosphor-libs/archive/abc.tar.gz")',
            'set(APP_DEP_branding_URL "${PHOSPHOR_FORGE}/branding/releases/download/v0.3.1/x.tar.gz")',
            'set(APP_DEP_zlib-ng_URL "https://github.com/zlib-ng/zlib-ng/archive/refs/tags/2.3.3.tar.gz")',
        ])
        self.assertEqual(rp.libraries_of(pins), ['branding', 'phosphor-libs'])

    def test_bad_graph_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'graph.yml'
            path.write_text('channels: {}\ntriggers: {qt: {compare: minor}}\n'
                            'packages: {app: {triggers: [glibc], build: {workflow: x.yml}}}\n')
            with self.assertRaises(SystemExit):
                rp.load_graph(path)

    def test_channels_matrix_names_every_channel(self):
        self.assertEqual([c['channel'] for c in rp.channel_matrix(GRAPH_DATA)['include']], CHANNELS)


class ProbeTest(unittest.TestCase):
    def probe(self, query):
        script = rp.probe_script({'refresh': 'true', 'query': query})
        return subprocess.run(['bash', '-euo', 'pipefail', '-c', script], capture_output=True, text=True)

    def test_prints_one_line_for_each_trigger(self):
        out = self.probe({'kwin': "printf 'Version : 6.7.4-1\\n' | sed -n 's/^Version *: *//p'",
                          'qt': "printf '%s\\n' 6.10.0 6.10.1 | sort -V"})
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(out.stdout, 'kwin\t6.7.4-1\nqt\t6.10.1\n')

    def test_fails_when_a_query_fails(self):
        self.assertNotEqual(self.probe({'kwin': 'echo 6.7.4', 'qt': 'false'}).returncode, 0)

    def test_fails_when_a_query_prints_nothing(self):
        self.assertNotEqual(self.probe({'kwin': 'echo 6.7.4', 'qt': 'true'}).returncode, 0)


if __name__ == '__main__':
    sys.exit(unittest.main())
