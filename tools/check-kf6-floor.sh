#!/bin/sh
# SPDX-FileCopyrightText: 2026 Phosphor Works Team
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Checks the KDE Frameworks floor of built RPM packages. The kf6floor
# dependency generator of each app spec requires, for each KDE Frameworks
# library that the package links, the package that owns the library in the
# build root, at the version of the build or later. rpm stops the build only
# when no package owns a library. When the generator gives no floor (objdump
# is missing, or the spec lost the generator), the build passes and the
# package has no floor. This check fails then.
#
# Usage: check-kf6-floor.sh RPM...
# Run it in the build root of the packages, after rpmbuild. For each
# libKF6* or libKirigami* soname that a package requires, it finds the package
# that owns the library, as the generator does. It fails when the package has
# no "<owner>(<arch>) >= <version>" requirement at the version of the owner in
# the build root. Thus a static floor of the spec cannot stand in for it.

set -eu

if [ "$#" -eq 0 ]; then
    echo "usage: check-kf6-floor.sh RPM..." >&2
    exit 2
fi

libdir=$(rpm --eval '%{_libdir}')
status=0
for package in "$@"; do
    requires=$(rpm -qp --requires "$package")
    sonames=$(printf '%s\n' "$requires" | sed -n 's/^\(lib\(KF6\|Kirigami\)[^ (]*\.so\.[0-9][0-9]*\)(.*$/\1/p' | sort -u)
    for soname in $sonames; do
        if ! owners=$(rpm -qf --qf '%{NAME} %|EPOCH?{%{EPOCH}:}:{}|%{VERSION}\n' "$libdir/$soname"); then
            echo "error: $package: no package owns $libdir/$soname" >&2
            status=1
            continue
        fi
        while read -r owner version; do
            floor=$(printf '%s\n' "$requires" | awk -v owner="$owner(" -v version="$version" 'index($1, owner) == 1 && $2 == ">=" && $3 "" == version')
            if [ -z "$floor" ]; then
                echo "error: $package requires $soname, but has no \"$owner(<arch>) >= $version\" requirement. The kf6floor generator of the spec gave no floor." >&2
                status=1
            else
                echo "$package: $soname: $floor"
            fi
        done <<EOF
$owners
EOF
    done
done
exit "$status"
