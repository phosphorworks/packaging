#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Phosphor Works Team
# SPDX-License-Identifier: GPL-3.0-or-later
"""Get what the previous run of the rebuild watch saw.

  watch-state.py --repo OWNER/NAME --workflow PATH --branch BRANCH --out FILE

A run of rebuild-watch.yml that acts for the packages with no release saves the versions that it saw as the artifact
rebuild-watch-state, with the file state.json: {channel: {trigger: version}}. This tool writes the newest one to FILE.
The Actions cache is no place for it, because GitHub evicts entries when the compiler caches fill the 10 GB of the
repository.

Only a run of the workflow PATH on BRANCH counts, and never one of a pull request or of a fork: their artifacts have
the same name and are in the same list. The result of the run does not count, because a run can fail after its save.

- No such artifact: a warning, exit code 0, and no FILE. The watch then starts with the present versions. The same
  holds for a state with no channel: a run saves that when it has no earlier state and can read no channel.
- An artifact that cannot be read, or a question to GitHub that fails: an error and exit code 1. The watch must not
  start new then, because it would miss what moved.

Needs gh with a token that has actions: read.
"""

import argparse
import io
import json
import subprocess
import sys
import zipfile
import zlib
from pathlib import Path

ARTIFACT = 'rebuild-watch-state'
FILE = 'state.json'
EVENTS = ('schedule', 'workflow_dispatch')


class Failure(Exception):
    pass


def gh(*args):
    try:
        done = subprocess.run(['gh', 'api', *args], capture_output=True, timeout=300)
    except subprocess.TimeoutExpired as error:
        raise Failure(f'GitHub gave no answer for {args[-1]} in {error.timeout} s') from error
    if done.returncode != 0:
        raise Failure(f'GitHub gave no answer for {args[-1]}: {done.stderr.decode(errors="replace").strip()}')
    return done.stdout


def newest(repo, workflow, branch):
    """The newest artifact of a run that counts, or None."""
    lines = gh('--paginate', '--jq', '.artifacts[]', f'repos/{repo}/actions/artifacts?name={ARTIFACT}&per_page=100')
    found = [json.loads(line) for line in lines.splitlines()]
    for artifact in sorted(found, key=lambda a: (a['created_at'], a['id']), reverse=True):
        run = artifact['workflow_run']
        if artifact['expired'] or run['head_branch'] != branch or run['head_repository_id'] != run['repository_id']:
            continue
        details = json.loads(gh(f'repos/{repo}/actions/runs/{run["id"]}'))
        if details['path'] == workflow and details['event'] in EVENTS:
            return artifact
    return None


def read(data):
    """The state in the zip file @p data. Raises Failure when it is no state."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            text = archive.read(FILE)
    except (zipfile.BadZipFile, zlib.error) as error:
        raise Failure(f'it is no zip file ({error})') from error
    except KeyError as error:
        raise Failure(f'it has no {FILE}') from error
    try:
        state = json.loads(text)
    except ValueError as error:
        raise Failure(f'{FILE} is no JSON ({error})') from error
    if not isinstance(state, dict):
        raise Failure(f'{FILE} is no list of channels')
    for channel, versions in state.items():
        if not isinstance(versions, dict) or not versions \
                or not all(isinstance(version, str) and version for version in versions.values()):
            raise Failure(f'{FILE} has no versions for {channel}')
    return state


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--repo', required=True)
    parser.add_argument('--workflow', required=True)
    parser.add_argument('--branch', required=True)
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    try:
        artifact = newest(args.repo, args.workflow, args.branch)
        state = {}
        if artifact is not None:
            run = f'https://github.com/{args.repo}/actions/runs/{artifact["workflow_run"]["id"]}'
            data = gh(f'repos/{args.repo}/actions/artifacts/{artifact["id"]}/zip')
            try:
                state = read(data)
            except Failure as error:
                raise Failure(f'The state of {run} is broken: {error}. Delete the artifact {ARTIFACT} of that run, '
                              'and the watch uses the one before it.') from error
    except Failure as error:
        # An annotation is one line.
        print('::error::' + ' '.join(str(error).split()))
        return 1
    if not state:
        print('::warning::No earlier run of the watch left its state. This run starts with the present versions, '
              'so it does not see what moved before it.')
        return 0
    Path(args.out).write_text(json.dumps(state))
    print(f'The state is from {run} ({artifact["created_at"]}).')
    return 0


if __name__ == '__main__':
    sys.exit(main())
