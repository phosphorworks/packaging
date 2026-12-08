#!/bin/bash
# SPDX-FileCopyrightText: 2026 Phosphor Works Team
# SPDX-License-Identifier: GPL-3.0-or-later
#
# retarget-tree-recipes.sh DIR
#
# Points the recipes that a 3.5.x tag carries at packaging/ (DIR) at the
# repository where PlasmaZones is now. Those recipes name
# github.com/fuddlesworth/PlasmaZones, which no longer redirects, so a package
# that downloads from that URL (the AUR plasmazones-bin, the tag archive of the
# AUR plasmazones and of the RPM) fails with 404. The tag and its release
# assets are at github.com/phosphor-works/PlasmaZones. The COPR project
# fuddlesworth/PlasmaZones and the OBS project home:fuddlesworth keep their
# names. plasmazones-release.yml runs this on a tree that carries its own
# recipes, and fails when an old URL is left.

set -euo pipefail

dir="${1:?usage: retarget-tree-recipes.sh DIR}"
old='(github\.com/|github:|raw\.githubusercontent\.com/)fuddlesworth/PlasmaZones'
files="$(grep -rlE "$old|REPO=\"fuddlesworth/PlasmaZones\"" "$dir" || true)"
if [[ -n "$files" ]]; then
    while IFS= read -r f; do
        sed -i -E "s#$old#\\1phosphor-works/PlasmaZones#g; s#REPO=\"fuddlesworth/PlasmaZones\"#REPO=\"phosphorworks/PlasmaZones\"#g" "$f"
        echo "Retargeted $f"
    done <<<"$files"
fi
if grep -rnE "$old|REPO=\"fuddlesworth/PlasmaZones\"" "$dir"; then
    echo "Error: the recipes in $dir still name fuddlesworth/PlasmaZones" >&2
    exit 1
fi
