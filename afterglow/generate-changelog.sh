#!/bin/bash
# SPDX-FileCopyrightText: 2026 Phosphor Works Team
# SPDX-License-Identifier: GPL-3.0-or-later
# Generate Afterglow packaging changelogs from CHANGELOG.md
#
# Usage:
#   ./generate-changelog.sh debian   [version] [revision]  - Generate debian/changelog
#   ./generate-changelog.sh rpm      [version] [revision]  - Update %changelog in RPM spec
#   ./generate-changelog.sh notes    <version>             - Print GitHub release notes to stdout
#   ./generate-changelog.sh all      [version] [revision]  - Generate both debian and rpm
#
# If version is omitted for debian/rpm/all, all dated versions are included.
# If CHANGELOG.md has no dated section yet (such as a pre-release dry run with
# only "## Unreleased"), passing [version] falls back to the Unreleased section
# with today's UTC date so packaging dry runs produce valid changelogs and notes.
# Revision defaults to 1 and is the packaging revision (-r<N>) for a rebuild.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
CHANGELOG="$PROJECT_DIR/CHANGELOG.md"
MAINTAINER="Phosphor Works Team <fuddlesworth@users.noreply.github.com>"

if [[ ! -f "$CHANGELOG" ]]; then
    echo "Error: CHANGELOG.md not found at $CHANGELOG" >&2
    exit 1
fi

# Parse dated sections of CHANGELOG.md into structured data.
# Outputs lines: VERSION|DATE|BULLET for each entry.
parse_changelog() {
    awk '
    /^## \[/ {
        i = index($0, "[")
        j = index($0, "]")
        version = substr($0, i+1, j-i-1)
        k = index($0, "] - ")
        date = substr($0, k+4)
        if (version == "Unreleased" || version == "unreleased") {
            version = ""
            date = ""
        }
        next
    }
    /^## / {
        version = ""
        date = ""
        next
    }
    /^### / { next }
    /^- / && version {
        line = substr($0, 3)
        printf "%s|%s|%s\n", version, date, line
    }
    /^  / && version {
        gsub(/^  /, "", $0)
        printf "%s|%s|  %s\n", version, date, $0
    }
    /^$/ { next }
    /^[^#\-\[ *]/ && version {
        printf "%s|%s|%s\n", version, date, $0
    }
    ' "$CHANGELOG"
}

# Parse the Unreleased section as a fallback when no dated section exists yet.
parse_unreleased() {
    local fallback_version="$1"
    local fallback_date
    fallback_date="$(LC_ALL=C date -u '+%Y-%m-%d')"
    awk -v ver="$fallback_version" -v dt="$fallback_date" '
    /^## (\[?[Uu]nreleased\]?)/ { in_unrel = 1; next }
    /^## / { if (in_unrel) exit }
    !in_unrel { next }
    /^### / { next }
    /^- / {
        line = substr($0, 3)
        printf "%s|%s|%s\n", ver, dt, line
        next
    }
    /^  / {
        gsub(/^  /, "", $0)
        printf "%s|%s|  %s\n", ver, dt, $0
        next
    }
    /^$/ { next }
    /^[^#\-\[ *]/ {
        printf "%s|%s|%s\n", ver, dt, $0
    }
    ' "$CHANGELOG"
}

# Emit changelog entries, falling back to Unreleased when filter_version has
# no dated section yet.
collect_entries() {
    local filter_version="${1:-}"
    local data
    data="$(parse_changelog)"
    if [[ -n "$filter_version" ]]; then
        local filtered
        filtered="$(printf '%s\n' "$data" | awk -F'|' -v v="$filter_version" '$1 == v')"
        if [[ -n "$filtered" ]]; then
            printf '%s\n' "$filtered"
            return 0
        fi
        parse_unreleased "$filter_version"
        return 0
    fi
    if [[ -n "$data" ]]; then
        printf '%s\n' "$data"
    fi
}

# Convert ISO date (2026-02-05) to RFC 2822 (Wed, 05 Feb 2026 00:00:00 +0000)
iso_to_rfc2822() {
    LC_ALL=C date -d "$1" -u '+%a, %d %b %Y %H:%M:%S +0000' 2>/dev/null || \
    python3 -c "
from datetime import datetime
d = datetime.strptime('$1', '%Y-%m-%d')
print(d.strftime('%a, %d %b %Y 00:00:00 +0000'))
" 2>/dev/null || \
    echo "$1"
}

# Convert ISO date (2026-02-05) to RPM format (Wed Feb  5 2026)
iso_to_rpm() {
    LC_ALL=C date -d "$1" -u '+%a %b %e %Y' 2>/dev/null || \
    python3 -c "
from datetime import datetime
d = datetime.strptime('$1', '%Y-%m-%d')
print(d.strftime('%a %b ') + str(d.day).rjust(2) + d.strftime(' %Y'))
" 2>/dev/null || \
    echo "$1"
}

