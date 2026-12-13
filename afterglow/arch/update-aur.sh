#!/bin/bash
# Update Afterglow AUR PKGBUILD with new version and hash
# Usage: ./update-aur.sh <version> <sha256> [PKGBUILD] [pkgrel]
# SPDX-FileCopyrightText: 2026 Phosphor Works Team
# SPDX-License-Identifier: GPL-3.0-or-later

set -euo pipefail

VERSION="${1:-}"
SHA256="${2:-}"
PKGBUILD="${3:-PKGBUILD}"
PKGREL="${4:-1}"

if [[ -z "$VERSION" || -z "$SHA256" ]]; then
    echo "Usage: $0 <version> <sha256> [PKGBUILD] [pkgrel]"
    echo "Example: $0 0.1.0 abc123..."
    echo "Example: $0 0.1.0 abc123... PKGBUILD 2   # rebuild-only republish"
    exit 1
fi

if [[ ! "$PKGREL" =~ ^[1-9][0-9]*$ ]]; then
    echo "Error: pkgrel must be a positive integer, got: $PKGREL" >&2
    exit 1
fi

if [[ ! -f "$PKGBUILD" ]]; then
    echo "Error: PKGBUILD not found: $PKGBUILD" >&2
    exit 1
fi

echo "Updating $PKGBUILD to version $VERSION-$PKGREL"

sed -i "s/^pkgver=.*/pkgver=$VERSION/" "$PKGBUILD"

# Rewrite only the first sha256sums entry (source[0], the release tarball).
# The entries after it are the pinned dependency archives written by
# tools/recipe-pins.py and stay untouched.
awk -v sum="$SHA256" '
  !done && /^sha256sums=\(\047[^\047]*\047\)$/ {
    print "sha256sums=(\047" sum "\047)"
    done = 1
    next
  }
  !done && /^sha256sums=\($/ { in_block = 1; print; next }
  in_block && /^\)/ { in_block = 0; print; next }
  in_block && !done && /^[[:space:]]*\047[^\047]*\047[[:space:]]*(#.*)?$/ {
    print "    \047" sum "\047"
    done = 1
    next
  }
  { print }
  END {
    if (!done) {
      print "sha256sums: no first entry found to rewrite" > "/dev/stderr"
      exit 1
    }
  }
' "$PKGBUILD" > "$PKGBUILD.new"
mv "$PKGBUILD.new" "$PKGBUILD"

# shellcheck disable=SC1090
if ! (source "$PKGBUILD" && [[ ${#source[@]} -eq ${#sha256sums[@]} && "${sha256sums[0]}" == "$SHA256" ]]); then
    echo "Error: $PKGBUILD has a sha256sums array that does not match its source array after the rewrite" >&2
    exit 1
fi

sed -i "s/^pkgrel=.*/pkgrel=$PKGREL/" "$PKGBUILD"

echo "Updated $PKGBUILD:"
grep -E "^(pkgver|pkgrel|sha256sums)" "$PKGBUILD" | head -6

if command -v makepkg &> /dev/null; then
    echo "Generating .SRCINFO..."
    makepkg -p "$PKGBUILD" --printsrcinfo > .SRCINFO
    echo "Done"
else
    echo "Warning: makepkg not found, .SRCINFO not generated"
    echo "Run 'makepkg -p $PKGBUILD --printsrcinfo > .SRCINFO' manually"
fi
