#!/bin/bash
# SPDX-FileCopyrightText: 2026 Phosphor Works Team
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Checks an installed Phosphor package: each program finds every library that
# it links, the Phosphor libraries come from the private directory of Phosphor,
# session files and control modules exist, and phosphor and phosphorctl print
# their versions. .github/workflows/app-packages.yml runs it after it installs
# the package.

set -euo pipefail

for program in phosphor phosphorctl; do
    path="$(command -v "$program")"
    # The output first, then grep: grep -q ends early, and under pipefail the
    # SIGPIPE of ldd would fail the pipeline.
    libs="$(ldd "$path")"
    if grep 'not found' <<<"$libs"; then
        echo "::error::$program does not find a library that it links" >&2
        exit 1
    fi
    if ! grep -q '/phosphor-works/phosphor/libPhosphor' <<<"$libs"; then
        echo "::error::$program loads no Phosphor library from the private directory of Phosphor" >&2
        echo "$libs" >&2
        exit 1
    fi
done

for asset in \
    /usr/share/wayland-sessions/phosphor.desktop \
    /usr/share/xdg-desktop-portal/phosphor-portals.conf \
    /usr/share/phosphor-works/placement-hosts/phosphor.json \
    /usr/share/icons/Phosphor/index.theme \
    /usr/share/icons/Phosphor/cursors/default \
    /usr/share/icons/Phosphor-Light/index.theme \
    /usr/share/icons/Phosphor-Light/cursors/default \
    /usr/lib/systemd/user/phosphor-session.target; do
    if [[ ! -f "$asset" ]]; then
        echo "::error::missing installed asset $asset" >&2
        exit 1
    fi
done

for module_name in placement.so phosphor.so; do
    control_module=""
    for candidate in \
        "/usr/lib/qt6/plugins/phosphor-works/control/$module_name" \
        "/usr/lib64/qt6/plugins/phosphor-works/control/$module_name" \
        /usr/lib/*/qt6/plugins/phosphor-works/control/"$module_name"; do
        if [[ -f "$candidate" ]]; then
            control_module="$candidate"
            break
        fi
    done
    if [[ -z "$control_module" ]]; then
        echo "::error::missing installed control module $module_name" >&2
        exit 1
    fi
    module_libs="$(ldd "$control_module")"
    if grep 'not found' <<<"$module_libs"; then
        echo "::error::$control_module does not find a library that it links" >&2
        exit 1
    fi
    if ! grep -q '/phosphor-works/phosphor/libPhosphor' <<<"$module_libs"; then
        echo "::error::$control_module loads no Phosphor library from the private directory of Phosphor" >&2
        echo "$module_libs" >&2
        exit 1
    fi
done

# The license texts of the bundled fonts, which the OFL requires in each copy.
for font in Manrope JetBrainsMono; do
    if [[ ! -s "/usr/share/licenses/phosphor/LICENSE.$font" ]]; then
        echo "::error::missing the license text of the font $font" >&2
        exit 1
    fi
done

phosphor --version
phosphorctl --version
