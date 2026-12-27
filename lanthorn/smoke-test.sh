#!/bin/bash
# SPDX-FileCopyrightText: 2026 Phosphor Works Team
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Checks an installed Lanthorn package: lanthorn and its embedded layer-shell
# plugin find every library that they link, LanthornCore and the Phosphor
# libraries come from the private directory of Lanthorn, desktop and AppStream
# metadata, icons and license notices exist, no headers or CMake files are
# installed, and lanthorn prints its version.
# .github/workflows/app-packages.yml runs it after it installs the package.

set -euo pipefail

path="$(command -v lanthorn)"
# The output first, then grep: grep -q ends early, and under pipefail the
# SIGPIPE of ldd would fail the pipeline.
libs="$(ldd "$path")"
if grep 'not found' <<<"$libs"; then
    echo "::error::lanthorn does not find a library that it links" >&2
    exit 1
fi
if ! grep -q '/phosphor-works/lanthorn/libLanthornCore\.so\.0' <<<"$libs"; then
    echo "::error::lanthorn loads no libLanthornCore.so.0 from the private directory of Lanthorn" >&2
    echo "$libs" >&2
    exit 1
fi
if ! grep -q '/phosphor-works/lanthorn/libPhosphor' <<<"$libs"; then
    echo "::error::lanthorn loads no Phosphor library from the private directory of Lanthorn" >&2
    echo "$libs" >&2
    exit 1
fi
if grep -E 'lib(Kirigami|Qt6Widgets)' <<<"$libs"; then
    echo "::error::lanthorn links Kirigami or Qt6Widgets at run time" >&2
    exit 1
fi

plugin=""
for candidate in \
    /usr/lib/phosphor-works/lanthorn/plugins/wayland-shell-integration/phosphorwayland-qpa.so \
    /usr/lib64/phosphor-works/lanthorn/plugins/wayland-shell-integration/phosphorwayland-qpa.so \
    /usr/lib/*/phosphor-works/lanthorn/plugins/wayland-shell-integration/phosphorwayland-qpa.so; do
    if [[ -f "$candidate" ]]; then
        plugin="$candidate"
        break
    fi
done
if [[ -z "$plugin" ]]; then
    echo "::error::missing installed layer-shell plugin phosphorwayland-qpa.so" >&2
    exit 1
fi
plugin_libs="$(ldd "$plugin")"
if grep 'not found' <<<"$plugin_libs"; then
    echo "::error::$plugin does not find a library that it links" >&2
    exit 1
fi
plugin_wayland="$(awk '$1 == "libPhosphorWayland.so.0" && $2 == "=>" { print $3 }' <<<"$plugin_libs")"
if [[ -z "$plugin_wayland" ]] || ! grep -q '/phosphor-works/lanthorn/libPhosphorWayland\.so\.0' <<<"$(realpath "$plugin_wayland")"; then
    echo "::error::$plugin loads no libPhosphorWayland.so.0 from the private directory of Lanthorn" >&2
    echo "$plugin_libs" >&2
    exit 1
fi

for asset in \
    /usr/share/applications/org.phosphor_works.Lanthorn.desktop \
    /usr/share/metainfo/org.phosphor_works.Lanthorn.metainfo.xml \
    /usr/share/icons/hicolor/scalable/apps/org.phosphor_works.Lanthorn.svg \
    /usr/share/icons/hicolor/128x128/apps/org.phosphor_works.Lanthorn.png \
    /usr/share/icons/hicolor-light/scalable/apps/org.phosphor_works.Lanthorn.svg \
    /usr/share/icons/hicolor-light/128x128/apps/org.phosphor_works.Lanthorn.png; do
    if [[ ! -f "$asset" ]]; then
        echo "::error::missing installed asset $asset" >&2
        exit 1
    fi
done

# The notices of bundled third-party code and fonts that CMake installs into
# the license directory of the app.
for lic in \
    LICENSE.jsoncons \
    LICENSE.wayland-protocols \
    LICENSE.Manrope \
    LICENSE.JetBrainsMono; do
    if [[ ! -s "/usr/share/licenses/lanthorn/$lic" ]]; then
        echo "::error::missing license notice /usr/share/licenses/lanthorn/$lic" >&2
        exit 1
    fi
done

# Lanthorn must ship no headers or CMake package files.
if command -v rpm >/dev/null && rpm -q lanthorn >/dev/null 2>&1; then
    files="$(rpm -ql lanthorn)"
elif command -v dpkg >/dev/null; then
    files="$(dpkg -L lanthorn)"
else
    files="$(pacman -Qlq lanthorn)"
fi
if grep -E '(^/usr/include/|/cmake/)' <<<"$files"; then
    echo "::error::lanthorn package ships development headers or CMake files" >&2
    exit 1
fi

QT_QPA_PLATFORM=offscreen lanthorn --version
