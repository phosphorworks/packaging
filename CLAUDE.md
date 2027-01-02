<!-- SPDX-FileCopyrightText: 2026 Phosphor Works Team -->
<!-- SPDX-License-Identifier: GPL-3.0-or-later -->

<!-- BEGIN shared: tools/sync writes this block from workspace/sync/claude-header.md. Change it there. -->
# packaging

This file has two parts. The rules that every phosphor-works repository follows come first, from the conventions of
the workspace repository, imported below. The sections after them belong to this repository only: what it is, its
layout, how to build and test it, and its own rules, code, skills and agents, and links to the other repositories.
A section here does not repeat a convention. When a section and the conventions disagree, change one of them so
that they agree.

The Claude Code tooling comes from the plugins that `.claude/settings.json` enables and `workspace/tools/setup`
installs. The `phosphor-works` plugin has the command guard, the shared skills (`phosphor-works:build`, `debug`,
`code-audit`, `record-lesson`, `new-repo`), the shared reviewers, and the lesson index, which adds the lessons that
fit each prompt.

@../workspace/claude/conventions.md
<!-- END shared -->

## Overview

The packaging repository of the phosphor-works suite: every recipe, the release workflows, the dependency graph
(`graph.yml`), the rebuild cascades and the CI images. Releases are built here, never through the workspace
superbuild.

### State