# Generate Debian changelog
generate_debian() {
    local filter_version="${1:-}"
    local revision="${2:-1}"
    local outfile="$SCRIPT_DIR/debian/changelog"
    local current_version="" current_date=""
    local current_version_seen=""

    while IFS='|' read -r version date bullet; do
        [[ -z "$version" ]] && continue

        if [[ "$version" != "$current_version" ]]; then
            if [[ -n "$current_version" ]]; then
                if [[ -z "$current_date" ]]; then
                    echo "Error: changelog entry for $current_version is missing a date" >&2
                    exit 1
                fi
                echo ""
                echo " -- $MAINTAINER  $(iso_to_rfc2822 "$current_date")"
                echo ""
            fi

            current_version="$version"
            current_date="$date"
            local entry_revision=1
            if [[ -z "$current_version_seen" ]]; then
                entry_revision="$revision"
                current_version_seen=1
            fi
            echo "afterglow ($version-$entry_revision) unstable; urgency=medium"
            echo ""
        fi

        if [[ "$bullet" == "  "* ]]; then
            echo "   $bullet"
        else
            echo "  * $bullet"
        fi
    done < <(collect_entries "$filter_version") > "$outfile"

    if [[ -n "$current_version" ]]; then
        if [[ -z "$current_date" ]]; then
            echo "Error: changelog entry for $current_version is missing a date" >&2
            exit 1
        fi
        {
            echo ""
            echo " -- $MAINTAINER  $(iso_to_rfc2822 "$current_date")"
            echo ""
        } >> "$outfile"
    else
        echo "Error: no changelog entries found in $CHANGELOG" >&2
        exit 1
    fi

    echo "Generated $outfile" >&2
}

# Generate RPM %changelog section and splice into spec
generate_rpm() {
    local filter_version="${1:-}"
    local revision="${2:-1}"
    local specfile="$SCRIPT_DIR/rpm/afterglow.spec"
    local current_version="" current_date="" current_version_seen=""
    local tmpfile
    tmpfile=$(mktemp)

    while IFS='|' read -r version date bullet; do
        [[ -z "$version" ]] && continue

        if [[ "$version" != "$current_version" ]]; then
            if [[ -n "$current_version" ]]; then
                echo ""
            fi

            current_version="$version"
            current_date="$date"
            local entry_revision=1
            if [[ -z "$current_version_seen" ]]; then
                entry_revision="$revision"
                current_version_seen=1
            fi
            echo "* $(iso_to_rpm "$date") Phosphor Works Team <fuddlesworth@users.noreply.github.com> - $version-$entry_revision"
        fi

        # Escape RPM macros so a literal % in changelog text is not expanded.
        bullet="${bullet//%/%%}"

        if [[ "$bullet" == "  "* ]]; then
            echo " $bullet"
        else
            echo "- $bullet"
        fi
    done < <(collect_entries "$filter_version") > "$tmpfile"

    if [[ ! -s "$tmpfile" ]]; then
        echo "Error: no changelog entries found in $CHANGELOG" >&2
        rm -f "$tmpfile"
        exit 1
    fi

    if [[ -f "$specfile" ]]; then
        if ! grep -q '^%changelog' "$specfile"; then
            echo "Error: $specfile is missing a %changelog marker; refusing to splice" >&2
            rm -f "$tmpfile"
            exit 1
        fi
        local headfile
        headfile=$(mktemp)
        sed '/^%changelog/q' "$specfile" > "$headfile"
        cat "$headfile" "$tmpfile" > "$specfile"
        rm -f "$headfile"
        echo "Updated %changelog in $specfile" >&2
    else
        echo "Error: $specfile not found" >&2
        rm -f "$tmpfile"
        exit 1
    fi

    rm -f "$tmpfile"
}

# Extract release notes for a specific version (markdown). Falls back to the
# Unreleased section when no dated section exists for that version yet.
generate_notes() {
    local version="${1:-}"
    if [[ -z "$version" ]]; then
        echo "Error: version required for notes output" >&2
        exit 1
    fi

    local notes
    notes="$(awk -v ver="$version" '
    /^## \[/ {
        if (found) exit
        if (index($0, "[" ver "]")) { found=1; next }
    }
    found && /^\[/ { exit }
    found { print }
    ' "$CHANGELOG" | sed -e :a -e '/^[[:space:]]*$/{ $d; N; ba; }')"

    if [[ -z "$notes" ]]; then
        notes="$(awk '
        /^## (\[?[Uu]nreleased\]?)/ { found=1; next }
        found && /^## / { exit }
        found && /^\[/ { exit }
        found { print }
        ' "$CHANGELOG" | sed -e :a -e '/^[[:space:]]*$/{ $d; N; ba; }')"
    fi

    printf '%s\n' "$notes"
}

REVISION="${3:-1}"
require_revision() {
    if [[ ! "$REVISION" =~ ^[1-9][0-9]*$ ]]; then
        echo "Error: revision must be a positive integer, got: $REVISION" >&2
        exit 1
    fi
}

case "${1:-}" in
    debian)
        require_revision
        generate_debian "${2:-}" "$REVISION"
        ;;
    rpm)
        require_revision
        generate_rpm "${2:-}" "$REVISION"
        ;;
    notes)
        generate_notes "${2:-}"
        ;;
    all)
        require_revision
        generate_debian "${2:-}" "$REVISION"
        generate_rpm "${2:-}" "$REVISION"
        ;;
    *)
        echo "Usage: $0 {debian|rpm|notes|all} [version] [revision]" >&2
        exit 1
        ;;
esac
