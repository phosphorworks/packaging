#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Phosphor Works Team
# SPDX-License-Identifier: GPL-3.0-or-later
"""Tests of tools/recipe-pins.py, against the real pin files of PlasmaZones and the recipes of this repository.

  python3 -I tools/test_recipe_pins.py

The tests read cmake/PlasmaZonesDependencies.cmake of PlasmaZones at the tag v3.6.0 and at the heads of main and
v3.6, from the checkout that PLASMAZONES_DIR names, or else from ../PlasmaZones beside this checkout. That checkout
must have the tag and the remote branches origin/main and origin/v3.6. Nothing is downloaded.
"""

import contextlib
import hashlib
import importlib.util
import io
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
# No __pycache__ in the checkout.
sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location('recipe_pins', HERE / 'recipe-pins.py')
rp = importlib.util.module_from_spec(spec)
# The dataclass of the module looks itself up by name.
sys.modules['recipe_pins'] = rp
spec.loader.exec_module(rp)

PLASMAZONES = Path(os.environ.get('PLASMAZONES_DIR') or REPO.parent / 'PlasmaZones')
PZ_PIN_FILE = 'cmake/PlasmaZonesDependencies.cmake'
FORGE = 'https://github.com/phosphorworks'
SHA_A = 'a' * 64
SHA_B = 'b' * 64


def pz_pin_text(ref):
    result = subprocess.run(['git', '-C', str(PLASMAZONES), 'show', f'{ref}:{PZ_PIN_FILE}'],
                            capture_output=True, text=True)
    if result.returncode != 0:
        raise AssertionError(f'cannot read {PZ_PIN_FILE} at {ref} in {PLASMAZONES} ({result.stderr.strip()}). '
                             f'Set PLASMAZONES_DIR to a PlasmaZones checkout with the tag v3.6.0 and the remote '
                             f'branches origin/main and origin/v3.6.')
    return result.stdout


def pin(prefix, name, version, url, file, sha):
    return (f'set({prefix}_DEP_{name}_VERSION "{version}")\n'
            f'set({prefix}_DEP_{name}_URL "{url}")\n'
            f'set({prefix}_DEP_{name}_FILE "{file}")\n'
            f'set({prefix}_DEP_{name}_SHA256 "{sha}")\n')


FORGE_BLOCK = f'if(NOT PHOSPHOR_FORGE)\n    set(PHOSPHOR_FORGE "{FORGE}")\nendif()\n'
APP_TEXT = (FORGE_BLOCK + 'set(APP_DEPS lib-a third)\n'
            + pin('APP', 'lib-a', '1' * 40, '${PHOSPHOR_FORGE}/lib-a/archive/' + '1' * 40 + '.tar.gz',
                  'lib-a-' + '1' * 40 + '.tar.gz', SHA_A)
            + pin('APP', 'third', '2.0', 'https://example.org/third-2.0.tar.xz', 'third-2.0.tar.xz', SHA_B))


def archive(name, version='1.0', sha=SHA_A, file=None):
    return rp.Archive(name, version, f'https://example.org/{name}-{version}.tar.gz',
                      file or f'{name}-{version}.tar.gz', sha, 'test')


class RealPinFileTest(unittest.TestCase):
    def test_tag_v3_6_0(self):
        pins = {a.name: a for a in rp.read_pins(pz_pin_text('v3.6.0'), PZ_PIN_FILE)}
        self.assertEqual(list(pins), ['phosphor-libs', 'phosphor-engine-libs', 'phosphor-components', 'branding',
                                      'phosphor-shader-packs'])
        self.assertEqual(pins['phosphor-libs'].version, '00b17b576eea51b785d35376eae6d8cccca6e852')
        self.assertEqual(pins['phosphor-engine-libs'].version, '5866eacb7feab893492f49d76b00af86fb0767f3')
        self.assertEqual(pins['phosphor-components'].version, '08ff5b8b44e584105c23347e1582f09a0b3f00f2')
        self.assertEqual(pins['phosphor-shader-packs'].version, 'af9638df9dfcd0baf01a780b66fa25a85e90a5f4')
        self.assertEqual(pins['branding'].version, '0.3.1')
        self.assertEqual(pins['phosphor-engine-libs'].url,
                         f'{FORGE}/phosphor-engine-libs/archive/5866eacb7feab893492f49d76b00af86fb0767f3.tar.gz')
        self.assertEqual(pins['phosphor-engine-libs'].file,
                         'phosphor-engine-libs-5866eacb7feab893492f49d76b00af86fb0767f3.tar.gz')
        self.assertEqual(pins['phosphor-engine-libs'].sha256,
                         '2549b3d84010189c9276bdf97310ea13bced0b65877bc512adf62d134863f339')

    def check_branch(self, ref, *, allow_optional=()):
        pins = rp.read_pins(pz_pin_text(ref), PZ_PIN_FILE)
        base = {'phosphor-libs', 'phosphor-engine-libs', 'phosphor-components', 'branding', 'phosphor-shader-packs'}
        got = {a.name for a in pins}
        self.assertTrue(base <= got <= base | set(allow_optional), f'{ref}: unexpected pin set {got}')
        for a in pins:
            self.assertTrue(a.url.startswith(FORGE + '/'), a.url)
            self.assertNotIn('${', a.url)
            self.assertIn(a.version, a.file)

    def test_branch_main(self):
        self.check_branch('origin/main', allow_optional=('phosphor-mode-scrolling',))

    def test_branch_v3_6(self):
        self.check_branch('origin/v3.6')


