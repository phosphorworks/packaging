#!/bin/bash
# SPDX-FileCopyrightText: 2026 Phosphor Works Team
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Checks an installed phosphor-mode-scrolling package (installed alongside
# facet and phosphor-placement-settings):
# - placement-scrolling.so exists, has the
#   $ORIGIN/../../../../phosphor-works/facet run path, and finds every library
#   that it links from facet's private directory;
# - /usr/share/phosphor-works/phosphor-mode-scrolling/control-abi.txt exists
#   and records valid phosphor-libs and phosphor-engine-libs digests;
# - the package owns only placement-scrolling.so, control-abi.txt, and its
#   license/doc files (no files owned by facet, phosphor-placement-settings, or
#   placement hosts, and no headers or CMake files);
# - installed package metadata requires facet, phosphor-placement-settings, and
#   every exact facet-abi capability from control-abi.txt;
# - standalone facet passes --check-pages with placement-scrolling.so loaded.
# .github/workflows/facet-packages.yml runs it after installing the packages.

set -euo pipefail

normalize_repo() {
    printf '%s' "$1" \
        | sed -E 's/([a-z0-9])([A-Z])/\1-\2/g; s/([A-Z]+)([A-Z][a-z])/\1-\2/g' \
        | tr '[:upper:]' '[:lower:]'
}

if ! command -v readelf >/dev/null; then
    echo "::error::readelf is required to verify placement-scrolling.so run path" >&2
    exit 1
fi

module_so=""
for candidate in \
    /usr/lib/qt6/plugins/phosphor-works/control/placement-scrolling.so \
    /usr/lib64/qt6/plugins/phosphor-works/control/placement-scrolling.so \
    /usr/lib/*/qt6/plugins/phosphor-works/control/placement-scrolling.so; do
    if [[ -f "$candidate" ]]; then
        module_so="$candidate"
        break
    fi
done
if [[ -z "$module_so" ]]; then
    echo "::error::missing installed control module placement-scrolling.so" >&2
    exit 1
fi

module_dyn="$(readelf -d "$module_so")"
if ! grep -Eq 'Library r(un)?path: \[\$ORIGIN/\.\./\.\./\.\./\.\./phosphor-works/facet\]' <<<"$module_dyn"; then
    echo "::error::$module_so has wrong run path" >&2
    echo "$module_dyn" >&2
    exit 1
fi

module_libs="$(ldd "$module_so")"
if grep 'not found' <<<"$module_libs"; then
    echo "::error::$module_so does not find a library that it links" >&2
    exit 1
fi
if ! grep -q '/phosphor-works/facet/libPhosphor' <<<"$module_libs"; then
    echo "::error::$module_so loads no Phosphor library from the private directory of facet" >&2
    echo "$module_libs" >&2
    exit 1
fi

abi_file=/usr/share/phosphor-works/phosphor-mode-scrolling/control-abi.txt
if [[ ! -s "$abi_file" ]]; then
    echo "::error::missing or empty ABI manifest $abi_file" >&2
    exit 1
fi

declare -A abi_digests=()
while read -r repo ver digest extra || [[ -n "${repo:-}" ]]; do
    [[ -n "${repo:-}" ]] || continue
    if [[ -n "${extra:-}" || ! "$digest" =~ ^[0-9a-f]{16}$ ]]; then
        echo "::error::malformed line in $abi_file: $repo $ver $digest $extra" >&2
        exit 1
    fi
    abi_digests["$(normalize_repo "$repo")"]="$digest"
done < "$abi_file"
for expected_repo in phosphor-libs phosphor-engine-libs; do
    if [[ -z "${abi_digests[$expected_repo]:-}" ]]; then
        echo "::error::$abi_file contains no $expected_repo entry" >&2
        exit 1
    fi
done

if command -v rpm >/dev/null && rpm -q phosphor-mode-scrolling >/dev/null 2>&1; then
    files="$(rpm -ql phosphor-mode-scrolling)"
    deps="$(rpm -q --requires phosphor-mode-scrolling)"
    for req in facet phosphor-placement-settings; do
        if ! grep -Fxq "$req" <<<"$deps"; then
            echo "::error::phosphor-mode-scrolling RPM missing requirement '$req'" >&2
            echo "$deps" >&2
            exit 1
        fi
    done
    for norm in "${!abi_digests[@]}"; do
        want="facet-abi(${norm}) = ${abi_digests[$norm]}"
        if ! grep -Fxq "$want" <<<"$deps"; then
            echo "::error::phosphor-mode-scrolling RPM missing requirement '$want'" >&2
            echo "$deps" >&2
            exit 1
        fi
    done
    if [[ ! -s /usr/share/licenses/phosphor-mode-scrolling/LGPL-2.1-or-later.txt ]]; then
        echo "::error::missing license text /usr/share/licenses/phosphor-mode-scrolling/LGPL-2.1-or-later.txt" >&2
        exit 1
    fi
elif command -v dpkg-query >/dev/null && dpkg-query -W phosphor-mode-scrolling >/dev/null 2>&1; then
    files="$(dpkg -L phosphor-mode-scrolling)"
    deps="$(dpkg-query -W -f='${Depends}\n' phosphor-mode-scrolling | tr ',' '\n' | sed 's/^[[:space:]]*//; s/[[:space:]]*$//')"
    for req in facet phosphor-placement-settings; do
        if ! grep -Fxq "$req" <<<"$deps"; then
            echo "::error::phosphor-mode-scrolling deb missing dependency '$req'" >&2
            echo "$deps" >&2
            exit 1
        fi
    done
    for norm in "${!abi_digests[@]}"; do
        want="facet-abi-${norm}-${abi_digests[$norm]}"
        if ! grep -Fxq "$want" <<<"$deps"; then
            echo "::error::phosphor-mode-scrolling deb missing dependency '$want'" >&2
            echo "$deps" >&2
            exit 1
        fi
    done
    if [[ ! -s /usr/share/doc/phosphor-mode-scrolling/copyright ]]; then
        echo "::error::missing copyright file /usr/share/doc/phosphor-mode-scrolling/copyright" >&2
        exit 1
    fi
else
    files="$(pacman -Qlq phosphor-mode-scrolling)"
    deps="$(LC_ALL=C pacman -Qi phosphor-mode-scrolling \
        | awk '/^Depends On[[:space:]]*:/ { sub(/^[^:]*:[[:space:]]*/, ""); p=1; print; next } p && /^[[:space:]]/ { print; next } p { p=0 }' \
        | tr -s '[:space:]' '\n')"
    for req in facet phosphor-placement-settings; do
        if ! grep -Fxq "$req" <<<"$deps"; then
            echo "::error::phosphor-mode-scrolling Arch package missing dependency '$req'" >&2
            echo "$deps" >&2
            exit 1
        fi
    done
    for norm in "${!abi_digests[@]}"; do
        want="facet-abi-${norm}=${abi_digests[$norm]}"
        if ! grep -Fxq "$want" <<<"$deps"; then
            echo "::error::phosphor-mode-scrolling Arch package missing dependency '$want'" >&2
            echo "$deps" >&2
            exit 1
        fi
    done
    if [[ ! -s /usr/share/licenses/phosphor-mode-scrolling/LGPL-2.1-or-later.txt ]]; then
        echo "::error::missing license text /usr/share/licenses/phosphor-mode-scrolling/LGPL-2.1-or-later.txt" >&2
        exit 1
    fi
fi

if ! grep -q '/qt6/plugins/phosphor-works/control/placement-scrolling\.so$' <<<"$files"; then
    echo "::error::phosphor-mode-scrolling package does not own placement-scrolling.so" >&2
    exit 1
fi
if ! grep -Fxq '/usr/share/phosphor-works/phosphor-mode-scrolling/control-abi.txt' <<<"$files"; then
    echo "::error::phosphor-mode-scrolling package does not own /usr/share/phosphor-works/phosphor-mode-scrolling/control-abi.txt" >&2
    exit 1
fi
if grep -E '(^/usr/include/|/cmake/|/phosphor-works/facet/|/qt6/plugins/phosphor-works/control/placement(-(snapping|tiling))?\.so$|/usr/share/phosphor-works/(algorithms|layouts|scrolling-templates|translations)/|/bin/phosphor-pack-validate$)' <<<"$files"; then
    echo "::error::phosphor-mode-scrolling owns forbidden files belonging to facet, phosphor-placement-settings, or placement hosts" >&2
    echo "$files" >&2
    exit 1
fi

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

cat > "$smoke_dir/data/phosphor-works/placement-hosts/scrolling-smoke-test.json" <<'EOF'
{
    "Id": "scrolling-smoke-test",
    "Name": "Scrolling Smoke Test",
    "SocketRole": "phosphor-placement",
    "Backend": "json",
    "ConfigPath": "$XDG_CONFIG_HOME/phosphor-works/scrolling-smoke-test/config.json",
    "ConfigVersion": 1,
    "Desktops": ["ScrollingSmoke"]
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
    XDG_CURRENT_DESKTOP=ScrollingSmoke \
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
if (( shown_pages < 24 )); then
    echo "::error::expected at least 24 pages shown across placement and scrolling modules, got ${shown_pages:-0}" >&2
    exit 1
fi
if ! grep -Fxq 'page-check: passed' <<<"$page_check_out"; then
    echo "::error::facet --check-pages did not report 'page-check: passed'" >&2
    exit 1
fi