The recipes of PlasmaZones are in `plasmazones/`, and its release workflow is in `.github/workflows/` (workspace#43).
The rebuild watch reads `graph.yml` (workspace#44). PlasmaZones' default branch holds no recipe and no release workflow,
and its `release-dispatch.yml` sends each `v*` tag here. The first release published from here is v3.5.5-r5. 3.5.5 and
its revisions up to r4 were published by the `release.yml` inside each tag.

Lambent, Phosphor, Mullion, Lanthorn, Facet and phosphor-mode-scrolling have no release yet. Their recipes are in
`lambent/`, `phosphor/`, `mullion/`, `lanthorn/`, `facet/` and `phosphor-mode-scrolling/`, and `app-packages.yml`
builds them and publishes nothing (workspace#64, workspace#112, workspace#63, workspace#184, workspace#26,
workspace#340). Afterglow's recipes and release pipeline (`afterglow/`, `afterglow-release.yml`) support full dry runs
(`build_only`, `warm_cache`, and pull requests) before its first tag.

The recipes of this repository describe the install layout of PlasmaZones' default branch and of its release branch
`v3.6`. A 3.5.x tag carries its own recipes at `packaging/`, which describe its older layout. The release workflow uses
the recipes that a tag carries, and the recipes of this repository only for a tag that has none. The recipes of a 3.5.x
tag name `github.com/fuddlesworth/PlasmaZones`, which no longer redirects, so the release workflow points them at
`phosphorworks/PlasmaZones` first (`plasmazones/retarget-tree-recipes.sh`). A revision tag at a 3.5.x commit also starts
the `release.yml` inside that commit. Its gate makes a revision tag push a no-op, so the release workflow of this
repository is the only one that publishes it.

## Layout

| Path | Contents |
| --- | --- |
| `plasmazones/` | PlasmaZones recipes (`arch/`, `debian/`, `rpm/`, `obs/`, `local-install/`), changelog generator, `smoke-test.sh` and 3.5.x retarget script |
| `afterglow/` | Afterglow recipes (`arch/`, `debian/`, `rpm/`, `obs/`), changelog generator and `smoke-test.sh` |
| `lambent/`, `phosphor/`, `mullion/`, `lanthorn/`, `facet/`, `phosphor-mode-scrolling/` | Build-only Arch, Debian and RPM recipes and `smoke-test.sh` for each app or module (`facet/` builds `facet` and `phosphor-placement-settings`, and `phosphor-mode-scrolling/` builds `placement-scrolling.so`) |
| `.github/workflows/` | Release, recipe-check, app-package, rebuild-watch, CI-image and cache-cleanup workflows |
| `graph.yml` | Packages, channels, and KWin and Qt triggers for the rebuild watch |
| `images/` | Container definitions (`arch/`, `fedora/`) for CI images |
| `tools/` | `rebuild-plan.py`, `watch-state.py`, `recipe-pins.py` and their unit tests, and `check-kf6-floor.sh` |
| `docs/` | Detailed workflow, rebuild-watch and secret reference ([docs/WORKFLOWS.md](docs/WORKFLOWS.md)) |

The Nix recipe and modules of each app stay in the app, beside the flake that imports them. The COPR
package builds from a webhook on PlasmaZones: its `.copr/Makefile` takes `plasmazones/rpm/plasmazones.spec` and
`plasmazones/generate-changelog.sh` from this repository.

See [docs/WORKFLOWS.md](docs/WORKFLOWS.md) for workflow triggers, rebuild-watch behavior and organization secrets.

## Build and test

Nothing here builds on its own. The release workflow builds the packages in CI. To build one package by hand, copy
`plasmazones/` to `packaging/` in a PlasmaZones checkout and run the steps of its job in `plasmazones-release.yml`.

The checks of the recipes are PlasmaZones' `dep5` and `recipe-prose` rules. They read this checkout through
`PLASMAZONES_PACKAGING_DIR`, or as `../packaging` beside a PlasmaZones checkout:

```bash
PLASMAZONES_PACKAGING_DIR=$PWD python3 ../PlasmaZones/tools/check-conventions.py --rules dep5,recipe-prose
```

`plasmazones-recipes.yml` runs them on every pull request and push, against the PlasmaZones branch of the same name
when there is one and against `main` otherwise. PlasmaZones' CI runs them against this repository the same way.
It also runs the tests of `tools/recipe-pins.py` (`python3 -I tools/test_recipe_pins.py`, which reads the pin files
of a PlasmaZones checkout at `../PlasmaZones` or `PLASMAZONES_DIR`), and writes the pins of PlasmaZones into a copy of
the recipes. To see a recipe with its pins, write them into a copy:

```bash
cp -a plasmazones /tmp/recipes && python3 tools/recipe-pins.py --source ../PlasmaZones /tmp/recipes
```

`afterglow-release.yml` mirrors `plasmazones-release.yml` for Afterglow (Debian testing/unstable, Fedora 44, openSUSE
Tumbleweed with `rpmlint`, Arch, Nix, plus release assembly and OBS/AUR staging checks). A pull request touching it,
`facet-packages.yml`, `tools/recipe-pins.py`, `afterglow/` or `facet/`, or a `workflow_dispatch` with
`build_only=true` or `warm_cache=true`, runs the full dry-run pipeline and publishes nothing. It also builds the
packages of Facet for the smoke tests. A real release stops unless the AUR and OBS have the newest release of Facet.

`app-packages.yml` builds the recipes of Lambent, Phosphor, Mullion, Lanthorn, Facet and phosphor-mode-scrolling on
Debian testing, Fedora 44 and Arch. Each job builds from the repo's default branch, or from the matching branch in a
change set. It installs each package in a clean container and runs `smoke-test.sh`, and it builds the Nix package of
each flake, which runs the tests. It publishes nothing: each package is a workflow artifact.

Do not run `plasmazones-release.yml` without `build_only` or `warm_cache` to test a change, and do not run
`rebuild-watch.yml` without `dry_run`: both publish. A pull request that changes the release workflow or a recipe
builds every package and publishes nothing. Open it with the same branch name as a PlasmaZones branch to build that
branch. A pull request that changes the rebuild watch runs it with nothing started. Use `dry_run` of the rebuild
watch to see what it would do. Run the tests of the plan with `python3 -I tools/test_rebuild_plan.py` (they need
PyYAML).

## Rules

### Embedded libraries

- Each app ships private shared copies of its pinned phosphor libraries in `<libdir>/phosphor-works/<app>`, with no
  headers or CMake files. Programs and plugins find them through `$ORIGIN` run paths, so nothing enters the linker
  cache.
- An app enables this install mode by setting `PHOSPHOR_EMBED_APP` to its name before adding a library tree. Libraries
  link shared rather than static so loaded QML modules and Qt plugins do not carry duplicate library copies.
- Nix packages are the exception. Each Nix package builds pinned `phosphor-libs` as its own derivation and links it
  with `PHOSPHOR_LIBS_INSTALLED`.
- Libraries remain 0.x with unstable ABIs and Qt private API usage, so separate distro library packages wait until 1.0
  or an outside consumer needs one.

### Rules for recipes

- A recipe names no archive that the app pins. It has a `# pinned-archives: <kind>` marker line in place of the
  archives, and `tools/recipe-pins.py` replaces it before a build or a publish (the kinds are in the script). A pin
  bump in an app needs no change here. `PKGBUILD.git` downloads the archives in `prepare()` with the fetch script of
  the app, because it builds a commit that is not known before the clone.
- A recipe change that needs a change in the app (a new file in `debian/copyright`) is a change set: the
  same branch name here and in the app.
- An RPM spec of an app that links a KDE Frameworks library has the `kf6floor` dependency generator. It requires
  the KDE Frameworks version of the build at run time, because those libraries have no symbol versions. The block is
  the same in each spec, so change it in all of them. Each RPM build job in CI checks its packages with
  `tools/check-kf6-floor.sh` (the PlasmaZones jobs skip a 3.5.x tree). The script fails when a package links such a
  library and has no floor for it.
- Formats: rpm (COPR), deb, Arch (a split PKGBUILD for the release, three `-git` PKGBUILDs) and Nix (an overlay).
- PlasmaZones 4.0 and Phosphor delegate the settings window to `facet`, core placement modules to
  `phosphor-placement-settings`, and `placement-scrolling.so` to `phosphor-mode-scrolling`. Both recipes drop
  `placement*.so` and `phosphor-components_*.qm` after install and keep their own control module (`plasmazones.so` or
  `phosphor.so`) and `facet-abi.txt`. Both packages require `facet`, `phosphor-placement-settings`,
  `phosphor-mode-scrolling`, and every `facet-abi` capability read from `share/phosphor-works/<app>/facet-abi.txt`.
  `phosphor-mode-scrolling` ships only `placement-scrolling.so`, `control-abi.txt`, and its license text, and requires
  `facet`, `phosphor-placement-settings`, and every `facet-abi` capability from `control-abi.txt`.
  Each recipe fails when its control module, its `$ORIGIN/../../../../phosphor-works/<app>` run path, its translations
  (where shipped), its host file, or its ABI manifest is missing. PlasmaZones recipes gate 4.0 behavior on the absence
  of `settings/src/main.cpp`, so 3.6 and 3.7 trees keep their bundled settings app, `placement.so`, metadata, and
  catalogs. The 3.6 line builds no control modules, so recipes check them only when
  `settings/modules/plasmazones/CMakeLists.txt` exists. The CI Arch build and release tarball run
  `_check_settings_modules` from `arch/PKGBUILD`, and `PKGBUILD.bin` copies the checked tarball.
- Lambent and Afterglow also require `facet`, and every `facet-abi` capability read from
  `share/phosphor-works/<app>/facet-abi.txt`. They do not require `phosphor-placement-settings`. Each recipe fails when
  the ABI manifest is missing or has a line that it cannot read. The code that reads the manifest is the same in each
  recipe of a format, so change it in all of them.