class ReadPinsTest(unittest.TestCase):
    def test_order_and_fields(self):
        pins = rp.read_pins(APP_TEXT, 'app')
        self.assertEqual([a.name for a in pins], ['lib-a', 'third'])
        self.assertEqual(pins[1], rp.Archive('third', '2.0', 'https://example.org/third-2.0.tar.xz',
                                             'third-2.0.tar.xz', SHA_B, 'app'))

    def test_missing_field(self):
        text = APP_TEXT.replace(f'set(APP_DEP_third_SHA256 "{SHA_B}")\n', '')
        with self.assertRaisesRegex(rp.PinError, r'third has no SHA256 pin'):
            rp.read_pins(text, 'app')

    def test_missing_fields_of_a_listed_pin(self):
        text = APP_TEXT.replace('set(APP_DEPS lib-a third)', 'set(APP_DEPS lib-a third ghost)')
        with self.assertRaisesRegex(rp.PinError, r'ghost has no VERSION, URL, FILE, SHA256 pin'):
            rp.read_pins(text, 'app')

    def test_malformed_hash(self):
        with self.assertRaisesRegex(rp.PinError, r'third: its SHA256 is not 64 lowercase hex digits'):
            rp.read_pins(APP_TEXT.replace(SHA_B, 'B' * 64), 'app')

    def test_no_deps_list(self):
        with self.assertRaisesRegex(rp.PinError, r'has 0 `set\(<PREFIX>_DEPS'):
            rp.read_pins(APP_TEXT.replace('set(APP_DEPS lib-a third)', ''), 'app')

    def test_test_deps_are_not_the_deps_list(self):
        text = APP_TEXT + 'set(APP_TEST_DEPS extra)\n'
        self.assertEqual([a.name for a in rp.read_pins(text, 'app')], ['lib-a', 'third'])

    def test_underscore_prefix_deps(self):
        text = (FORGE_BLOCK + 'set(PHOSPHOR_COMPOSITOR_DEPS lib-a)\n'
                + 'set(PHOSPHOR_COMPOSITOR_TEST_DEPS extra)\n'
                + pin('PHOSPHOR_COMPOSITOR', 'lib-a', '1' * 40,
                      '${PHOSPHOR_FORGE}/lib-a/archive/' + '1' * 40 + '.tar.gz',
                      'lib-a-' + '1' * 40 + '.tar.gz', SHA_A))
        self.assertEqual([a.name for a in rp.read_pins(text, 'phosphor')], ['lib-a'])

    def test_forge_default_of_the_file(self):
        lib = rp.read_pins(APP_TEXT, 'app')[0]
        self.assertEqual(lib.url, f'{FORGE}/lib-a/archive/' + '1' * 40 + '.tar.gz')

    def test_forge_given_wins(self):
        lib = rp.read_pins(APP_TEXT, 'app', forge='https://forge.example/org')[0]
        self.assertEqual(lib.url, 'https://forge.example/org/lib-a/archive/' + '1' * 40 + '.tar.gz')

    def test_forge_without_default(self):
        with self.assertRaisesRegex(rp.PinError, r'lib-a: its URL names \$\{PHOSPHOR_FORGE\}, and the file sets no'):
            rp.read_pins(APP_TEXT.replace(FORGE_BLOCK, ''), 'app')

    def test_other_variable(self):
        text = APP_TEXT.replace('https://example.org/third', '${MIRROR}/third')
        with self.assertRaisesRegex(rp.PinError, r'third: a pin names a variable other than'):
            rp.read_pins(text, 'app')


