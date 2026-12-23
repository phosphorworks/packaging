#!/bin/bash
# SPDX-FileCopyrightText: 2026 Phosphor Works Team
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Checks an installed Lambent package: each program finds every library that
# it links, the Phosphor libraries come from the private directory of Lambent,
# and lambent starts and prints its version. .github/workflows/app-packages.yml
# runs it after it installs the package.

set -euo pipefail

for program in lambent lambentctl; do
    path="$(command -v "$program")"
    # The output first, then grep: grep -q ends early, and under pipefail the
    # SIGPIPE of ldd would fail the pipeline.
    libs="$(ldd "$path")"
    if grep 'not found' <<<"$libs"; then
        echo "::error::$program does not find a library that it links" >&2
        exit 1
    fi
    if ! grep -q '/phosphor-works/lambent/libPhosphor' <<<"$libs"; then
        echo "::error::$program loads no Phosphor library from the private directory of Lambent" >&2
        echo "$libs" >&2
        exit 1
    fi
done

# The license texts of the bundled fonts, which the OFL requires in each copy.
for font in Manrope JetBrainsMono; do
    if [[ ! -s "/usr/share/licenses/lambent/LICENSE.$font" ]]; then
        echo "::error::missing the license text of the font $font" >&2
        exit 1
    fi
done

QT_QPA_PLATFORM=offscreen lambent --version
