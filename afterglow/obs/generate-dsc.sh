#!/bin/bash
# SPDX-FileCopyrightText: 2026 Phosphor Works Team
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Generate the OBS Debian recipe (afterglow.dsc) from debian/control.
#
# Usage:
#   ./generate-dsc.sh <version> [revision] [outfile]
#
# OBS builds .deb targets from a .dsc recipe rather than from debian/control,
# and its dependency resolver reads Build-Depends out of that .dsc before
# debtransform assembles the real source package. Deriving Build-Depends here
# keeps debian/control the single source of truth for build dependencies.
# Source, Binary, Architecture, Maintainer, Homepage and Standards-Version
# live in the heredoc below and must match debian/control.
#
# The .dsc has no Files:/Checksums-Sha256: section. OBS runs debtransform
# (obs-build), which takes the tarball named on the DEBTRANSFORM-TAR line,
# folds in the debian.* files, and regenerates the source package with real
# checksums.
#
# DEBTRANSFORM-TAR names afterglow_<version>.orig.tar.gz (the tag's tree plus
# the pinned dependency archives at packaging/deps, where debian/rules points
# CMake). The line is required because download_files also fetches every
# Source of afterglow.spec into the same OBS package for RPM targets, and
# without DEBTRANSFORM-TAR debtransform aborts when it finds several tarballs.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
CONTROL="$SCRIPT_DIR/../debian/control"

VERSION="${1:-}"
REVISION="${2:-1}"
OUTFILE="${3:-$SCRIPT_DIR/afterglow.dsc}"

if [[ -z "$VERSION" ]]; then
    echo "Usage: $0 <version> [revision] [outfile]" >&2
    exit 1
fi

if [[ ! -f "$CONTROL" ]]; then
    echo "Error: $CONTROL not found" >&2
    exit 1
fi

# Flatten the multi-line Build-Depends field into the single logical line a
# .dsc uses. Continuation lines start with whitespace; the field ends at the
# next field name or a blank line. Comment lines are skipped rather than
# ending the field, matching dpkg's parsing of debian/control.
BUILD_DEPENDS="$(awk '
    /^Build-Depends:/ { collecting = 1; sub(/^Build-Depends:[[:space:]]*/, ""); if ($0 != "") print; next }
    !collecting { next }
    /^#/ { next }
    /^[[:space:]]/ {
        sub(/^[[:space:]]+/, ""); sub(/[[:space:]]+$/, "")
        if ($0 ~ /^#/ || $0 == "") next
        print; next
    }
    { collecting = 0 }
' "$CONTROL" | paste -sd' ' - | sed 's/,$//')"

if [[ -z "$BUILD_DEPENDS" ]]; then
    echo "Error: could not parse Build-Depends from $CONTROL" >&2
    exit 1
fi

# Canary that the field was found and read completely rather than truncating
# at an inline comment before the Qt Quick private header dependency.
if [[ "$BUILD_DEPENDS" != *"qt6-declarative-private-dev"* ]]; then
    echo "Error: parsed Build-Depends is missing qt6-declarative-private-dev, field likely renamed or misparsed" >&2
    echo "Got: $BUILD_DEPENDS" >&2
    exit 1
fi

# A `#` surviving the flatten means a comment was folded into the dependency
# list as a bogus token, which dpkg would reject on OBS.
if [[ "$BUILD_DEPENDS" == *"#"* ]]; then
    echo "Error: parsed Build-Depends contains a comment marker" >&2
    echo "Got: $BUILD_DEPENDS" >&2
    exit 1
fi

cat > "$OUTFILE" << EOF
Format: 3.0 (quilt)
Source: afterglow
Binary: afterglow
Architecture: any
Version: $VERSION-$REVISION
Maintainer: Phosphor Works Team <fuddlesworth@users.noreply.github.com>
Homepage: https://github.com/phosphorworks/Afterglow
Standards-Version: 4.7.0
Build-Depends: $BUILD_DEPENDS
DEBTRANSFORM-TAR: afterglow_$VERSION.orig.tar.gz
EOF

echo "Generated $OUTFILE (version $VERSION-$REVISION)" >&2
