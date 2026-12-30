#!/bin/bash
# SPDX-FileCopyrightText: 2026 Phosphor Works Team
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Checks installed facet and phosphor-placement-settings packages:
# - facet finds every library that it links, loads libPhosphorControl from its
#   private directory, and links no engine or placement libraries;
# - placement.so, placement-snapping.so, placement-tiling.so, and
#   placement-scrolling.so exist, have the $ORIGIN/../../../../phosphor-works/facet
#   run path, and find every library that they link;
# - installed package metadata for facet and phosphor-placement-settings
#   provides the exact facet-abi capabilities matching facet-abi.txt and
#   placement-abi.txt;
# - desktop entry, metainfo, icons, translations, ABI manifests, and license
#   texts/notices exist, and neither package ships /usr/include/;
# - facet prints its version and passes --check-pages with placement.so loaded.
# .github/workflows/app-packages.yml runs it after installing both packages.

set -euo pipefail

normalize_repo() {
    printf '%s' "$1" \
        | sed -E 's/([a-z0-9])([A-Z])/\1-\2/g; s/([A-Z]+)([A-Z][a-z])/\1-\2/g' \
        | tr '[:upper:]' '[:lower:]'
}

path="$(command -v facet)"
# Capture ldd output first: grep -q exits early and SIGPIPE fails under pipefail.
libs="$(ldd "$path")"
if grep 'not found' <<<"$libs"; then
    echo "::error::facet does not find a library that it links" >&2
    exit 1
fi
if ! grep -q '/phosphor-works/facet/libPhosphorControl\.so' <<<"$libs"; then
    echo "::error::facet loads no libPhosphorControl from the private directory of facet" >&2
    echo "$libs" >&2
    exit 1
fi
if grep -E 'libPhosphor(Engine|Placement|SnapEngine|TileEngine|ScrollEngine|Tiles|Zones|ZoneRendering|Workspaces|ContextResolver|Rules)' <<<"$libs"; then
    echo "::error::facet links forbidden engine or placement libraries at run time" >&2
    echo "$libs" >&2
    exit 1
fi

if ! command -v readelf >/dev/null; then
    echo "::error::readelf is required to verify placement module run paths" >&2
    exit 1
fi

