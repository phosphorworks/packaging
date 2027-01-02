#!/bin/bash
# SPDX-FileCopyrightText: 2026 Phosphor Works Team
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Checks an installed PlasmaZones package:
# - each program finds every library that it links from the private directory
#   of PlasmaZones;
# - the completion scripts and the man page of plasmazonesctl match (4.0+);
# - on 4.0+ (no settings/src/main.cpp), plasmazones owns plasmazones.so (with
#   its private run path), plugins/placement-engine/scrolling.so, and
#   facet-abi.txt, does not own placement*.so or removed Facet
#   files/plasmazones-settings, and declares facet,
#   phosphor-placement-settings, phosphor-mode-scrolling, and exact facet-abi
#   requirements matching /usr/share/phosphor-works/plasmazones/facet-abi.txt;
# - when standalone facet is installed in the container on 4.0+, facet passes
#   --check-pages with plasmazones.so loaded;
# - the daemon and plasmazonesctl start and print their versions.
# .github/workflows/plasmazones-release.yml runs it in the source tree of the
# package, after it installs the package. A tree of the 3.6 or 3.7 line has
# settings/src/main.cpp and no plasmazonesctl, and keeps its bundled settings
# checks intact.

set -euo pipefail

normalize_repo() {
    printf '%s' "$1" \
        | sed -E 's/([a-z0-9])([A-Z])/\1-\2/g; s/([A-Z]+)([A-Z][a-z])/\1-\2/g' \
        | tr '[:upper:]' '[:lower:]'
}

has_bundled_settings=0
if [[ -f settings/src/main.cpp ]]; then
    has_bundled_settings=1
fi

programs=(plasmazonesd)
if (( has_bundled_settings )); then
    programs+=(plasmazones-settings)
fi
if [[ -f ctl/CMakeLists.txt ]]; then
    programs+=(plasmazonesctl)
fi

for program in "${programs[@]}"; do
    path="$(command -v "$program")" || { echo "::error::the package has no $program" >&2; exit 1; }
    # The output first, then grep: grep -q ends early, and under pipefail the
    # SIGPIPE of ldd would fail the pipeline.
    libs="$(ldd "$path")"
    if grep 'not found' <<<"$libs"; then
        echo "::error::$program does not find a library that it links" >&2
        exit 1
    fi
    if ! grep -q '/phosphor-works/plasmazones/libPhosphor' <<<"$libs"; then
        echo "::error::$program loads no Phosphor library from the private directory of PlasmaZones" >&2
        echo "$libs" >&2
        exit 1
    fi
done

if command -v rpm >/dev/null && rpm -q plasmazones >/dev/null 2>&1; then
    pkg_kind=rpm
    files="$(rpm -ql plasmazones)"
elif command -v dpkg-query >/dev/null && dpkg-query -W plasmazones >/dev/null 2>&1; then
    pkg_kind=deb
    files="$(dpkg -L plasmazones)"
else
    pkg_kind=arch
    files="$(pacman -Qlq plasmazones)"
fi

# The completion scripts, each the one that plasmazonesctl prints for its
# shell, and the man page. Debian has a zsh folder of its own.
if [[ -f ctl/plasmazonesctl.program.json ]]; then
    zsh_folder=/usr/share/zsh/site-functions
    if [[ -f /etc/debian_version ]]; then
        zsh_folder=/usr/share/zsh/vendor-completions
    fi
    declare -A scripts=(
        [bash]=/usr/share/bash-completion/completions/plasmazonesctl
        [zsh]="$zsh_folder/_plasmazonesctl"
        [fish]=/usr/share/fish/vendor_completions.d/plasmazonesctl.fish
    )
    for shell in "${!scripts[@]}"; do
        if [[ "$(plasmazonesctl completion "$shell")" != "$(cat "${scripts[$shell]}")" ]]; then
            echo "::error::${scripts[$shell]} is not the $shell completion script of plasmazonesctl" >&2
            exit 1
        fi
    done

    if ! grep -q '/man1/plasmazonesctl\.1' <<<"$files"; then
        echo "::error::the package has no man page of plasmazonesctl" >&2
        exit 1
    fi
fi

