#!/bin/bash
# SPDX-FileCopyrightText: 2026 Phosphor Works Team
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Checks an installed Phosphor package (installed alongside facet,
# phosphor-placement-settings, and phosphor-mode-scrolling):
# - phosphor and phosphorctl find every library that they link from the private
#   directory of Phosphor;
# - session files, phosphor.so (with its private run path),
#   plugins/placement-engine/scrolling.so, facet-abi.txt, the completion
#   scripts, and the man page of phosphorctl exist;
# - the phosphor package owns phosphor.so and facet-abi.txt and does NOT own
#   placement*.so;
# - installed phosphor package metadata requires facet,
#   phosphor-placement-settings, phosphor-mode-scrolling, and every exact
#   facet-abi capability from /usr/share/phosphor-works/phosphor/facet-abi.txt;
# - phosphor and phosphorctl print their versions, and standalone facet passes
#   --check-pages with placement, scrolling, and phosphor modules loaded.
# .github/workflows/app-packages.yml runs it after installing the packages.

set -euo pipefail

normalize_repo() {
    printf '%s' "$1" \
        | sed -E 's/([a-z0-9])([A-Z])/\1-\2/g; s/([A-Z]+)([A-Z][a-z])/\1-\2/g' \
        | tr '[:upper:]' '[:lower:]'
}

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
    /usr/share/phosphor-works/phosphor/facet-abi.txt \
    /usr/share/icons/Phosphor/index.theme \
    /usr/share/icons/Phosphor/cursors/default \
    /usr/share/icons/Phosphor-Light/index.theme \
    /usr/share/icons/Phosphor-Light/cursors/default \
    /usr/lib/systemd/user/phosphor-session.target; do
    if [[ ! -s "$asset" ]]; then
        echo "::error::missing or empty installed asset $asset" >&2
        exit 1
    fi
done

control_module=""
for candidate in \
    /usr/lib/qt6/plugins/phosphor-works/control/phosphor.so \
    /usr/lib64/qt6/plugins/phosphor-works/control/phosphor.so \
    /usr/lib/*/qt6/plugins/phosphor-works/control/phosphor.so; do
    if [[ -f "$candidate" ]]; then
        control_module="$candidate"
        break
    fi
done
if [[ -z "$control_module" ]]; then
    echo "::error::missing installed control module phosphor.so" >&2
    exit 1
fi
if ! command -v readelf >/dev/null; then
    echo "::error::readelf is required to verify phosphor.so run path" >&2
    exit 1
fi
module_dyn="$(readelf -d "$control_module")"
if ! grep -Eq 'Library r(un)?path: \[\$ORIGIN/\.\./\.\./\.\./\.\./phosphor-works/phosphor\]' <<<"$module_dyn"; then
    echo "::error::$control_module has wrong run path" >&2
    echo "$module_dyn" >&2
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

scrolling_plugin=""
for candidate in \
    /usr/lib/phosphor-works/phosphor/plugins/placement-engine/scrolling.so \
    /usr/lib64/phosphor-works/phosphor/plugins/placement-engine/scrolling.so \
    /usr/lib/*/phosphor-works/phosphor/plugins/placement-engine/scrolling.so; do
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
if [[ "$scrolling_lib" != */phosphor-works/phosphor/libPhosphorScrollEngine.so* ]]; then
    echo "::error::$scrolling_plugin loads no libPhosphorScrollEngine from the private directory of Phosphor" >&2
    echo "$scrolling_libs" >&2
    exit 1
fi

# The license texts of the bundled fonts, which the OFL requires in each copy.
for font in Manrope JetBrainsMono; do
    if [[ ! -s "/usr/share/licenses/phosphor/LICENSE.$font" ]]; then
        echo "::error::missing the license text of the font $font" >&2
        exit 1
    fi
done

# The completion scripts, each the one that phosphorctl prints for its shell.
# Debian has a zsh folder of its own.
zsh_folder=/usr/share/zsh/site-functions
if [[ -f /etc/debian_version ]]; then
    zsh_folder=/usr/share/zsh/vendor-completions
fi
declare -A scripts=(
    [bash]=/usr/share/bash-completion/completions/phosphorctl
    [zsh]="$zsh_folder/_phosphorctl"
    [fish]=/usr/share/fish/vendor_completions.d/phosphorctl.fish
)
for shell in "${!scripts[@]}"; do
    # In [[ ]], a command that fails would not stop this test.
    printed="$(phosphorctl completion "$shell")"
    installed="$(cat "${scripts[$shell]}")"
    if [[ "$printed" != "$installed" ]]; then
        echo "::error::${scripts[$shell]} is not the $shell completion script of phosphorctl" >&2
        exit 1
    fi
done

# Read the ABI manifest and verify package ownership and dependency metadata.
abi_file=/usr/share/phosphor-works/phosphor/facet-abi.txt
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

if command -v rpm >/dev/null && rpm -q phosphor >/dev/null 2>&1; then
    files="$(rpm -ql phosphor)"
    deps="$(rpm -q --requires phosphor)"
    for req in facet phosphor-placement-settings phosphor-mode-scrolling; do
        if ! grep -Fxq "$req" <<<"$deps"; then
            echo "::error::phosphor RPM missing requirement '$req'" >&2
            echo "$deps" >&2
            exit 1
        fi
    done
    for norm in "${!abi_digests[@]}"; do
        want="facet-abi(${norm}) = ${abi_digests[$norm]}"
        if ! grep -Fxq "$want" <<<"$deps"; then
            echo "::error::phosphor RPM missing requirement '$want'" >&2
            echo "$deps" >&2
            exit 1
        fi
    done
elif command -v dpkg-query >/dev/null && dpkg-query -W phosphor >/dev/null 2>&1; then
    files="$(dpkg -L phosphor)"
    deps="$(dpkg-query -W -f='${Depends}\n' phosphor | tr ',' '\n' | sed 's/^[[:space:]]*//; s/[[:space:]]*$//')"
    for req in facet phosphor-placement-settings phosphor-mode-scrolling; do
        if ! grep -Fxq "$req" <<<"$deps"; then
            echo "::error::phosphor deb missing dependency '$req'" >&2
            echo "$deps" >&2
            exit 1
        fi
    done
    for norm in "${!abi_digests[@]}"; do
        want="facet-abi-${norm}-${abi_digests[$norm]}"
        if ! grep -Fxq "$want" <<<"$deps"; then
            echo "::error::phosphor deb missing dependency '$want'" >&2
            echo "$deps" >&2
            exit 1
        fi
    done
else
    files="$(pacman -Qlq phosphor)"
    deps="$(LC_ALL=C pacman -Qi phosphor \
        | awk '/^Depends On[[:space:]]*:/ { sub(/^[^:]*:[[:space:]]*/, ""); p=1; print; next } p && /^[[:space:]]/ { print; next } p { p=0 }' \
        | tr -s '[:space:]' '\n')"
    for req in facet phosphor-placement-settings phosphor-mode-scrolling; do
        if ! grep -Fxq "$req" <<<"$deps"; then
            echo "::error::phosphor Arch package missing dependency '$req'" >&2
            echo "$deps" >&2
            exit 1
        fi
    done
    for norm in "${!abi_digests[@]}"; do
        want="facet-abi-${norm}=${abi_digests[$norm]}"
        if ! grep -Fxq "$want" <<<"$deps"; then
            echo "::error::phosphor Arch package missing dependency '$want'" >&2
            echo "$deps" >&2
            exit 1
        fi
    done
fi

if ! grep -q '/man1/phosphorctl\.1' <<<"$files"; then
    echo "::error::the package has no man page of phosphorctl" >&2
    exit 1
fi
if ! grep -q '/qt6/plugins/phosphor-works/control/phosphor\.so$' <<<"$files"; then
    echo "::error::phosphor package does not own phosphor.so" >&2
    exit 1
fi
if ! grep -Fxq '/usr/share/phosphor-works/phosphor/facet-abi.txt' <<<"$files"; then
    echo "::error::phosphor package does not own /usr/share/phosphor-works/phosphor/facet-abi.txt" >&2
    exit 1
fi
if grep -E '(/qt6/plugins/phosphor-works/control/placement(-(snapping|tiling|scrolling))?\.so$|/translations/phosphor-(components|settings)_[^/]+\.qm$)' <<<"$files"; then
    echo "::error::phosphor package owns files that belong to facet, phosphor-placement-settings, or phosphor-mode-scrolling" >&2
    exit 1
fi

phosphor --version
phosphorctl --version

# Verify standalone Facet loads both placement.so and phosphor.so cleanly.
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
    XDG_CURRENT_DESKTOP=Phosphor \
    PHOSPHOR_PLACEMENT_SOCKET=/nonexistent/smoke.sock \
    PHOSPHOR_CONTROL_SOCKET=/nonexistent/control.sock \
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
if grep -E 'refusing .*/control/(phosphor|placement(-(snapping|tiling|scrolling))?)\.so' <<<"$page_check_out"; then
    echo "::error::facet refused a placement or phosphor control module during --check-pages" >&2
    exit 1
fi
summary_line="$(grep -E '^page-check: [0-9]+ QML files compiled, [0-9]+ pages shown, [0-9]+ module sections checked$' <<<"$page_check_out" || true)"
if [[ -z "$summary_line" ]]; then
    echo "::error::facet --check-pages did not print its page-check summary line" >&2
    exit 1
fi
shown_pages="$(sed -nE 's/^page-check: [0-9]+ QML files compiled, ([0-9]+) pages shown, [0-9]+ module sections checked$/\1/p' <<<"$summary_line")"
if (( shown_pages < 30 )); then
    echo "::error::expected at least 30 pages shown across placement and phosphor modules, got ${shown_pages:-0}" >&2
    exit 1
fi
if ! grep -Fxq 'page-check: passed' <<<"$page_check_out"; then
    echo "::error::facet --check-pages did not report 'page-check: passed'" >&2
    exit 1
fi