for mod in placement placement-snapping placement-tiling placement-scrolling; do
    placement_so=""
    for candidate in \
        "/usr/lib/qt6/plugins/phosphor-works/control/${mod}.so" \
        "/usr/lib64/qt6/plugins/phosphor-works/control/${mod}.so" \
        /usr/lib/*/qt6/plugins/phosphor-works/control/"${mod}.so"; do
        if [[ -f "$candidate" ]]; then
            placement_so="$candidate"
            break
        fi
    done
    if [[ -z "$placement_so" ]]; then
        echo "::error::missing installed control module ${mod}.so" >&2
        exit 1
    fi

    placement_dyn="$(readelf -d "$placement_so")"
    if ! grep -Eq 'Library r(un)?path: \[\$ORIGIN/\.\./\.\./\.\./\.\./phosphor-works/facet\]' <<<"$placement_dyn"; then
        echo "::error::$placement_so has wrong run path" >&2
        echo "$placement_dyn" >&2
        exit 1
    fi

    placement_libs="$(ldd "$placement_so")"
    if grep 'not found' <<<"$placement_libs"; then
        echo "::error::$placement_so does not find a library that it links" >&2
        exit 1
    fi
    if ! grep -q '/phosphor-works/facet/libPhosphor' <<<"$placement_libs"; then
        echo "::error::$placement_so loads no Phosphor library from the private directory of facet" >&2
        echo "$placement_libs" >&2
        exit 1
    fi
done

for asset in \
    /usr/share/applications/org.phosphor_works.Facet.desktop \
    /usr/share/metainfo/org.phosphor_works.Facet.metainfo.xml \
    /usr/share/icons/hicolor/scalable/apps/org.phosphor_works.Facet.svg \
    /usr/share/icons/hicolor/128x128/apps/org.phosphor_works.Facet.png \
    /usr/share/icons/hicolor-light/scalable/apps/org.phosphor_works.Facet.svg \
    /usr/share/icons/hicolor-light/128x128/apps/org.phosphor_works.Facet.png \
    /usr/share/phosphor-works/translations/facet_de.qm \
    /usr/share/phosphor-works/translations/control-module-placement_de.qm \
    /usr/share/phosphor-works/translations/phosphor-components_de.qm \
    /usr/share/phosphor-works/translations/phosphor-settings_en.qm \
    /usr/share/phosphor-works/facet/facet-abi.txt \
    /usr/share/phosphor-works/facet/placement-abi.txt; do
    if [[ ! -s "$asset" ]]; then
        echo "::error::missing or empty installed asset $asset" >&2
        exit 1
    fi
done

for lic in \
    GPL-3.0-or-later.txt \
    LGPL-2.1-or-later.txt \
    CC0-1.0.txt \
    CC-BY-SA-4.0.txt \
    LICENSE.Lua \
    LICENSE.Luau \
    LICENSE.jsoncons \
    LICENSE.wayland-protocols \
    LICENSE.Manrope \
    LICENSE.JetBrainsMono; do
    if [[ ! -s "/usr/share/licenses/facet/$lic" ]]; then
        echo "::error::missing license text /usr/share/licenses/facet/$lic" >&2
        exit 1
    fi
done

# Verify installed package metadata: dynamic facet-abi capabilities and no
# installed headers in either package.
facet_abi_file=/usr/share/phosphor-works/facet/facet-abi.txt
placement_abi_file=/usr/share/phosphor-works/facet/placement-abi.txt

declare -A facet_digests=()
while read -r repo ver digest extra; do
    [[ -n "${repo:-}" ]] || continue
    if [[ -n "${extra:-}" || ! "$digest" =~ ^[0-9a-f]{16}$ ]]; then
        echo "::error::malformed line in $facet_abi_file: $repo $ver $digest $extra" >&2
        exit 1
    fi
    facet_digests["$(normalize_repo "$repo")"]="$digest"
done < "$facet_abi_file"
if (( ${#facet_digests[@]} == 0 )); then
    echo "::error::$facet_abi_file contains no ABI entries" >&2
    exit 1
fi

engine_digest=""
while read -r repo ver digest extra; do
    [[ -n "${repo:-}" ]] || continue
    if [[ -n "${extra:-}" || ! "$digest" =~ ^[0-9a-f]{16}$ ]]; then
        echo "::error::malformed line in $placement_abi_file: $repo $ver $digest $extra" >&2
        exit 1
    fi
    if [[ "$(normalize_repo "$repo")" == "phosphor-engine-libs" ]]; then
        engine_digest="$digest"
    fi
done < "$placement_abi_file"
if [[ -z "$engine_digest" ]]; then
    echo "::error::$placement_abi_file contains no phosphor-engine-libs entry" >&2
    exit 1
fi

if command -v rpm >/dev/null && rpm -q facet >/dev/null 2>&1; then
    facet_provides="$(rpm -q --provides facet)"
    placement_provides="$(rpm -q --provides phosphor-placement-settings)"
    for norm in "${!facet_digests[@]}"; do
        want="facet-abi(${norm}) = ${facet_digests[$norm]}"
        if ! grep -Fxq "$want" <<<"$facet_provides"; then
            echo "::error::facet RPM missing provide '$want'" >&2
            echo "$facet_provides" >&2
            exit 1
        fi
    done
    want_engine="facet-abi(phosphor-engine-libs) = ${engine_digest}"
    if ! grep -Fxq "$want_engine" <<<"$placement_provides"; then
        echo "::error::phosphor-placement-settings RPM missing provide '$want_engine'" >&2
        echo "$placement_provides" >&2
        exit 1
    fi
    if grep -q '^facet-abi(phosphor-libs)' <<<"$placement_provides"; then
        echo "::error::phosphor-placement-settings RPM duplicates facet-abi(phosphor-libs)" >&2
        echo "$placement_provides" >&2
        exit 1
    fi
    files="$(rpm -ql facet; rpm -ql phosphor-placement-settings)"
elif command -v dpkg-query >/dev/null && dpkg-query -W facet >/dev/null 2>&1; then
    facet_provides="$(dpkg-query -W -f='${Provides}\n' facet | tr ',' '\n' | sed 's/^[[:space:]]*//; s/[[:space:]]*$//')"
    placement_provides="$(dpkg-query -W -f='${Provides}\n' phosphor-placement-settings | tr ',' '\n' | sed 's/^[[:space:]]*//; s/[[:space:]]*$//')"
    for norm in "${!facet_digests[@]}"; do
        want="facet-abi-${norm}-${facet_digests[$norm]}"
        if ! grep -Fxq "$want" <<<"$facet_provides"; then
            echo "::error::facet deb missing provide '$want'" >&2
            echo "$facet_provides" >&2
            exit 1
        fi
    done
    want_engine="facet-abi-phosphor-engine-libs-${engine_digest}"
    if ! grep -Fxq "$want_engine" <<<"$placement_provides"; then
        echo "::error::phosphor-placement-settings deb missing provide '$want_engine'" >&2
        echo "$placement_provides" >&2
        exit 1
    fi
    if grep -q '^facet-abi-phosphor-libs-' <<<"$placement_provides"; then
        echo "::error::phosphor-placement-settings deb duplicates facet-abi-phosphor-libs" >&2
        echo "$placement_provides" >&2
        exit 1
    fi
    files="$(dpkg -L facet; dpkg -L phosphor-placement-settings)"
