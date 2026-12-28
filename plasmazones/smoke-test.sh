#!/bin/bash
# SPDX-FileCopyrightText: 2026 Phosphor Works Team
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Checks an installed PlasmaZones package: each program finds every library
# that it links, the Phosphor libraries come from the private directory of
# PlasmaZones, the completion scripts and the man page of plasmazonesctl are
# there, and the daemon and plasmazonesctl start and print their version.
# .github/workflows/plasmazones-release.yml runs it in the source tree of the
# package, after it installs the package. A tree of the 3.6 or 3.7 line has no
# plasmazonesctl, and the script then checks only the other programs.

set -euo pipefail

programs=(plasmazonesd plasmazones-settings)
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

    # A container image can leave out the file, so ask the package.
    if command -v rpm >/dev/null && rpm -q plasmazones >/dev/null 2>&1; then
        files="$(rpm -ql plasmazones)"
    elif command -v dpkg >/dev/null; then
        files="$(dpkg -L plasmazones)"
    else
        files="$(pacman -Qlq plasmazones)"
    fi
    if ! grep -q '/man1/plasmazonesctl\.1' <<<"$files"; then
        echo "::error::the package has no man page of plasmazonesctl" >&2
        exit 1
    fi
fi

if [[ -f ctl/CMakeLists.txt ]]; then
    plasmazonesctl --version
fi
QT_QPA_PLATFORM=offscreen plasmazonesd --version
