#!/bin/bash
# SPDX-FileCopyrightText: 2026 Phosphor Works Team
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Checks an installed Lambent package: each program and the control module find
# every library that they link, the Phosphor libraries come from the private
# directory of Lambent, the font licenses, the completion scripts and the man
# page of lambentctl are there, and both programs start and print their
# version.
# .github/workflows/app-packages.yml runs it after it installs the package.

set -euo pipefail

# The settings pages for Facet. Debian has a folder of its own for the
# architecture.
control_module=""
for candidate in \
    /usr/lib/qt6/plugins/phosphor-works/control/lambent.so \
    /usr/lib64/qt6/plugins/phosphor-works/control/lambent.so \
    /usr/lib/*/qt6/plugins/phosphor-works/control/lambent.so; do
    if [[ -f "$candidate" ]]; then
        control_module="$candidate"
        break
    fi
done
if [[ -z "$control_module" ]]; then
    echo "::error::missing the control module lambent.so" >&2
    exit 1
fi

for program in "$(command -v lambent)" "$(command -v lambentctl)" "$control_module"; do
    # The output first, then grep: grep -q ends early, and under pipefail the
    # SIGPIPE of ldd would fail the pipeline.
    libs="$(ldd "$program")"
    if grep 'not found' <<<"$libs"; then
        echo "::error::$program does not find a library that it links" >&2
        exit 1
    fi
    if ! grep -q '/phosphor-works/lambent/libPhosphor' <<<"$libs"; then
        echo "::error::$program loads no Phosphor library from the private directory of Lambent" >&2
        echo "$libs" >&2
        exit 1
    fi
done

# The license texts of the bundled fonts, which the OFL requires in each copy.
for font in Manrope JetBrainsMono; do
    if [[ ! -s "/usr/share/licenses/lambent/LICENSE.$font" ]]; then
        echo "::error::missing the license text of the font $font" >&2
        exit 1
    fi
done

# The completion scripts, each the one that lambentctl prints for its shell.
# Debian has a zsh folder of its own.
zsh_folder=/usr/share/zsh/site-functions
if [[ -f /etc/debian_version ]]; then
    zsh_folder=/usr/share/zsh/vendor-completions
fi
declare -A scripts=(
    [bash]=/usr/share/bash-completion/completions/lambentctl
    [zsh]="$zsh_folder/_lambentctl"
    [fish]=/usr/share/fish/vendor_completions.d/lambentctl.fish
)
for shell in "${!scripts[@]}"; do
    if [[ "$(lambentctl completion "$shell")" != "$(cat "${scripts[$shell]}")" ]]; then
        echo "::error::${scripts[$shell]} is not the $shell completion script of lambentctl" >&2
        exit 1
    fi
done

# The man page. A container image can leave out the file, so ask the package.
if command -v rpm >/dev/null && rpm -q lambent >/dev/null 2>&1; then
    files="$(rpm -ql lambent)"
elif command -v dpkg >/dev/null; then
    files="$(dpkg -L lambent)"
else
    files="$(pacman -Qlq lambent)"
fi
if ! grep -q '/man1/lambentctl\.1' <<<"$files"; then
    echo "::error::the package has no man page of lambentctl" >&2
    exit 1
fi

lambentctl --version
QT_QPA_PLATFORM=offscreen lambent --version