else
    pacman_provides() {
        LC_ALL=C pacman -Qi "$1" \
            | awk '/^Provides[[:space:]]*:/ { sub(/^[^:]*:[[:space:]]*/, ""); p=1; print; next } p && /^[[:space:]]/ { print; next } p { p=0 }' \
            | tr -s '[:space:]' '\n'
    }
    facet_provides="$(pacman_provides facet)"
    placement_provides="$(pacman_provides phosphor-placement-settings)"
    for norm in "${!facet_digests[@]}"; do
        want="facet-abi-${norm}=${facet_digests[$norm]}"
        if ! grep -Fxq "$want" <<<"$facet_provides"; then
            echo "::error::facet Arch package missing provide '$want'" >&2
            echo "$facet_provides" >&2
            exit 1
        fi
    done
    want_engine="facet-abi-phosphor-engine-libs=${engine_digest}"
    if ! grep -Fxq "$want_engine" <<<"$placement_provides"; then
        echo "::error::phosphor-placement-settings Arch package missing provide '$want_engine'" >&2
        echo "$placement_provides" >&2
        exit 1
    fi
    if grep -q '^facet-abi-phosphor-libs=' <<<"$placement_provides"; then
        echo "::error::phosphor-placement-settings Arch package duplicates facet-abi-phosphor-libs" >&2
        echo "$placement_provides" >&2
        exit 1
    fi
    files="$(pacman -Qlq facet; pacman -Qlq phosphor-placement-settings)"
fi

if grep -E '(^/usr/include/|/cmake/|/usr/share/phosphor-works/(algorithms|layouts|scrolling-templates)/)' <<<"$files"; then
    echo "::error::facet or phosphor-placement-settings ships forbidden headers, CMake files, or host placement data" >&2
    exit 1
fi

env -u PHOSPHOR_WORKS_PLUGIN_PATH -u QT_PLUGIN_PATH -u QT_QUICK_CONTROLS_STYLE -u DBUS_SESSION_BUS_ADDRESS \
    QT_QPA_PLATFORM=offscreen facet --version

smoke_dir="$(mktemp -d)"
trap 'rm -rf "$smoke_dir"' EXIT
mkdir -p \
    "$smoke_dir/home" \
    "$smoke_dir/config" \
    "$smoke_dir/cache" \
    "$smoke_dir/state" \
    "$smoke_dir/runtime" \
    "$smoke_dir/data/phosphor-works/placement-hosts"
chmod 0700 "$smoke_dir/runtime"

cat > "$smoke_dir/data/phosphor-works/placement-hosts/facet-smoke-test.json" <<'EOF'
{
    "Id": "facet-smoke-test",
    "Name": "Facet Smoke Test",
    "SocketRole": "phosphor-placement",
    "Backend": "json",
    "ConfigPath": "$XDG_CONFIG_HOME/phosphor-works/facet-smoke-test/config.json",
    "ConfigVersion": 1,
    "Desktops": ["FacetSmoke"]
}
EOF

set +e
page_check_out="$(env -u PHOSPHOR_WORKS_PLUGIN_PATH -u QT_PLUGIN_PATH -u QT_QUICK_CONTROLS_STYLE -u DBUS_SESSION_BUS_ADDRESS \
    HOME="$smoke_dir/home" \
    XDG_CONFIG_HOME="$smoke_dir/config" \
    XDG_CACHE_HOME="$smoke_dir/cache" \
    XDG_STATE_HOME="$smoke_dir/state" \
    XDG_RUNTIME_DIR="$smoke_dir/runtime" \
    XDG_DATA_HOME="$smoke_dir/data" \
    XDG_DATA_DIRS="$smoke_dir/data:/usr/local/share:/usr/share" \
    XDG_CURRENT_DESKTOP=FacetSmoke \
    PHOSPHOR_PLACEMENT_SOCKET=/nonexistent/smoke.sock \
    QT_QPA_PLATFORM=offscreen \
    QML_DISABLE_DISK_CACHE=1 \
    QT_FORCE_STDERR_LOGGING=1 \
    facet --check-pages 2>&1)"
page_check_rc=$?
set -e
printf '%s\n' "$page_check_out"
if (( page_check_rc != 0 )); then
    echo "::error::facet --check-pages exited with status $page_check_rc" >&2
    exit "$page_check_rc"
fi
if grep -E 'refusing .*/control/placement(-(snapping|tiling|scrolling))?\.so' <<<"$page_check_out"; then
    echo "::error::facet refused a placement control module during --check-pages" >&2
    exit 1
fi
summary_line="$(grep -E '^page-check: [0-9]+ QML files compiled, [0-9]+ pages shown, [0-9]+ module sections checked$' <<<"$page_check_out" || true)"
if [[ -z "$summary_line" ]]; then
    echo "::error::facet --check-pages did not print its page-check summary line" >&2
    exit 1
fi
shown_pages="$(sed -nE 's/^page-check: [0-9]+ QML files compiled, ([0-9]+) pages shown, [0-9]+ module sections checked$/\1/p' <<<"$summary_line")"
if (( shown_pages < 20 )); then
    echo "::error::expected at least 20 pages shown across placement modules, got ${shown_pages:-0}" >&2
    exit 1
fi
if ! grep -Fxq 'page-check: passed' <<<"$page_check_out"; then
    echo "::error::facet --check-pages did not report 'page-check: passed'" >&2
    exit 1
fi
