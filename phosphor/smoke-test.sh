#!/bin/bash
# SPDX-FileCopyrightText: 2026 Phosphor Works Team
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Checks an installed Phosphor package: each program finds every library that
# it links, the Phosphor libraries come from the private directory of Phosphor,
# session files and placement control module exist, and phosphor and
# phosphorctl print their versions. .github/workflows/app-packages.yml runs it
# after it installs the package.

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
    /usr/lib/systemd/user/phosphor-session.target; do
    if [[ ! -f "$asset" ]]; then
        echo "::error::missing installed asset $asset" >&2
        exit 1
    fi
done

placement_module=""
for candidate in \
    /usr/lib/qt6/plugins/phosphor-works/control/placement.so \
    /usr/lib64/qt6/plugins/phosphor-works/control/placement.so \
    /usr/lib/*/qt6/plugins/phosphor-works/control/placement.so; do
    if [[ -f "$candidate" ]]; then
        placement_module="$candidate"
        break
    fi
done
if [[ -z "$placement_module" ]]; then
    echo "::error::missing installed placement control module placement.so" >&2
    exit 1
fi
module_libs="$(ldd "$placement_module")"
if grep 'not found' <<<"$module_libs"; then
    echo "::error::$placement_module does not find a library that it links" >&2
    exit 1
fi
if ! grep -q '/phosphor-works/phosphor/libPhosphor' <<<"$module_libs"; then
    echo "::error::$placement_module loads no Phosphor library from the private directory of Phosphor" >&2
    echo "$module_libs" >&2
    exit 1
fi

phosphor --version
phosphorctl --version
