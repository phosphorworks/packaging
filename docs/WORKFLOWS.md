<!-- SPDX-FileCopyrightText: 2026 Phosphor Works Team -->
<!-- SPDX-License-Identifier: GPL-3.0-or-later -->

# Packaging workflows and secrets

This page describes the GitHub Actions workflows, rebuild watch and organization secrets of the packaging repository
for maintainers.

## Workflow and tool files

| Path | Purpose |
| --- | --- |
| `.github/workflows/plasmazones-release.yml` | Builds and publishes a PlasmaZones tag |
| `.github/workflows/afterglow-release.yml` | Builds and publishes an Afterglow tag, and runs dry runs with `build_only` or pull requests |
| `.github/workflows/rebuild-watch.yml` | Finds packages whose KWin or Qt trigger moved, and rebuilds them |
| `.github/workflows/plasmazones-recipes.yml` | Checks the recipes against PlasmaZones |
| `.github/workflows/app-packages.yml` | Builds the packages of Lambent, Phosphor, Mullion, Lanthorn, Facet and phosphor-mode-scrolling and publishes nothing |
| `.github/workflows/facet-packages.yml` | Builds the packages of Facet (and optionally phosphor-mode-scrolling) for `app-packages.yml` and `afterglow-release.yml`, which install them next to the packages of the apps. Publishes nothing |
| `.github/workflows/ci-images.yml` | Builds and publishes the CI container images from `images/` |
| `.github/workflows/cache-cleanup.yml` | Deletes compiler caches that no release run restores |
| `graph.yml` | Lists packages, channels, and KWin and Qt versions that each package depends on |
| `tools/rebuild-plan.py`, `tools/test_rebuild_plan.py` | Computes the rebuild plan from `graph.yml`, probes and baselines, with its tests |
| `tools/watch-state.py`, `tools/test_watch_state.py` | Reads the versions that the previous run of the rebuild watch saved, with its tests |
| `tools/recipe-pins.py`, `tools/test_recipe_pins.py` | Writes the archives that an app tree pins into its recipes, with its tests |

## Release workflow

| Trigger | What runs |
| --- | --- |
| `repository_dispatch` of type `plasmazones-release`, with `client_payload.tag` | Releases that tag. PlasmaZones' `release-dispatch.yml` sends it on every `v*` tag push. |
| `workflow_dispatch` with `tag` (and `pkgrel` for a mutable release) | Releases that tag, by hand or from the rebuild watch when KWin or Qt moves. |
| `workflow_dispatch` with `tag` and `build_only` | Runs every package build of that tag and publishes nothing. |
| `workflow_dispatch` with `warm_cache`, and the nightly schedule | Runs every package build from PlasmaZones' default branch to keep compiler caches fresh. Publishes nothing. |
| `pull_request` that changes the workflow or `plasmazones/` | Runs every package build, the Nix build and the release job up to "Create Release". Uses the matching PlasmaZones branch or the default branch, and publishes nothing. |

Each job checks out PlasmaZones at the tag and copies `plasmazones/` from this repository to `packaging/` in that
tree. The recipes then run with the same paths as in the source tree of the package. Next, `tools/recipe-pins.py`
writes the archives pinned by `cmake/PlasmaZonesDependencies.cmake` and its phosphor-libs commit into the recipes.

The Debian, Fedora, openSUSE and Arch jobs install the package that they built and run `plasmazones/smoke-test.sh`. A
package that fails the test stops the release.

Each tag builds and publishes with its own pins, including tags on a release branch. The AUR `PKGBUILD`, `.SRCINFO`
and OBS spec name the archives of that tag. A tree that already holds `packaging/rpm/plasmazones.spec` keeps its own
recipes. A dispatch from a revision tag push (`v<version>-r<N>`) is a no-op because the rebuild watch cuts that tag
and starts the release run.

The release job attaches `kwin-baseline.json` to each release. It records the KWin and Qt versions of each channel
that the packages built against. The rebuild watch reads that file from the latest release.

## Rebuild watch

`graph.yml` names each package, its triggers (KWin and Qt) and the channels that the watch probes. A KWin version
counts as moved on any change because the KWin effect plugin holds the exact version. A Qt version counts as moved on
a new minor version because the apps and libraries use Qt private APIs.

Lambent uses the trigger `qt-exact` in place of `qt`. It counts each new Qt version, such as 6.12.1 to 6.12.2. Lambent
reads a private member of a Qt class for a drag from another window. It refuses that drag when it runs with another Qt
version than the one of its build. The Debian package depends on the exact private ABI of Qt, so Debian holds a Qt
update back until the rebuild. The Arch and Fedora packages do not hold a patch release back. An exact dependency
there would stop the system update of the user.

When Lambent gets its first release, its baseline must record the full Qt version of each channel as `qt-exact`. A
channel that the baseline leaves out reads as moved in every run.

A package that does not depend on a trigger never rebuilds for it. A library is not a trigger because a library
release reaches an app through a pin bump. The watch verifies that the `libraries` of each package match the
phosphor-works archives pinned by its app.

| Run of `rebuild-watch.yml` | What it does |
| --- | --- |
| Schedule (every 6 hours), or `workflow_dispatch` with no input | For a released package (PlasmaZones) whose trigger moved, cuts `v<version>-r<N>` (or raises `pkgrel`) and starts the release workflow. For an unreleased package whose trigger moved, starts its build workflow for that package only (`app-packages.yml` for Lambent, Phosphor, Mullion, Lanthorn, Facet and phosphor-mode-scrolling, `afterglow-release.yml` for Afterglow) and publishes nothing. |
| `pull_request` that changes the watch, `graph.yml`, `tools/rebuild-plan.py` or `tools/watch-state.py`, or `workflow_dispatch` with `dry_run` | Runs the plan tests, probes channels, compares versions and prints the plan. Starts nothing. |
| `workflow_dispatch` with `publish` set to a package | Runs the same rebuild for that one package by hand when its trigger moved. |

A run on the schedule or with no input saves the versions that it saw as the artifact `rebuild-watch-state`, which
GitHub keeps for 90 days. It does so after it started the builds of the unreleased packages. The next run compares
these packages with the newest artifact of a run on `main`:

- When there is none, the run gives a warning and starts with the present versions.
- When GitHub does not give it, the run fails. The next run tries again.
- When its content is broken, each run fails and names the run that saved it. Delete that artifact, and the watch uses
  the one before it.

A run that fails there also rebuilds no released package. The same holds for a run that cannot start a build. It saves
nothing, so the next run starts the build again.

A rebuild republishes the latest version as a new package revision, so it needs no action from the owner. A new
version (`vX.Y.Z`) releases only when the owner tags it.

## Secrets

The release secrets are organization secrets of `phosphorworks`, shared with the `PlasmaZones` and `packaging`
repositories so each value is set once. GitHub never shows a value again. Set a secret from its source with
`gh secret set <NAME> --org phosphorworks --repos PlasmaZones,packaging`.

| Secret | Used by | Access |
| --- | --- | --- |
| `RELEASE_TAG_TOKEN` | `packaging`, `PlasmaZones` | Token with Contents and Workflows write on `phosphorworks/PlasmaZones` and Contents write on `phosphorworks/packaging`. Used to create GitHub releases, cut revision tags and dispatch releases. |
| `AUR_SSH_PRIVATE_KEY` | `packaging` | Private SSH key (not the `.pub` file) of the AUR account that maintains `plasmazones` and `plasmazones-bin`. |
| `OBS_USERNAME`, `OBS_PASSWORD` | `packaging` | Credentials of the `build.opensuse.org` account `home:fuddlesworth`. |
