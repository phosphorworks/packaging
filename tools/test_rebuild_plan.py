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

import yaml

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
    return {c: {'kwin': kwin, 'qt': qt, 'qt-exact': qt} for c in CHANNELS}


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
                          'mullion': 'none', 'lanthorn': 'none', 'facet': 'none',
                          'phosphor-mode-scrolling': 'none'})
        self.assertEqual(result['packages']['plasmazones']['moved'],
                         [{'channel': 'arch', 'trigger': 'kwin', 'built': KWIN, 'current': '6.7.5'}])

    def test_qt_minor_release_rebuilds_every_package_that_uses_qt(self):
        current = everywhere()
        current['fedora-45'].update({'qt': '6.11.0', 'qt-exact': '6.11.0'})
        self.assertEqual(actions(self.run_plan(current)),
                         {'plasmazones': 'rebuild', 'lambent': 'build', 'afterglow': 'build', 'phosphor': 'build',
                          'mullion': 'build', 'lanthorn': 'build', 'facet': 'build',
                          'phosphor-mode-scrolling': 'build'})

    def test_a_channel_with_no_earlier_version_is_named(self):
        state = everywhere()
        del state['arch']
        lambent = self.run_plan(everywhere(), state=state)['packages']['lambent']
        self.assertEqual(lambent['action'], 'none')
        self.assertEqual(lambent['notes'], ['no earlier qt-exact version for arch, so it was not compared'])

    def test_a_trigger_with_no_earlier_version_is_named(self):
        state = everywhere()
        for versions in state.values():
            del versions['qt-exact']
        lambent = self.run_plan(everywhere(), state=state)['packages']['lambent']
        self.assertEqual(lambent['action'], 'none')
        self.assertEqual(lambent['notes'], [f'no earlier qt-exact version for {c}, so it was not compared'
                                            for c in CHANNELS])

    def test_qt_patch_release_builds_lambent_and_nothing_else(self):
        result = self.run_plan(everywhere(qt='6.12.2'), baselines={'plasmazones': baseline(qt='6.12.1')},
                               state=everywhere(qt='6.12.1'))
        self.assertEqual(actions(result),
                         {'plasmazones': 'none', 'lambent': 'build', 'afterglow': 'none', 'phosphor': 'none',
                          'mullion': 'none', 'lanthorn': 'none', 'facet': 'none',
                          'phosphor-mode-scrolling': 'none'})
        self.assertEqual(result['packages']['lambent']['moved'],
                         [{'channel': c, 'trigger': 'qt-exact', 'built': '6.12.1', 'current': '6.12.2'}
                          for c in CHANNELS])
        self.assertEqual(result['builds'],
                         [{'workflow': 'app-packages.yml', 'input': 'apps', 'packages': ['lambent']}])

    def test_each_build_workflow_starts_once_with_its_packages(self):
        result = self.run_plan(everywhere(qt='6.11.0'))
        self.assertEqual(result['builds'],
                         [{'workflow': 'app-packages.yml', 'input': 'apps',
                           'packages': ['lambent', 'phosphor', 'mullion', 'lanthorn', 'facet',
                                        'phosphor-mode-scrolling']},
                          {'workflow': 'afterglow-release.yml', 'input': None, 'packages': ['afterglow']}])

    def test_nothing_moved_starts_no_build(self):
        self.assertEqual(self.run_plan(everywhere())['builds'], [])

    def test_state_from_before_a_trigger_builds_nothing(self):
        state = {c: {'kwin': KWIN, 'qt': QT} for c in CHANNELS}
        result = self.run_plan(everywhere(), state=state)
        self.assertEqual(set(actions(result).values()), {'none'})
        self.assertEqual(result['state'], everywhere())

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
        self.assertEqual(result['state']['arch'], {'kwin': KWIN, 'qt': '6.9.0', 'qt-exact': '6.9.0'})
        self.assertEqual(result['state']['fedora-44'], {'kwin': KWIN, 'qt': QT, 'qt-exact': QT})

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
            (Path(d) / 'arch.json').write_text(
                json.dumps({'kwin': '6.7.4-1', 'qt': '6.10.1-2', 'qt-exact': '6.10.1-2'}))
            (Path(d) / 'fedora-44.json').write_text(json.dumps({'kwin': '6.7.4', 'qt': ''}))
            self.assertEqual(rp.read_current(d, GRAPH_DATA),
                             {'arch': {'kwin': '6.7.4', 'qt': '6.10.1', 'qt-exact': '6.10.1'}})


class GraphTest(unittest.TestCase):
    def test_libraries_of_a_pin_file(self):
        pins = '\n'.join([
            'set(APP_DEP_phosphor-libs_URL "${PHOSPHOR_FORGE}/phosphor-libs/archive/abc.tar.gz")',
            'set(APP_DEP_branding_URL "${PHOSPHOR_FORGE}/branding/releases/download/v0.3.1/x.tar.gz")',
            'set(APP_DEP_zlib-ng_URL "https://github.com/zlib-ng/zlib-ng/archive/refs/tags/2.3.3.tar.gz")',
        ])
        self.assertEqual(rp.libraries_of(pins), ['branding', 'phosphor-libs'])

    def test_libraries_of_ignores_test_deps(self):
        pins = '\n'.join([
            'set(MOD_DEPS phosphor-libs phosphor-engine-libs)',
            'set(MOD_TEST_DEPS phosphor-components)',
            'set(MOD_DEP_phosphor-libs_URL "${PHOSPHOR_FORGE}/phosphor-libs/archive/abc.tar.gz")',
            'set(MOD_DEP_phosphor-engine-libs_URL "${PHOSPHOR_FORGE}/phosphor-engine-libs/archive/def.tar.gz")',
            'set(MOD_DEP_phosphor-components_URL "${PHOSPHOR_FORGE}/phosphor-components/archive/ghi.tar.gz")',
        ])
        self.assertEqual(rp.libraries_of(pins), ['phosphor-engine-libs', 'phosphor-libs'])

    def test_bad_graph_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'graph.yml'
            path.write_text('channels: {}\ntriggers: {qt: {compare: minor}}\n'
                            'packages: {app: {triggers: [glibc], build: {workflow: x.yml}}}\n')
            with self.assertRaises(SystemExit):
                rp.load_graph(path)

    def test_both_qt_triggers_read_the_same_version(self):
        for name, channel in GRAPH_DATA['channels'].items():
            self.assertEqual(channel['query']['qt'], channel['query']['qt-exact'], name)

    def test_packages_that_share_a_workflow_need_its_input(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'graph.yml'
            path.write_text('channels: {}\ntriggers: {qt: {compare: minor}}\npackages:\n'
                            '  one: {triggers: [qt], build: {workflow: x.yml}}\n'
                            '  two: {triggers: [qt], build: {workflow: x.yml}}\n')
            with self.assertRaisesRegex(SystemExit, 'must name the same input'):
                rp.load_graph(path)

    def test_build_workflows_have_the_input_that_the_graph_names(self):
        for name, package in GRAPH_DATA['packages'].items():
            build = package.get('build') or {}
            if build.get('input'):
                workflow = yaml.safe_load((GRAPH.parent / '.github/workflows' / build['workflow']).read_text())
                # YAML 1.1 reads the key "on" as true.
                self.assertIn(build['input'], workflow[True]['workflow_dispatch']['inputs'], name)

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
