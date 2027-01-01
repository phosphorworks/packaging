#!/bin/bash
# SPDX-FileCopyrightText: 2026 Phosphor Works Team
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Checks an installed Afterglow package next to an installed Facet:
# - each dynamic program and the control module find every library that they
#   link, their Phosphor libraries come from the private directory of
#   Afterglow, and aglow is static;
# - the package requires facet and each ABI of
#   /usr/share/phosphor-works/afterglow/facet-abi.txt;
# - afterglow starts and prints its version, and facet loads the pages.
# .github/workflows/afterglow-release.yml runs it after it installs the
# package.

set -euo pipefail

normalize_repo() {
    printf '%s' "$1" \
        | sed -E 's/([a-z0-9])([A-Z])/\1-\2/g; s/([A-Z]+)([A-Z][a-z])/\1-\2/g' \
        | tr '[:upper:]' '[:lower:]'
}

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

# The Facet that the package needs.
abi_file=/usr/share/phosphor-works/afterglow/facet-abi.txt
declare -A abi_digests=()
while read -r repo ver digest extra || [[ -n "${repo:-}" ]]; do
    [[ -n "${repo:-}" ]] || continue
    if [[ -n "${extra:-}" || ! "$digest" =~ ^[0-9a-f]{16}$ ]]; then
        echo "::error::malformed line in $abi_file: $repo $ver $digest $extra" >&2
        exit 1
    fi
    abi_digests["$(normalize_repo "$repo")"]="$digest"
done < "$abi_file"
if (( ${#abi_digests[@]} == 0 )); then
    echo "::error::$abi_file contains no ABI entries" >&2
    exit 1
fi

if command -v rpm >/dev/null && rpm -q afterglow >/dev/null 2>&1; then
    files="$(rpm -ql afterglow)"
    deps="$(rpm -q --requires afterglow)"
    if ! grep -Fxq facet <<<"$deps"; then
        echo "::error::afterglow RPM missing requirement 'facet'" >&2
        echo "$deps" >&2
        exit 1
    fi
    for norm in "${!abi_digests[@]}"; do
        want="facet-abi(${norm}) = ${abi_digests[$norm]}"
        if ! grep -Fxq "$want" <<<"$deps"; then
            echo "::error::afterglow RPM missing requirement '$want'" >&2
            echo "$deps" >&2
            exit 1
        fi
    done
elif command -v dpkg-query >/dev/null && dpkg-query -W afterglow >/dev/null 2>&1; then
    files="$(dpkg -L afterglow)"
    deps="$(dpkg-query -W -f='${Depends}\n' afterglow | tr ',' '\n' | sed 's/^[[:space:]]*//; s/[[:space:]]*$//')"
    if ! grep -Fxq facet <<<"$deps"; then
        echo "::error::afterglow deb missing dependency 'facet'" >&2
        echo "$deps" >&2
        exit 1
    fi
    for norm in "${!abi_digests[@]}"; do
        want="facet-abi-${norm}-${abi_digests[$norm]}"
        if ! grep -Fxq "$want" <<<"$deps"; then
            echo "::error::afterglow deb missing dependency '$want'" >&2
            echo "$deps" >&2
            exit 1
        fi
    done
else
    files="$(pacman -Qlq afterglow)"
    deps="$(LC_ALL=C pacman -Qi afterglow \
        | awk '/^Depends On[[:space:]]*:/ { sub(/^[^:]*:[[:space:]]*/, ""); p=1; print; next } p && /^[[:space:]]/ { print; next } p { p=0 }' \
        | tr -s '[:space:]' '\n')"
    if ! grep -Fxq facet <<<"$deps"; then
        echo "::error::afterglow Arch package missing dependency 'facet'" >&2
        echo "$deps" >&2
        exit 1
    fi
    for norm in "${!abi_digests[@]}"; do
        want="facet-abi-${norm}=${abi_digests[$norm]}"
        if ! grep -Fxq "$want" <<<"$deps"; then
            echo "::error::afterglow Arch package missing dependency '$want'" >&2
            echo "$deps" >&2
            exit 1
        fi
    done
fi

QT_QPA_PLATFORM=offscreen afterglow --version

# The package does not own the catalogs that Facet ships.
if grep -E '/translations/phosphor-(components|settings)_[^/]+\.qm$' <<<"$files"; then
    echo "::error::afterglow package owns files that belong to facet" >&2
    exit 1
fi

# Facet loads the pages of Afterglow. The check fails for a refused module only
# when the module is below PHOSPHOR_WORKS_PLUGIN_PATH.
smoke_dir="$(mktemp -d)"
trap 'rm -rf "$smoke_dir"' EXIT
mkdir -p "$smoke_dir"/{home,config,cache,state,runtime}
chmod 0700 "$smoke_dir/runtime"
env -u QT_PLUGIN_PATH -u QT_QUICK_CONTROLS_STYLE -u DBUS_SESSION_BUS_ADDRESS \
    HOME="$smoke_dir/home" \
    XDG_CONFIG_HOME="$smoke_dir/config" \
    XDG_CACHE_HOME="$smoke_dir/cache" \
    XDG_STATE_HOME="$smoke_dir/state" \
    XDG_RUNTIME_DIR="$smoke_dir/runtime" \
    XDG_CURRENT_DESKTOP=Phosphor \
    PHOSPHOR_PLACEMENT_SOCKET=/nonexistent/smoke.sock \
    PHOSPHOR_CONTROL_SOCKET=/nonexistent/control.sock \
    PHOSPHOR_WORKS_PLUGIN_PATH="${control_module%/control/afterglow.so}" \
    QT_QPA_PLATFORM=offscreen \
    QML_DISABLE_DISK_CACHE=1 \
    QT_FORCE_STDERR_LOGGING=1 \
    facet --check-pages
