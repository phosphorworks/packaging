#!/bin/bash
# SPDX-FileCopyrightText: 2026 Phosphor Works Team
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Checks an installed Afterglow package: each dynamic program finds every
# library that it links, the Phosphor libraries come from the private
# directory of Afterglow, aglow is static, and afterglow starts and prints its
# version. .github/workflows/app-packages.yml runs it after it installs the
# package.

set -euo pipefail

for program in afterglow aglow-mux; do
    path="$(command -v "$program")"
    # The output first, then grep: grep -q ends early, and under pipefail the
    # SIGPIPE of ldd would fail the pipeline.
    libs="$(ldd "$path")"
    if grep 'not found' <<<"$libs"; then
        echo "::error::$program does not find a library that it links" >&2
        exit 1
    fi
done
if ! grep -q '/phosphor-works/afterglow/libPhosphor' <<<"$(ldd "$(command -v afterglow)")"; then
    echo "::error::afterglow loads no Phosphor library from the private directory of Afterglow" >&2
    ldd "$(command -v afterglow)" >&2
    exit 1
fi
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
