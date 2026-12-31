#!/bin/bash
# SPDX-FileCopyrightText: 2026 Phosphor Works Team
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Checks an installed Afterglow package: each dynamic program and the control
# module find every library that they link, their Phosphor libraries come from
# the private directory of Afterglow, aglow is static, and afterglow starts and
# prints its version.
# .github/workflows/afterglow-release.yml runs it after it installs the
# package.

set -euo pipefail

# The settings pages for Facet. Debian has a folder of its own for the
# architecture.
control_module=""
for candidate in \
    /usr/lib/qt6/plugins/phosphor-works/control/afterglow.so \
    /usr/lib64/qt6/plugins/phosphor-works/control/afterglow.so \
    /usr/lib/*/qt6/plugins/phosphor-works/control/afterglow.so; do
    if [[ -f "$candidate" ]]; then
        control_module="$candidate"
        break
    fi
done
if [[ -z "$control_module" ]]; then
    echo "::error::missing the control module afterglow.so" >&2
    exit 1
fi

programs=()
for name in afterglow aglow-mux; do
    if ! path="$(command -v "$name")"; then
        echo "::error::missing the program $name" >&2
        exit 1
    fi
    programs+=("$path")
done

for program in "${programs[@]}" "$control_module"; do
    # The output first, then grep: grep -q ends early, and under pipefail the
    # SIGPIPE of ldd would fail the pipeline.
    libs="$(ldd "$program")"
    if grep 'not found' <<<"$libs"; then
        echo "::error::$program does not find a library that it links" >&2
        exit 1
    fi
    # Each one links Phosphor libraries, and all of them must be the private
    # copies.
    phosphor="$(grep 'libPhosphor' <<<"$libs" || true)"
    if [[ -z "$phosphor" ]] || grep -v '=> [^ ]*/phosphor-works/afterglow/libPhosphor' <<<"$phosphor"; then
        echo "::error::$program does not load its Phosphor libraries from the private directory of Afterglow" >&2
        echo "$libs" >&2
        exit 1
    fi
done
# aglow is a static PIE: ldd prints "statically linked" and lists no library.
if ! grep -q 'statically linked\|not a dynamic executable' <<<"$(ldd "$(command -v aglow)" 2>&1)"; then
    echo "::error::aglow is not a static program" >&2
    ldd "$(command -v aglow)" >&2
    exit 1
fi

# The license texts of the bundled fonts, which the OFL requires in each copy.
for font in Manrope JetBrainsMono; do
    if [[ ! -s "/usr/share/licenses/afterglow/LICENSE.$font" ]]; then
        echo "::error::missing the license text of the font $font" >&2
        exit 1
    fi
done

QT_QPA_PLATFORM=offscreen afterglow --version
