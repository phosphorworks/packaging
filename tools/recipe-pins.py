#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Phosphor Works Team
# SPDX-License-Identifier: GPL-3.0-or-later
"""Write the archives that an app pins into its recipes.

  tools/recipe-pins.py [--source TREE] [--archives DIR] PATH...
  tools/recipe-pins.py --list [--source TREE] [--archives DIR]

The recipes of this repository hold no archive pins. The source tree of the app
is the only place they are: cmake/<App>Dependencies.cmake pins each archive
(VERSION, URL, FILE and SHA256), and cmake/PhosphorDependencies.cmake of the
pinned phosphor-libs commit pins the archives of that tree. A recipe has a
marker line in place of the archives. This script reads the pins of TREE (the
current directory when no --source is given) and replaces each marker in each
PATH with one line for each archive. A PATH that is a directory is searched for
files with markers. The archives are the same ones, in the same order, that
`cmake -DPHOSPHOR_DEPS_FETCH=<dir> -P cmake/<App>Dependencies.cmake` downloads:
the pins of the app, then the pins of its phosphor-libs commit.

A marker is a comment line. Its indentation is kept:

  # pinned-archives: pkgbuild-source       "FILE::URL"
  # pinned-archives: pkgbuild-noextract    'FILE'
  # pinned-archives: pkgbuild-sha256sums   'SHA256' # FILE
  # pinned-archives: rpm-sources           # FILE sha256 SHA256, then SourceN: URL#/FILE
  # pinned-archives: rpm-provides NAME...  Provides: bundled(NAME) = VERSION

rpm-sources numbers the sources from one more than the highest Source number
elsewhere in the spec. rpm-provides writes a line for each NAME, which must be a
pinned archive.

To read the pins of phosphor-libs, the script reads its archive: from DIR when
--archives names a directory that has it, and else from its pinned URL. It checks
the SHA-256 of the archive before it reads it.

--list prints each archive (FILE, SHA256 and URL) and writes nothing.

The script exits with 1 and changes no file when a pin is missing a field or is
malformed, when a PATH has no marker, or when an archive cannot be read.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import re
import sys
import tarfile
import time
import urllib.request
from dataclasses import dataclass
from pathlib import Path

FIELDS = ('VERSION', 'URL', 'FILE', 'SHA256')
# The pin of the library tree whose own pins the build follows, and its pin file.
LIBS = 'phosphor-libs'
LIBS_PIN_FILE = 'cmake/PhosphorDependencies.cmake'
FORGE_VAR = '${PHOSPHOR_FORGE}'
MARKER = re.compile(r'^(?P<indent>[ \t]*)# pinned-archives: (?P<kind>[a-z0-9-]+)(?P<args>(?: +[\w.+-]+)*) *$')
KINDS = ('pkgbuild-source', 'pkgbuild-noextract', 'pkgbuild-sha256sums', 'rpm-sources', 'rpm-provides')
HEX64 = re.compile(r'^[0-9a-f]{64}$')
DOWNLOAD_TRIES = 3


class PinError(Exception):
    """A pin file or a recipe that the script cannot use."""


@dataclass(frozen=True)
class Archive:
    name: str
    version: str
    url: str
    file: str
    sha256: str
    # Where the pin is, for the messages.
    origin: str


def _deps_list(text: str, where: str) -> tuple[str, list[str]]:
    """The prefix and the names of `set(<PREFIX>_DEPS ...)`. A *_TEST_DEPS set is not it: those pins never reach
    the build of a consumer."""
    found = [(prefix, names) for prefix, names in re.findall(r'^set\(([A-Z][A-Z0-9_]*)_DEPS\b([^)]*)\)', text, re.M)
             if not prefix.endswith('_TEST')]
    if len(found) != 1:
        raise PinError(f'{where}: has {len(found)} `set(<PREFIX>_DEPS ...)` lines, not one, '
                       f'so the pinned archives are not known')
    prefix, names = found[0]
    names = names.split()
    if not names:
        raise PinError(f'{where}: {prefix}_DEPS names no archive')
    return prefix, names


def forge_default(text: str) -> str | None:
    """The default address of PHOSPHOR_FORGE that a pin file sets, or None."""
    m = re.search(r'^\s*set\(PHOSPHOR_FORGE\s+"([^"$]+)"\)', text, re.M)
    return m.group(1) if m else None


def read_pins(text: str, where: str, forge: str | None = None) -> list[Archive]:
    """The archives that the pin file @p text pins, in the order of its *_DEPS list.

    ${PHOSPHOR_FORGE} expands to @p forge, or else to the default that the file sets. A pin with a missing or
    malformed field, or with a variable that does not expand, is an error."""
    prefix, names = _deps_list(text, where)
    forge = forge or forge_default(text)
    out = []
    problems = []
    for name in names:
        got = {}
        for field in FIELDS:
            m = re.search(rf'^set\({prefix}_DEP_{re.escape(name)}_{field}\s+"([^"]*)"\)', text, re.M)
            if m:
                got[field] = m.group(1)
        missing = [f for f in FIELDS if f not in got]
        if missing:
            problems.append(f'{name} has no {", ".join(missing)} pin '
                            f'(`set({prefix}_DEP_{name}_<FIELD> "...")`)')
            continue
        url = got['URL']
        if FORGE_VAR in url:
            if not forge:
                problems.append(f'{name}: its URL names {FORGE_VAR}, and the file sets no default for it')
                continue
            url = url.replace(FORGE_VAR, forge)
        values = (got['VERSION'], url, got['FILE'], got['SHA256'])
        if any('${' in v for v in values):
            problems.append(f'{name}: a pin names a variable other than {FORGE_VAR}')
        elif not HEX64.match(got['SHA256']):
            problems.append(f'{name}: its SHA256 is not 64 lowercase hex digits')
        elif not url.startswith('https://'):
            problems.append(f'{name}: its URL is not an https:// address')
        elif not re.fullmatch(r'[\w.+-]+', got['FILE']):
            problems.append(f'{name}: its FILE is not a plain file name')
        elif not re.fullmatch(r'[\w.+-]+', got['VERSION']):
            problems.append(f'{name}: its VERSION has characters other than letters, digits, ".", "+", "-" and "_"')
        else:
            out.append(Archive(name, got['VERSION'], url, got['FILE'], got['SHA256'], where))
    if problems:
        raise PinError(f'{where}: ' + '; '.join(problems))
    return out


def pin_file(tree: Path) -> Path:
    """cmake/<App>Dependencies.cmake of the source tree @p tree."""
    found = sorted((tree / 'cmake').glob('*Dependencies.cmake'))
    if len(found) != 1:
        raise PinError(f'{tree}: has {len(found)} cmake/*Dependencies.cmake files, not one')
    return found[0]


def _fetch(url: str) -> bytes:
    last = None
    for attempt in range(DOWNLOAD_TRIES):
        try:
            with urllib.request.urlopen(url, timeout=300) as response:
                return response.read()
        except OSError as e:
            last = e
            time.sleep(5 * (attempt + 1))
    raise PinError(f'cannot download {url}: {last}')


def archive_bytes(archive: Archive, archives: Path | None) -> bytes:
    """The content of @p archive, from the directory @p archives when it has it, and else from its URL. Checked
    against its SHA-256."""
    local = archives / archive.file if archives else None
    if local is not None and local.is_file():
        data = local.read_bytes()
        source = str(local)
    else:
        data = _fetch(archive.url)
        source = archive.url
    have = hashlib.sha256(data).hexdigest()
    if have != archive.sha256:
        raise PinError(f'{source} does not match the pin of {archive.name} in {archive.origin}: '
                       f'expected {archive.sha256}, got {have}')
    return data


def libs_pin_text(data: bytes, label: str) -> str:
    """cmake/PhosphorDependencies.cmake of the phosphor-libs archive @p data."""
    with tarfile.open(fileobj=io.BytesIO(data), mode='r:*') as tar:
        for member in tar:
            parts = member.name.split('/', 1)
            if len(parts) == 2 and parts[1] == LIBS_PIN_FILE and member.isfile():
                return tar.extractfile(member).read().decode()
    raise PinError(f'{label} has no {LIBS_PIN_FILE}')


def pinned_archives(tree: Path, archives: Path | None = None) -> list[Archive]:
    """Every archive that the build of the source tree @p tree compiles or installs: its own pins, then the pins of
    its phosphor-libs commit. An archive that both pin is listed once."""
    path = pin_file(tree)
    text = path.read_text()
    where = str(path.relative_to(tree))
    own = read_pins(text, where)
    out = list(own)
    libs = next((a for a in own if a.name == LIBS), None)
    if libs is not None:
        label = f'{LIBS} {libs.version}'
        libs_text = libs_pin_text(archive_bytes(libs, archives), label)
        # The app hands its own address to the pin file of the library, as its fetch script does.
        forge = forge_default(text)
        for archive in read_pins(libs_text, f'{label}: {LIBS_PIN_FILE}', forge):
            if all(a.file != archive.file for a in out):
                out.append(archive)
    return out


def _rpm_source_numbers(lines: list[str]) -> int:
    numbers = [int(m.group(1)) for line in lines for m in [re.match(r'^Source(\d+)\s*:', line)] if m]
    return max(numbers, default=-1) + 1


def render(text: str, archives: list[Archive], where: str) -> str:
    """@p text with each marker replaced by the lines of @p archives."""
    lines = text.splitlines(keepends=True)
    by_name = {a.name: a for a in archives}
    next_source = _rpm_source_numbers(lines)
    out = []
    markers = 0
    for number, line in enumerate(lines, 1):
        m = MARKER.match(line.rstrip('\n'))
        if not m:
            out.append(line)
            continue
        markers += 1
        indent, kind, args = m.group('indent'), m.group('kind'), m.group('args').split()
        if kind not in KINDS:
            raise PinError(f'{where}:{number}: unknown marker kind {kind!r} (one of {", ".join(KINDS)})')
        if args and kind != 'rpm-provides':
            raise PinError(f'{where}:{number}: the marker {kind} takes no names')
        if kind == 'pkgbuild-source':
            out += [f'{indent}"{a.file}::{a.url}"\n' for a in archives]
        elif kind == 'pkgbuild-noextract':
            out += [f"{indent}'{a.file}'\n" for a in archives]
        elif kind == 'pkgbuild-sha256sums':
            out += [f"{indent}'{a.sha256}' # {a.file}\n" for a in archives]
        elif kind == 'rpm-sources':
            for a in archives:
                tag = f'Source{next_source}:'
                out.append(f'{indent}# {a.file} sha256 {a.sha256}\n')
                out.append(f'{indent}{tag:<16}{a.url}#/{a.file}\n')
                next_source += 1
        else:
            if not args:
                raise PinError(f'{where}:{number}: the marker rpm-provides names no archive')
            unknown = [n for n in args if n not in by_name]
            if unknown:
                raise PinError(f'{where}:{number}: rpm-provides names {", ".join(unknown)}, '
                               f'which no pin names (the pins: {", ".join(by_name)})')
            out += [f'{indent}Provides:       bundled({n}) = {by_name[n].version}\n' for n in args]
    if not markers:
        raise PinError(f'{where}: has no "# pinned-archives:" marker')
    return ''.join(out)


def recipe_files(paths: list[Path]) -> list[Path]:
    """The files of @p paths, with each directory replaced by the files in it that have a marker."""
    out = []
    for path in paths:
        if path.is_dir():
            found = sorted(f for f in path.rglob('*') if f.is_file() and _has_marker(f))
            if not found:
                raise PinError(f'{path}: no file in it has a "# pinned-archives:" marker')
            out += found
        elif path.is_file():
            out.append(path)
        else:
            raise PinError(f'{path}: no such file or directory')
    return out


def _has_marker(path: Path) -> bool:
    try:
        return any(MARKER.match(line) for line in path.read_text().splitlines())
    except (UnicodeDecodeError, OSError):
        return False


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0],
                                     formatter_class=argparse.RawDescriptionHelpFormatter,
                                     epilog=__doc__.split('\n\n', 1)[1])
    parser.add_argument('--source', type=Path, default=Path('.'), metavar='TREE',
                        help='the source tree of the app (default: the current directory)')
    parser.add_argument('--archives', type=Path, metavar='DIR',
                        help='a directory that can hold the phosphor-libs archive, read before its URL')
    parser.add_argument('--list', action='store_true', help='print the archives, and write nothing')
    parser.add_argument('paths', nargs='*', type=Path, metavar='PATH')
    args = parser.parse_args(argv)
    if args.list == bool(args.paths):
        parser.error('give either --list or at least one PATH')
    try:
        archives = pinned_archives(args.source, args.archives)
        if args.list:
            for a in archives:
                print(f'{a.file} {a.sha256} {a.url}')
            return 0
        rendered = {path: render(path.read_text(), archives, str(path)) for path in recipe_files(args.paths)}
    except PinError as e:
        print(f'recipe-pins: {e}', file=sys.stderr)
        return 1
    for path, text in rendered.items():
        path.write_text(text)
        print(f'{path}: {len(archives)} archives')
    for a in archives:
        print(f'  {a.file} {a.sha256} ({a.origin})')
    return 0


if __name__ == '__main__':
    sys.exit(main())