if (( ! has_bundled_settings )); then
    # Verify plasmazones.so, its run path, and its linked libraries.
    control_module=""
    for candidate in \
        /usr/lib/qt6/plugins/phosphor-works/control/plasmazones.so \
        /usr/lib64/qt6/plugins/phosphor-works/control/plasmazones.so \
        /usr/lib/*/qt6/plugins/phosphor-works/control/plasmazones.so; do
        if [[ -f "$candidate" ]]; then
            control_module="$candidate"
            break
        fi
    done
    if [[ -z "$control_module" ]]; then
        echo "::error::missing installed control module plasmazones.so" >&2
        exit 1
    fi
    if ! command -v readelf >/dev/null; then
        echo "::error::readelf is required to verify plasmazones.so run path" >&2
        exit 1
    fi
    module_dyn="$(readelf -d "$control_module")"
    if ! grep -Eq 'Library r(un)?path: \[\$ORIGIN/\.\./\.\./\.\./\.\./phosphor-works/plasmazones\]' <<<"$module_dyn"; then
        echo "::error::$control_module has wrong run path" >&2
        echo "$module_dyn" >&2
        exit 1
    fi
    module_libs="$(ldd "$control_module")"
    if grep 'not found' <<<"$module_libs"; then
        echo "::error::$control_module does not find a library that it links" >&2
        exit 1
    fi
    if ! grep -q '/phosphor-works/plasmazones/libPhosphor' <<<"$module_libs"; then
        echo "::error::$control_module loads no Phosphor library from the private directory of PlasmaZones" >&2
        echo "$module_libs" >&2
        exit 1
    fi

    scrolling_plugin=""
    for candidate in \
        /usr/lib/phosphor-works/plasmazones/plugins/placement-engine/scrolling.so \
        /usr/lib64/phosphor-works/plasmazones/plugins/placement-engine/scrolling.so \
        /usr/lib/*/phosphor-works/plasmazones/plugins/placement-engine/scrolling.so; do
        if [[ -f "$candidate" ]]; then
            scrolling_plugin="$candidate"
            break
        fi
    done
    if [[ -z "$scrolling_plugin" ]]; then
        echo "::error::missing installed placement-engine plugin scrolling.so" >&2
        exit 1
    fi
    scrolling_libs="$(ldd "$scrolling_plugin")"
    if grep 'not found' <<<"$scrolling_libs"; then
        echo "::error::$scrolling_plugin does not find a library that it links" >&2
        exit 1
    fi
    scrolling_lib_raw="$(awk '/libPhosphorScrollEngine\.so/ && /=>/ { print $3; exit }' <<<"$scrolling_libs")"
    scrolling_lib="$(readlink -f "$scrolling_lib_raw" 2>/dev/null || printf '%s' "$scrolling_lib_raw")"
    if [[ "$scrolling_lib" != */phosphor-works/plasmazones/libPhosphorScrollEngine.so* ]]; then
        echo "::error::$scrolling_plugin loads no libPhosphorScrollEngine from the private directory of PlasmaZones" >&2
        echo "$scrolling_libs" >&2
        exit 1
    fi

    for asset in \
        /usr/share/phosphor-works/plasmazones/facet-abi.txt \
        /usr/share/phosphor-works/placement-hosts/plasmazones.json \
        /usr/share/phosphor-works/plasmazones/translations/control-module-plasmazones_de.qm \
        /usr/share/phosphor-works/plasmazones/translations/plasmazones_de.qm; do
        if [[ ! -s "$asset" ]]; then
            echo "::error::missing or empty installed asset $asset" >&2
            exit 1
        fi
    done

    if ! grep -q '/qt6/plugins/phosphor-works/control/plasmazones\.so$' <<<"$files"; then
        echo "::error::plasmazones package does not own plasmazones.so" >&2
        exit 1
    fi
    if ! grep -Fxq '/usr/share/phosphor-works/plasmazones/facet-abi.txt' <<<"$files"; then
        echo "::error::plasmazones package does not own /usr/share/phosphor-works/plasmazones/facet-abi.txt" >&2
        exit 1
    fi
    if grep -E '(/qt6/plugins/phosphor-works/control/placement(-(snapping|tiling|scrolling))?\.so$|/bin/plasmazones-settings$|/org\.phosphor_works\.Facet(\.desktop|\.metainfo\.xml|\.[^/]+)$|/translations/(facet|control-module-placement|phosphor-components|phosphor-settings|phosphor-design)_[^/]+\.qm$)' <<<"$files"; then
        echo "::error::plasmazones 4.0 package owns files that belong to facet, phosphor-placement-settings, or phosphor-mode-scrolling" >&2
        exit 1
    fi

    # Verify exact facet-abi requirements in installed package metadata.
    abi_file=/usr/share/phosphor-works/plasmazones/facet-abi.txt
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

    if [[ "$pkg_kind" == rpm ]]; then
        deps="$(rpm -q --requires plasmazones)"
        for req in facet phosphor-placement-settings phosphor-mode-scrolling; do
            if ! grep -Fxq "$req" <<<"$deps"; then
                echo "::error::plasmazones RPM missing requirement '$req'" >&2
                echo "$deps" >&2
                exit 1
            fi
        done
        for norm in "${!abi_digests[@]}"; do
            want="facet-abi(${norm}) = ${abi_digests[$norm]}"
            if ! grep -Fxq "$want" <<<"$deps"; then
                echo "::error::plasmazones RPM missing requirement '$want'" >&2
                echo "$deps" >&2
                exit 1
            fi
        done
    elif [[ "$pkg_kind" == deb ]]; then
        deps="$(dpkg-query -W -f='${Depends}\n' plasmazones | tr ',' '\n' | sed 's/^[[:space:]]*//; s/[[:space:]]*$//')"
        for req in facet phosphor-placement-settings phosphor-mode-scrolling; do
            if ! grep -Fxq "$req" <<<"$deps"; then
                echo "::error::plasmazones deb missing dependency '$req'" >&2
                echo "$deps" >&2
                exit 1
            fi
        done
        for norm in "${!abi_digests[@]}"; do
            want="facet-abi-${norm}-${abi_digests[$norm]}"
            if ! grep -Fxq "$want" <<<"$deps"; then
                echo "::error::plasmazones deb missing dependency '$want'" >&2
                echo "$deps" >&2
                exit 1
            fi
        done
    else
        deps="$(LC_ALL=C pacman -Qi plasmazones \
            | awk '/^Depends On[[:space:]]*:/ { sub(/^[^:]*:[[:space:]]*/, ""); p=1; print; next } p && /^[[:space:]]/ { print; next } p { p=0 }' \
            | tr -s '[:space:]' '\n')"
        for req in facet phosphor-placement-settings phosphor-mode-scrolling; do
            if ! grep -Fxq "$req" <<<"$deps"; then
                echo "::error::plasmazones Arch package missing dependency '$req'" >&2
                echo "$deps" >&2
                exit 1
            fi
        done
        for norm in "${!abi_digests[@]}"; do
            want="facet-abi-${norm}=${abi_digests[$norm]}"
            if ! grep -Fxq "$want" <<<"$deps"; then
                echo "::error::plasmazones Arch package missing dependency '$want'" >&2
                echo "$deps" >&2
                exit 1
            fi
        done
    fi

    if command -v facet >/dev/null 2>&1; then
        smoke_dir="$(mktemp -d)"
        trap 'rm -rf "$smoke_dir"' EXIT
        mkdir -p \
            "$smoke_dir/home" \
            "$smoke_dir/config" \
            "$smoke_dir/cache" \
            "$smoke_dir/state" \
            "$smoke_dir/runtime"
        chmod 0700 "$smoke_dir/runtime"

        set +e
        page_check_out="$(env -u PHOSPHOR_WORKS_PLUGIN_PATH -u QT_PLUGIN_PATH -u QT_QUICK_CONTROLS_STYLE -u DBUS_SESSION_BUS_ADDRESS \
            HOME="$smoke_dir/home" \
            XDG_CONFIG_HOME="$smoke_dir/config" \
            XDG_CACHE_HOME="$smoke_dir/cache" \
            XDG_STATE_HOME="$smoke_dir/state" \
            XDG_RUNTIME_DIR="$smoke_dir/runtime" \
            XDG_CURRENT_DESKTOP=KDE \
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
        if grep -E 'refusing .*/control/(plasmazones|placement(-(snapping|tiling|scrolling))?)\.so' <<<"$page_check_out"; then
            echo "::error::facet refused a placement or plasmazones control module during --check-pages" >&2
            exit 1
        fi
        summary_line="$(grep -E '^page-check: [0-9]+ QML files compiled, [0-9]+ pages shown, [0-9]+ module sections checked$' <<<"$page_check_out" || true)"
        if [[ -z "$summary_line" ]]; then
            echo "::error::facet --check-pages did not print its page-check summary line" >&2
            exit 1
        fi
        checked_sections="$(sed -nE 's/^page-check: [0-9]+ QML files compiled, [0-9]+ pages shown, ([0-9]+) module sections checked$/\1/p' <<<"$summary_line")"
        if (( checked_sections < 1 )); then
            echo "::error::expected at least 1 module section checked from plasmazones.so, got ${checked_sections:-0}" >&2
            exit 1
        fi
        if ! grep -Fxq 'page-check: passed' <<<"$page_check_out"; then
            echo "::error::facet --check-pages did not report 'page-check: passed'" >&2
            exit 1
        fi
    fi
fi

if [[ -f ctl/CMakeLists.txt ]]; then
    plasmazonesctl --version
fi
QT_QPA_PLATFORM=offscreen plasmazonesd --version
