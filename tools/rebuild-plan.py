#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Phosphor Works Team
# SPDX-License-Identifier: GPL-3.0-or-later
"""Decide which packages of graph.yml need a rebuild.

  rebuild-plan.py plan --graph graph.yml --current DIR [--baseline PKG=FILE]... [--state FILE]
  rebuild-plan.py channels --graph graph.yml
  rebuild-plan.py json --graph graph.yml
  rebuild-plan.py check-libraries --graph graph.yml PKG=PINFILE...

plan reads the versions that each channel ships today (DIR/<channel>.json, as
{"kwin": "6.7.4", "qt": "6.10.1"}, which the probe jobs of rebuild-watch.yml
write; a channel without a file could not be read) and compares them with the
versions that each package was built against:

- A package with "release" in graph.yml: the baseline asset of its latest
  release (--baseline PKG=FILE), {"kwin": {channel: version}, "qt": {...}}.
- A package with "build": what the previous run of the watch saw (--state
  FILE, {channel: {trigger: version}}). Its recipes are built from the
  default branch of its app, so the last probe stands for its last build.

Only the triggers that a package names count. It prints the plan as JSON:
{"packages": {PKG: {"action": "rebuild" | "build" | "none", "moved": [...],
"notes": [...]}}, "unreadable": [...], "state": {...}}. "rebuild" is a package
with releases, whose latest version the watch publishes again as the next
package revision. "build" is a package with no
release, whose recipes the watch builds. "builds" lists the build workflows to
start, each one time: {"workflow": FILE, "input": NAME or null, "packages":
[...]}. A workflow that builds several packages names in graph.yml the input
that takes the list of the packages to build. "state" is the state for the next
run: the versions read now, and the previous ones for a channel that could
not be read.

channels prints the channels of graph.yml as a JSON matrix for the probe job.
Each entry has the image of the channel and "probe", a bash script that
refreshes the package index and prints one line "TRIGGER<tab>VERSION" for each
trigger.

json prints graph.yml as JSON, for the jobs that read it with jq.

check-libraries reads the pin file of each app and fails when the libraries
of its package in graph.yml are not the phosphor-works archives that it pins.
"""

import argparse
import json
import re
import shlex
import sys
from pathlib import Path

import yaml

# A pin of a phosphor-works repository names its archive under the address of
# the repositories, ${PHOSPHOR_FORGE}. Test-only pins (*_TEST_DEPS) are not
# built by distro recipes (BUILD_TESTING=OFF) and are excluded.
PIN_URL = re.compile(r'set\(\w+?_DEP_([\w.-]+)_URL\s+"\$\{PHOSPHOR_FORGE\}/[^"]+"\)')
TEST_DEPS = re.compile(r'^set\([A-Z][A-Z0-9_]*_TEST_DEPS\b([^)]*)\)', re.M)


def load_graph(path):
    graph = yaml.safe_load(Path(path).read_text())
    problems = []
    triggers = graph.get('triggers') or {}
    for name, trigger in triggers.items():
        if trigger.get('compare') not in ('full', 'minor'):
            problems.append(f'trigger {name}: compare must be full or minor')
    for name, channel in (graph.get('channels') or {}).items():
        for trigger in channel.get('query') or {}:
            if trigger not in triggers:
                problems.append(f'channel {name}: queries {trigger}, which is no trigger')
        for trigger in triggers:
            if trigger not in (channel.get('query') or {}):
                problems.append(f'channel {name}: has no query for {trigger}')
    for name, package in (graph.get('packages') or {}).items():
        for trigger in package.get('triggers') or []:
            if trigger not in triggers:
                problems.append(f'package {name}: depends on {trigger}, which is no trigger')
        if ('release' in package) == ('build' in package):
            problems.append(f'package {name}: needs exactly one of release and build')
    inputs = {}
    for name, package in (graph.get('packages') or {}).items():
        build = package.get('build')
        if build:
            inputs.setdefault(build['workflow'], []).append(build.get('input'))
    for workflow, names in inputs.items():
        if len(set(names)) > 1 or (len(names) > 1 and names[0] is None):
            problems.append(f'workflow {workflow}: builds several packages, so each of them must name the same input')
    if problems:
        raise SystemExit('graph.yml: ' + '\n'.join(problems))
    return graph


def normalize(raw):
    """A distribution version as upstream's dotted version: no epoch, no packaging revision or suffix."""
    version = re.sub(r'^[0-9]+:', '', raw.strip())
    version = re.split(r'[-+~]', version, maxsplit=1)[0]
    if not re.fullmatch(r'[0-9]+(\.[0-9]+)+', version):
        return None
    return version


def same(compare, built, current):
    parts = 2 if compare == 'minor' else None
    return built.split('.')[:parts] == current.split('.')[:parts]


