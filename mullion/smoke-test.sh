#!/bin/bash
# SPDX-FileCopyrightText: 2026 Phosphor Works Team
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Checks an installed Mullion package: mullion finds every library that it
# links, MullionCore and the Phosphor libraries come from the private directory
# of Mullion, desktop and AppStream metadata, icons and license texts exist, no
# host-owned files or headers are installed, and mullion prints its version.
# .github/workflows/app-packages.yml runs it after it installs the package.

set -euo pipefail

path="$(command -v mullion)"
# The output first, then grep: grep -q ends early, and under pipefail the
# SIGPIPE of ldd would fail the pipeline.
libs="$(ldd "$path")"
if grep 'not found' <<<"$libs"; then
    echo "::error::mullion does not find a library that it links" >&2
    exit 1
fi
if ! grep -q '/phosphor-works/mullion/libMullionCore\.so' <<<"$libs"; then
    echo "::error::mullion loads no libMullionCore from the private directory of Mullion" >&2
    echo "$libs" >&2
    exit 1
fi
if ! grep -q '/phosphor-works/mullion/libPhosphor' <<<"$libs"; then
    echo "::error::mullion loads no Phosphor library from the private directory of Mullion" >&2
    echo "$libs" >&2
    exit 1
fi
if grep -E 'lib(Kirigami|Qt6Widgets)' <<<"$libs"; then
    echo "::error::mullion links Kirigami or Qt6Widgets at run time" >&2
    exit 1
fi
if command -v readelf >/dev/null; then
    while IFS= read -r obj; do
        needed="$(readelf -d "$obj")"
        if grep -E 'NEEDED.*lib(Kirigami|Qt6Widgets|Qt6DBus)' <<<"$needed"; then
            echo "::error::$obj directly links Kirigami, Qt6Widgets, or Qt6DBus" >&2
            exit 1
        fi
    done < <(printf '%s\n' "$path"; awk '/\/phosphor-works\/mullion\/lib[^ ]+\.so/ { print $3 }' <<<"$libs")
fi

for asset in \
    /usr/share/applications/org.phosphor_works.Mullion.desktop \
    /usr/share/metainfo/org.phosphor_works.Mullion.metainfo.xml \
    /usr/share/icons/hicolor/scalable/apps/org.phosphor_works.Mullion.svg \
    /usr/share/icons/hicolor/128x128/apps/org.phosphor_works.Mullion.png \
    /usr/share/icons/hicolor-light/scalable/apps/org.phosphor_works.Mullion.svg \
    /usr/share/icons/hicolor-light/128x128/apps/org.phosphor_works.Mullion.png; do
    if [[ ! -f "$asset" ]]; then
        echo "::error::missing installed asset $asset" >&2
        exit 1
    fi
done

# The license texts of Mullion, its branding icons, bundled third-party code,
# and the bundled fonts, which the OFL requires in each copy.
for lic in \
    GPL-3.0-or-later.txt \
    LGPL-2.1-or-later.txt \
    CC0-1.0.txt \
    CC-BY-SA-4.0.txt \
    LICENSE.jsoncons \
    LICENSE.wayland-protocols \
    LICENSE.Manrope \
    LICENSE.JetBrainsMono; do
    if [[ ! -s "/usr/share/licenses/mullion/$lic" ]]; then
        echo "::error::missing license text /usr/share/licenses/mullion/$lic" >&2
        exit 1
    fi
done

# Mullion must ship no headers, no placement control module, and no host-owned
# placement data trees.
if command -v rpm >/dev/null && rpm -q mullion >/dev/null 2>&1; then
    files="$(rpm -ql mullion)"
elif command -v dpkg >/dev/null; then
    files="$(dpkg -L mullion)"
else
    files="$(pacman -Qlq mullion)"
fi
if grep -E '(^/usr/include/|/placement\.so$|/usr/share/phosphor-works/(algorithms|layouts|scrolling-templates)/)' <<<"$files"; then
    echo "::error::mullion package ships conflicting headers, placement.so, or host placement data" >&2
    exit 1
fi

QT_QPA_PLATFORM=offscreen mullion --version