class LibraryPinsTest(unittest.TestCase):
    """The pins of the pinned phosphor-libs tree, read from its archive."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        libs_text = ('set(PHOSPHOR_DEPS luau third)\nset(PHOSPHOR_TEST_DEPS tests-only)\n'
                     + pin('PHOSPHOR', 'luau', '0.745', '${PHOSPHOR_FORGE}/luau/luau-0.745.tar.gz',
                           'luau-0.745.tar.gz', SHA_A)
                     + pin('PHOSPHOR', 'third', '2.0', 'https://example.org/third-2.0.tar.xz',
                           'third-2.0.tar.xz', SHA_B)
                     + pin('PHOSPHOR', 'tests-only', '1', 'https://example.org/t.tar.gz', 't.tar.gz', SHA_A))
        data = io.BytesIO()
        with tarfile.open(fileobj=data, mode='w:gz') as tar:
            body = libs_text.encode()
            info = tarfile.TarInfo('phosphor-libs-top/cmake/PhosphorDependencies.cmake')
            info.size = len(body)
            tar.addfile(info, io.BytesIO(body))
        self.libs = data.getvalue()
        self.archives = self.tmp / 'archives'
        self.archives.mkdir()
        libs_file = 'phosphor-libs-' + '3' * 40 + '.tar.gz'
        (self.archives / libs_file).write_bytes(self.libs)
        self.tree = self.tmp / 'app'
        (self.tree / 'cmake').mkdir(parents=True)
        (self.tree / 'cmake' / 'AppDependencies.cmake').write_text(
            FORGE_BLOCK + 'set(APP_DEPS phosphor-libs third)\n'
            + pin('APP', 'phosphor-libs', '3' * 40, '${PHOSPHOR_FORGE}/phosphor-libs/archive/' + '3' * 40 + '.tar.gz',
                  libs_file, hashlib.sha256(self.libs).hexdigest())
            + pin('APP', 'third', '2.0', 'https://example.org/third-2.0.tar.xz', 'third-2.0.tar.xz', SHA_B))

    def test_follows_the_library_pins(self):
        pins = rp.pinned_archives(self.tree, self.archives)
        self.assertEqual([a.name for a in pins], ['phosphor-libs', 'third', 'luau'])
        luau = pins[2]
        self.assertEqual(luau.url, f'{FORGE}/luau/luau-0.745.tar.gz')
        self.assertEqual(luau.origin, 'phosphor-libs ' + '3' * 40 + ': cmake/PhosphorDependencies.cmake')

    def test_archive_that_does_not_match_its_pin(self):
        (next(self.archives.iterdir())).write_bytes(self.libs + b'x')
        with self.assertRaisesRegex(rp.PinError, r'does not match the pin of phosphor-libs'):
            rp.pinned_archives(self.tree, self.archives)

    def test_two_pin_files(self):
        (self.tree / 'cmake' / 'OtherDependencies.cmake').write_text(APP_TEXT)
        with self.assertRaisesRegex(rp.PinError, r'has 2 cmake/\*Dependencies.cmake files'):
            rp.pinned_archives(self.tree, self.archives)


class RenderTest(unittest.TestCase):
    ARCHIVES = [archive('lib-a', 'abc', SHA_A), archive('third', '2.0', SHA_B, 'third-2.0.tar.xz')]

    def test_pkgbuild(self):
        text = ('source=(\n    "x"\n    # pinned-archives: pkgbuild-source\n)\n'
                'noextract=(\n    # pinned-archives: pkgbuild-noextract\n)\n'
                "sha256sums=(\n    'SKIP'\n    # pinned-archives: pkgbuild-sha256sums\n)\n")
        self.assertEqual(rp.render(text, self.ARCHIVES, 'PKGBUILD'),
                         'source=(\n    "x"\n'
                         '    "lib-a-abc.tar.gz::https://example.org/lib-a-abc.tar.gz"\n'
                         '    "third-2.0.tar.xz::https://example.org/third-2.0.tar.gz"\n)\n'
                         "noextract=(\n    'lib-a-abc.tar.gz'\n    'third-2.0.tar.xz'\n)\n"
                         f"sha256sums=(\n    'SKIP'\n    '{SHA_A}' # lib-a-abc.tar.gz\n"
                         f"    '{SHA_B}' # third-2.0.tar.xz\n)\n")

    def test_rpm(self):
        text = ('Source0:        x.tar.gz\n# pinned-archives: rpm-sources\n'
                '# pinned-archives: rpm-provides third\n')
        self.assertEqual(rp.render(text, self.ARCHIVES, 'spec'),
                         'Source0:        x.tar.gz\n'
                         f'# lib-a-abc.tar.gz sha256 {SHA_A}\n'
                         'Source1:        https://example.org/lib-a-abc.tar.gz#/lib-a-abc.tar.gz\n'
                         f'# third-2.0.tar.xz sha256 {SHA_B}\n'
                         'Source2:        https://example.org/third-2.0.tar.gz#/third-2.0.tar.xz\n'
                         'Provides:       bundled(third) = 2.0\n')

    def test_provides_of_no_pin(self):
        with self.assertRaisesRegex(rp.PinError, r'spec:1: rpm-provides names ghost, which no pin names'):
            rp.render('# pinned-archives: rpm-provides third ghost\n', self.ARCHIVES, 'spec')

    def test_no_marker(self):
        with self.assertRaisesRegex(rp.PinError, r'PKGBUILD: has no "# pinned-archives:" marker'):
            rp.render('source=()\n', self.ARCHIVES, 'PKGBUILD')

    def test_unknown_kind(self):
        with self.assertRaisesRegex(rp.PinError, r"PKGBUILD:2: unknown marker kind 'pkgbuild-md5sums'"):
            rp.render('x\n  # pinned-archives: pkgbuild-md5sums\n', self.ARCHIVES, 'PKGBUILD')


class RecipesTest(unittest.TestCase):
    """The recipes of this repository render, and each PKGBUILD has one hash for each source."""

    ARCHIVES = [archive('phosphor-libs'), archive('branding', sha=SHA_B), archive('luau', '0.745'),
                archive('jsoncons', '1.10.0'), archive('zlib-ng'), archive('xxhash'), archive('libpng'),
                archive('libjpeg-turbo'), archive('libwebp'), archive('lcms2')]

    def test_every_recipe(self):
        recipes = rp.recipe_files([REPO / app for app in ('plasmazones', 'lambent', 'afterglow', 'phosphor',
                                                          'mullion', 'lanthorn', 'facet', 'phosphor-mode-scrolling')])
        names = {str(p.relative_to(REPO)) for p in recipes}
        self.assertEqual(names, {'plasmazones/arch/PKGBUILD', 'plasmazones/rpm/plasmazones.spec',
                                 'lambent/arch/PKGBUILD', 'lambent/rpm/lambent.spec',
                                 'afterglow/arch/PKGBUILD', 'afterglow/rpm/afterglow.spec',
                                 'phosphor/arch/PKGBUILD', 'phosphor/rpm/phosphor.spec',
                                 'mullion/arch/PKGBUILD', 'mullion/rpm/mullion.spec',
                                 'lanthorn/arch/PKGBUILD', 'lanthorn/rpm/lanthorn.spec',
                                 'facet/arch/PKGBUILD', 'facet/rpm/facet.spec',
                                 'phosphor-mode-scrolling/arch/PKGBUILD',
                                 'phosphor-mode-scrolling/rpm/phosphor-mode-scrolling.spec'})
        for path in recipes:
            text = rp.render(path.read_text(), self.ARCHIVES, str(path))
            self.assertFalse([line for line in text.splitlines() if rp.MARKER.match(line)], path)
            if path.suffix == '.spec':
                # OBS fetches only the Source lines of the spec, and its build has no network: every archive
                # must be a Source line.
                for item in self.ARCHIVES:
                    self.assertIn(f'#/{item.file}\n', text, f'{path}: no Source line for {item.file}')
            if path.name == 'PKGBUILD' and shutil.which('bash'):
                counts = subprocess.run(['bash', '-c', 'source /dev/stdin; '
                                         'echo "${#source[@]} ${#sha256sums[@]} ${#noextract[@]}"'],
                                        input=text, capture_output=True, text=True, check=True).stdout.split()
                n = len(self.ARCHIVES)
                self.assertEqual(counts[0], counts[1], path)
                self.assertEqual(counts[2], str(n), path)


class MainTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        (self.tmp / 'cmake').mkdir()
        (self.tmp / 'cmake' / 'AppDependencies.cmake').write_text(APP_TEXT)

    def run_main(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = rp.main(['--source', str(self.tmp), *map(str, args)])
        return code, out.getvalue(), err.getvalue()

    def test_list(self):
        code, out, _ = self.run_main('--list')
        self.assertEqual(code, 0)
        self.assertIn(f'third-2.0.tar.xz {SHA_B} https://example.org/third-2.0.tar.xz', out)

    def test_writes_nothing_on_an_error(self):
        good, bad = self.tmp / 'PKGBUILD', self.tmp / 'other'
        good.write_text('source=(\n    # pinned-archives: pkgbuild-source\n)\n')
        bad.write_text('nothing\n')
        code, _, err = self.run_main(good, bad)
        self.assertEqual(code, 1)
        self.assertIn('has no "# pinned-archives:" marker', err)
        self.assertIn('# pinned-archives: pkgbuild-source', good.read_text())

    def test_writes(self):
        recipe = self.tmp / 'PKGBUILD'
        recipe.write_text('source=(\n    # pinned-archives: pkgbuild-source\n)\n')
        code, out, _ = self.run_main(recipe)
        self.assertEqual(code, 0)
        self.assertIn('"third-2.0.tar.xz::https://example.org/third-2.0.tar.xz"', recipe.read_text())
        self.assertIn('2 archives', out)


if __name__ == '__main__':
    unittest.main()