def plan(graph, current, baselines, state):
    """The plan for every package. @p current maps each channel that could be read to {trigger: version}."""
    channels = list(graph['channels'])
    result = {'packages': {}, 'unreadable': [c for c in channels if c not in current]}
    for name, package in graph['packages'].items():
        moved, notes = [], []
        released = 'release' in package
        if released:
            built_of = baselines.get(name)
            if built_of is None:
                notes.append('no baseline of the latest release, so nothing was compared')
                built_of = {}
        else:
            built_of = {}
            for channel, versions in (state or {}).items():
                for trigger, version in versions.items():
                    built_of.setdefault(trigger, {})[channel] = version
            if not state:
                notes.append('no earlier run of the watch, so nothing was compared')
        for trigger in package.get('triggers') or []:
            compare = graph['triggers'][trigger]['compare']
            built_by_channel = built_of.get(trigger, None if released else {})
            if built_by_channel is None:
                if name in baselines:
                    notes.append(f'the baseline records no {trigger} version, so {trigger} was not compared')
                continue
            for channel in channels:
                if channel not in current:
                    continue
                now = current[channel].get(trigger)
                built = built_by_channel.get(channel)
                if built is None:
                    if released:
                        # A channel that the release did not record reads as moved, so the
                        # rebuild records it.
                        moved.append({'channel': channel, 'trigger': trigger, 'built': None, 'current': now})
                    elif state:
                        notes.append(f'no earlier {trigger} version for {channel}, so it was not compared')
                    continue
                if now is None or not same(compare, built, now):
                    moved.append({'channel': channel, 'trigger': trigger, 'built': built, 'current': now})
        action = 'none'
        if moved:
            action = 'rebuild' if released else 'build'
        result['packages'][name] = {'action': action, 'moved': moved, 'notes': notes}
    builds = {}
    for name, package in graph['packages'].items():
        if result['packages'][name]['action'] == 'build':
            build = package['build']
            entry = {'workflow': build['workflow'], 'input': build.get('input'), 'packages': []}
            builds.setdefault(build['workflow'], entry)['packages'].append(name)
    result['builds'] = list(builds.values())
    next_state = {c: dict(v) for c, v in (state or {}).items() if c in channels}
    next_state.update({c: dict(v) for c, v in current.items()})
    result['state'] = next_state
    return result


def read_current(directory, graph):
    current = {}
    for channel in graph['channels']:
        path = Path(directory) / f'{channel}.json'
        if not path.is_file():
            continue
        raw = json.loads(path.read_text())
        versions = {}
        for trigger in graph['triggers']:
            version = normalize(str(raw.get(trigger, '')))
            if version is None:
                break
            versions[trigger] = version
        else:
            current[channel] = versions
    return current


def read_baseline(path):
    data = json.loads(Path(path).read_text())
    return {trigger: versions for trigger, versions in data.items() if isinstance(versions, dict)}


def probe_script(channel):
    """The bash script that prints the version of each trigger in @p channel, one "TRIGGER<tab>VERSION" line each.
    It fails when a query fails or prints nothing. Run it with bash -euo pipefail."""
    lines = [channel.get('refresh') or 'true']
    for trigger, query in channel['query'].items():
        lines.append(f'version="$({query} | tail -n 1)"')
        lines.append('[[ -n "$version" ]]')
        lines.append(f"printf '%s\\t%s\\n' {shlex.quote(trigger)} \"$version\"")
    return '\n'.join(lines) + '\n'


def channel_matrix(graph):
    return {'include': [{'channel': name, 'image': spec['image'], 'probe': probe_script(spec)}
                        for name, spec in graph['channels'].items()]}


def libraries_of(pin_text):
    test_deps = {name for names in TEST_DEPS.findall(pin_text) for name in names.split()}
    return sorted(set(PIN_URL.findall(pin_text)) - test_deps)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest='command', required=True)
    p = sub.add_parser('plan')
    p.add_argument('--graph', required=True)
    p.add_argument('--current', required=True)
    p.add_argument('--baseline', action='append', default=[], metavar='PKG=FILE')
    p.add_argument('--state')
    c = sub.add_parser('channels')
    c.add_argument('--graph', required=True)
    j = sub.add_parser('json')
    j.add_argument('--graph', required=True)
    k = sub.add_parser('check-libraries')
    k.add_argument('--graph', required=True)
    k.add_argument('pins', nargs='+', metavar='PKG=PINFILE')
    args = parser.parse_args(argv)
    graph = load_graph(args.graph)

    if args.command == 'channels':
        print(json.dumps(channel_matrix(graph)))
        return 0

    if args.command == 'json':
        print(json.dumps(graph))
        return 0

    if args.command == 'check-libraries':
        problems = []
        for item in args.pins:
            name, _, path = item.partition('=')
            if name not in graph['packages']:
                problems.append(f'{name}: no package of graph.yml')
                continue
            want = libraries_of(Path(path).read_text())
            have = sorted(graph['packages'][name].get('libraries') or [])
            if want != have:
                problems.append(f'{name}: graph.yml names the libraries {have}, and its app pins {want}')
        for problem in problems:
            print(problem, file=sys.stderr)
        return 1 if problems else 0

    baselines = {}
    for item in args.baseline:
        name, _, path = item.partition('=')
        if Path(path).is_file():
            baselines[name] = read_baseline(path)
    state = json.loads(Path(args.state).read_text()) if args.state and Path(args.state).is_file() else None
    print(json.dumps(plan(graph, read_current(args.current, graph), baselines, state), indent=2, sort_keys=True))
    return 0


if __name__ == '__main__':
    sys.exit(main())
