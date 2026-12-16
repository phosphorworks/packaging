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

Lambent and Phosphor have no release yet. Their recipes are in `lambent/` and `phosphor/`, and `app-packages.yml` builds
them and publishes nothing (workspace#64, workspace#112). Afterglow's recipes and release pipeline (`afterglow/`,
`afterglow-release.yml`) support full dry runs (`build_only`, `warm_cache`, and pull requests) before its first tag.

The recipes of this repository describe the install layout of PlasmaZones' default branch and of its release branch
`v3.6`. A 3.5.x tag carries its own recipes at `packaging/`, which describe its older layout. The release workflow uses
the recipes that a tag carries, and the recipes of this repository only for a tag that has none. The recipes of a 3.5.x
tag name `github.com/fuddlesworth/PlasmaZones`, which no longer redirects, so the release workflow points them at
`phosphorworks/PlasmaZones` first (`plasmazones/retarget-tree-recipes.sh`). A revision tag at a 3.5.x commit also starts
the `release.yml` inside that commit. Its gate makes a revision tag push a no-op, so the release workflow of this
repository is the only one that publishes it.

### The plan

Each app ships private shared copies of the phosphor libraries that it uses, built from the commits that it pins, in
`<libdir>/phosphor-works/<app>`, with the layer-shell plugin below them and no headers or CMake files. The programs and
plugins of the app find them through `$ORIGIN` run paths, so nothing goes into the linker cache. The library
repositories give this install mode: the app sets `PHOSPHOR_EMBED_APP` to its name before it adds a library tree. The
libraries do not link statically, because a QML module, a Qt plugin or a module that the app loads would then hold a
second copy of a library. The Nix package of each app is the exception: it builds the pinned phosphor-libs as a
derivation of its own and links it with `PHOSPHOR_LIBS_INSTALLED`. The libraries are 0.x with an unstable ABI and use Qt
private APIs, so a separate library package would only add a rebuild of every app on most library releases. Each library
repo still has its own semver tags (workspace#40). Library packages come when a library reaches 1.0 or an outside
consumer needs one.

1. Move PlasmaZones' release and rebuild-watch workflows and its release recipes here, and delete them from
   PlasmaZones in the same change (workspace#43). The recipes keep bundling the pinned library archives. The
   test: PlasmaZones 3.6.0 published entirely from this repository. The next PlasmaZones releases are 3.x. 4.0 is
   the release with the settings app changes.
2. `graph.yml` names who depends on whom, and the rebuild watch rebuilds the dependents of a KWin release and of
   each Qt minor release (workspace#44). A library release reaches an app through a pin bump in the app.
3. The CI images with the system dependencies installed, for the apps' pull request CI (workspace#42).
4. After step 1, the distribution packages move to the openSUSE Build Service, one format at a time (workspace#54):
   Fedora, openSUSE, Debian, Ubuntu and an Arch binary repository. OBS rebuilds a package when KWin or Qt changes
   in its distribution, which replaces the rebuild watch. The AUR source package and the Nix flake stay as they are.

PlasmaZones moves onto the shared C++ CI in the same phase (workspace#45).

## Layout

```
plasmazones/                          — the recipes of PlasmaZones
  arch/                               — PKGBUILD (AUR plasmazones), PKGBUILD.bin, PKGBUILD.git, the pacman hook
  debian/                             — the Debian recipe, built in CI and on OBS
  rpm/                                — plasmazones.spec, built in CI, on OBS and on COPR
  obs/                                — the OBS source service and generate-dsc.sh
  local-install/                      — install.sh and uninstall.sh of the release tarball, and web-install.sh
  generate-changelog.sh               — the Debian and RPM changelogs and the release notes, from CHANGELOG.md
  retarget-tree-recipes.sh            — points the recipes of a 3.5.x tag at phosphorworks/PlasmaZones
afterglow/                            — the recipes of Afterglow
  arch/                               — PKGBUILD (AUR source + OBS Arch_Extra), PKGBUILD.git, update-aur.sh
  debian/                             — the Debian recipe, built in CI and on OBS
  rpm/                                — afterglow.spec and afterglow-rpmlintrc
  obs/                                — the OBS source service and generate-dsc.sh
  generate-changelog.sh               — the Debian and RPM changelogs and release notes, from CHANGELOG.md
  smoke-test.sh                       — checks the installed package: libraries, run paths, static aglow, startup
lambent/                              — the build-only recipes of Lambent
  arch/PKGBUILD                       — the Arch recipe
  debian/                             — the Debian recipe
  rpm/                                — the RPM recipe
  smoke-test.sh                       — checks the installed package: libraries, run paths, the program starts
phosphor/                             — the build-only recipes of Phosphor
  arch/PKGBUILD                       — the Arch recipe
  debian/                             — the Debian recipe
  rpm/                                — the RPM recipe
  smoke-test.sh                       — checks the installed package: libraries, run paths, session files, --version
.github/workflows/
  plasmazones-release.yml             — builds and publishes a PlasmaZones tag
  afterglow-release.yml               — builds and publishes an Afterglow tag (and runs dry runs with build_only / PR)
  rebuild-watch.yml                   — finds the packages whose KWin or Qt moved, and rebuilds them
  plasmazones-recipes.yml             — checks the recipes against PlasmaZones
  app-packages.yml                    — builds the packages of Lambent and Phosphor, and publishes nothing
  cache-cleanup.yml                   — deletes the compiler caches no release run restores
graph.yml                             — the packages, the channels, and the KWin and Qt versions they depend on
tools/rebuild-plan.py                 — the plan of the rebuild watch, from graph.yml, the probes and the baselines
tools/test_rebuild_plan.py            — its tests
tools/recipe-pins.py                  — writes the archives that an app tree pins into its recipes
tools/test_recipe_pins.py             — its tests
```

The Nix recipe and modules of each app stay in the app, beside the flake that imports them. The COPR
package builds from a webhook on PlasmaZones: its `.copr/Makefile` takes `plasmazones/rpm/plasmazones.spec` and
`plasmazones/generate-changelog.sh` from this repository.

### The release workflow

| Trigger | What runs |
| --- | --- |
| `repository_dispatch` of type `plasmazones-release`, with `client_payload.tag` | The release of that tag. PlasmaZones' `release-dispatch.yml` sends it when a `v*` tag is pushed. |
| `workflow_dispatch` with `tag` (and `pkgrel` for a mutable release) | The release of that tag, by hand or from the rebuild watch, which publishes a rebuild when KWin or Qt moved. |
| `workflow_dispatch` with `tag` and `build_only` | Every package build of that tag. Nothing is published. |
| `workflow_dispatch` with `warm_cache`, and the nightly schedule | Every package build from PlasmaZones' default branch, to keep the compiler caches fresh. Nothing is published. |
| `pull_request` that changes the workflow or `plasmazones/` | Every package build, the Nix build and the release job up to "Create Release", from the PlasmaZones branch of the same name when there is one and from the default branch otherwise. Nothing is published. |

Each job checks out PlasmaZones at the tag and copies `plasmazones/` of this repository to `packaging/` in that tree,
so the recipes run with the same paths as in the source tree of the package. Then `tools/recipe-pins.py` writes the
archives that `cmake/PlasmaZonesDependencies.cmake` of that tree pins, and those of its phosphor-libs commit, into the
recipes. So each tag builds and publishes with its own pins, also a tag of a release branch, and the AUR PKGBUILD and
`.SRCINFO` and the OBS spec name the archives of the tag. A tree that already has
`packaging/rpm/plasmazones.spec` keeps its own recipes. A dispatch from a tag push for a
revision tag (`v<version>-r<N>`) is a no-op: the rebuild watch cuts that tag and starts the run that ships it.

The release job attaches `kwin-baseline.json` to each release: the KWin and the Qt version of each channel that the
packages were built against. The rebuild watch reads it from the latest release.

### The rebuild watch

`graph.yml` names each package, the triggers that it depends on (KWin, Qt), and the channels (distributions) that the
watch probes. A KWin version counts as moved on any change, because the KWin effect plugin holds the exact version. A
Qt version counts as moved on a new minor version, because the apps and the libraries use Qt private APIs. A package
that does not depend on a trigger is never rebuilt for it. A library is not a trigger: a library release reaches an
app through a pin bump in the app. The `libraries` of each package must be the phosphor-works archives that its app
pins, which the watch checks.

| Run of `rebuild-watch.yml` | What it does |
| --- | --- |
| Schedule (every 6 hours), or `workflow_dispatch` with no input | For a package with releases (PlasmaZones) whose trigger moved: cuts the revision tag `v<version>-r<N>` at the commit of the latest release (when the release is immutable) or raises `pkgrel`, and starts the release workflow for it, which publishes the rebuild. For a package with no release (Lambent, Afterglow, Phosphor) whose trigger moved since the previous run: starts `app-packages.yml`, which publishes nothing. |
| `pull_request` that changes the watch, `graph.yml` or `tools/rebuild-plan.py`, or `workflow_dispatch` with `dry_run` | Runs the tests of the plan, probes, compares and prints the plan. Starts nothing. |
| `workflow_dispatch` with `publish` set to a package | The same rebuild for that one package, by hand, when a trigger of it moved. |

A rebuild republishes the latest version as a new package revision, so it needs no word from the owner. A new
version (a new `vX.Y.Z`) is released only when the owner tags it.

### Secrets

The release secrets are organization secrets of phosphorworks, shared with the PlasmaZones and packaging
repositories, so each value is set once. GitHub never shows a value again: set one from its source with
`gh secret set <NAME> --org phosphorworks --repos PlasmaZones,packaging`.

| Secret | Used by | Access |
| --- | --- | --- |
| `RELEASE_TAG_TOKEN` | packaging, PlasmaZones | Token with Contents and Workflows write on phosphorworks/PlasmaZones, and Contents write on phosphorworks/packaging. The release job makes the GitHub release with it, the rebuild watch cuts revision tags with it when the owner publishes a rebuild, and PlasmaZones' release dispatch starts the release with it. |
| `AUR_SSH_PRIVATE_KEY` | packaging | The private SSH key (not the `.pub` file) of the AUR account that maintains `plasmazones` and `plasmazones-bin`. |
| `OBS_USERNAME`, `OBS_PASSWORD` | packaging | The build.opensuse.org account of `home:fuddlesworth`. |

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
Tumbleweed with `rpmlint`, Arch, Nix, plus release assembly and OBS/AUR staging checks). A pull request touching it or
`afterglow/`, or a `workflow_dispatch` with `build_only=true` or `warm_cache=true`, runs the full dry-run pipeline and
publishes nothing.

`app-packages.yml` builds the recipes of Lambent and Phosphor on Debian testing, Fedora 44 and Arch, from each app's
default branch or from the branch of the same name in a change set. It installs each package in a clean container and
runs `smoke-test.sh`, and it builds the Nix package of each flake, which runs the tests. It publishes nothing: each
package is a workflow artifact.

Do not run `plasmazones-release.yml` without `build_only` or `warm_cache` to test a change, and do not run
`rebuild-watch.yml` without `dry_run`: both publish. A pull request that changes the release workflow or a recipe
builds every package and publishes nothing. Open it with the same branch name as a PlasmaZones branch to build that
branch. A pull request that changes the rebuild watch runs it with nothing started. Use `dry_run` of the rebuild
watch to see what it would do. Run the tests of the plan with `python3 -I tools/test_rebuild_plan.py` (they need
PyYAML).

## Rules

### Rules for recipes

- A recipe names no archive that the app pins. It has a `# pinned-archives: <kind>` marker line in place of the
  archives, and `tools/recipe-pins.py` replaces it before a build or a publish (the kinds are in the script). A pin
  bump in an app needs no change here. `PKGBUILD.git` downloads the archives in `prepare()` with the fetch script of
  the app, because it builds a commit that is not known before the clone.
- A recipe change that needs a change in the app (a new file in `debian/copyright`) is a change set: the
  same branch name here and in the app.
- Formats: rpm (COPR), deb, Arch (a split PKGBUILD for the release, three `-git` PKGBUILDs) and Nix (an overlay).
- The settings app of PlasmaZones loads two control modules from `<Qt plugin dir>/phosphor-works/control/`, and
  reads its translations in `share/phosphor-works/plasmazones/translations/` and the host file
  `share/phosphor-works/placement-hosts/plasmazones.json`. A missing file shows as a missing page, not as an error.
  Thus each recipe that builds PlasmaZones fails when one of them is missing, or when a module has another run path
  than `$ORIGIN/../../../../phosphor-works/plasmazones`. The 3.6 line builds no control modules, so a recipe checks
  them only in a tree that has `settings/modules/plasmazones/CMakeLists.txt`, and says so when it skips them. The RPM
  spec also lists them only in such a tree. The CI build of Arch and the release tarball run the check of
  `arch/PKGBUILD`, and `PKGBUILD.bin` copies the checked tarball.
- The COPR package of PlasmaZones still clones `github.com/fuddlesworth/PlasmaZones`. Fix its clone URL in COPR's
  package settings to `https://github.com/phosphorworks/PlasmaZones`.
