# SPDX-FileCopyrightText: 2026 Phosphor Works Team
# SPDX-License-Identifier: GPL-3.0-or-later
#
# The RPM recipe of phosphor-mode-scrolling (the scrolling placement settings
# control module for Facet).
#
# phosphor-mode-scrolling has no release yet. .github/workflows/app-packages.yml
# and facet-packages.yml of the packaging repository build this recipe from its
# default branch, set Version to the version in project(), and publish nothing.
#
# Requires Qt 6.11.

Name:           phosphor-mode-scrolling
Version:        0.0.0
Release:        1%{?dist}
Summary:        Scrolling placement settings control module for Facet

License:        LGPL-2.1-or-later
URL:            https://github.com/phosphorworks/phosphor-mode-scrolling
Source0:        %{url}/archive/refs/tags/v%{version}/%{name}-%{version}.tar.gz

# The archives that the build compiles from, each pinned (version, URL and
# SHA-256) in cmake/PhosphorModeScrollingDependencies.cmake, and Luau and
# jsoncons in cmake/PhosphorDependencies.cmake of the pinned phosphor-libs
# commit. The #/ fragment stores each under the FILE name of its pin. %%build
# gives the source directory to CMake as PHOSPHOR_DEPS_ARCHIVES, which checks
# each archive against its pin before it unpacks it, so the build never reaches
# the network. rpm has no hash field, so the hash is in the comment above each
# Source line. This spec names none of them: before a build,
# tools/recipe-pins.py of this repository replaces the "pinned-archives"
# marker line with one Source line for each archive, from the pin files of the
# source tree that is built.
# pinned-archives: rpm-sources

ExclusiveArch:  x86_64 aarch64

BuildRequires:  cmake >= 3.25
%if 0%{?suse_version}
BuildRequires:  ninja
%else
BuildRequires:  ninja-build
%endif
BuildRequires:  gcc-c++
BuildRequires:  pkgconf-pkg-config
BuildRequires:  extra-cmake-modules >= 6.26.0
BuildRequires:  pkgconfig(wayland-scanner)
%if 0%{?suse_version}
BuildRequires:  cmake(Qt6Core) >= 6.11.0
BuildRequires:  cmake(Qt6Concurrent)
BuildRequires:  cmake(Qt6DBus)
BuildRequires:  cmake(Qt6Gui)
BuildRequires:  cmake(Qt6Qml)
BuildRequires:  cmake(Qt6Quick)
BuildRequires:  cmake(Qt6QuickControls2)
BuildRequires:  cmake(Qt6ShaderTools)
BuildRequires:  cmake(Qt6ShaderToolsPrivate)
BuildRequires:  cmake(Qt6WaylandClient)
BuildRequires:  cmake(Qt6WaylandClientPrivate)
BuildRequires:  cmake(Qt6Widgets)
BuildRequires:  qt6-core-private-devel
BuildRequires:  qt6-gui-private-devel
BuildRequires:  qt6-quick-private-devel
BuildRequires:  qt6-svg-devel
BuildRequires:  vulkan-devel
%else
BuildRequires:  qt6-qtbase-devel >= 6.11.0
BuildRequires:  qt6-qtbase-private-devel
BuildRequires:  qt6-qtdeclarative-devel
BuildRequires:  qt6-qtshadertools-devel
BuildRequires:  qt6-qtsvg-devel
BuildRequires:  qt6-qtwayland-devel
BuildRequires:  vulkan-headers
%endif
BuildRequires:  pkgconfig(wayland-client) >= 1.22
BuildRequires:  pkgconfig(wayland-protocols) >= 1.37
# Native PipeWire audio capture for phosphor-audio, compiled in-tree with
# phosphor-libs.
BuildRequires:  pkgconfig(libpipewire-0.3) >= 1.0.0

Requires:       facet
Requires:       phosphor-placement-settings
%if 0%{?suse_version}
Requires:       qt6-declarative-imports
%else
Requires:       qt6-qtbase >= 6.11.0
Requires:       qt6-qtdeclarative
%endif

# Spec-local dependency generator: reads the installed ABI manifest at
# %%{_datadir}/phosphor-works/phosphor-mode-scrolling/control-abi.txt and emits
# exact `facet-abi(<kebab-repo>) = <digest>` Requires so
# phosphor-mode-scrolling installs only alongside a Facet and
# phosphor-placement-settings build matching the header digests that AbiStamp
# verifies at run time.
%global _local_file_attrs facetabi
%global __facetabi_path ^%{_datadir}/phosphor-works/phosphor-mode-scrolling/control-abi\.txt$
%define __facetabi_requires /bin/sh -c '\
    while read -r file; do\
        emitted=0\
        while read -r repo ver digest extra || [ -n "$repo" ]; do\
            [ -n "$repo" ] || continue\
            norm=$(printf "%%s" "$repo" | sed -E "s/([a-z0-9])([A-Z])/\\1-\\2/g; s/([A-Z]+)([A-Z][a-z])/\\1-\\2/g" | tr "[:upper:]" "[:lower:]")\
            if [ -n "$extra" ]; then\
                echo "facetabi: malformed line in $file: $repo $ver $digest $extra" >&2\
                echo "!bad-facet-abi-$norm"\
                continue\
            fi\
            case "$digest" in\
                [0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f]) ;;\
                *) echo "facetabi: bad digest in $file: $repo $ver $digest" >&2; echo "!bad-facet-abi-$norm"; continue ;;\
            esac\
            echo "facet-abi($norm) = $digest"\
            emitted=1\
        done < "$file"\
        if [ "$emitted" -eq 0 ]; then\
            echo "facetabi: no capability emitted from $file" >&2\
            echo "!empty-facet-abi"\
        fi\
    done'

%description
The scrolling placement settings control module for Facet. It provides
scrolling strip, column, template, and tab configuration pages for compatible
phosphor-works placement hosts such as PlasmaZones and Phosphor.

%prep
%autosetup -n phosphor-mode-scrolling-%{version}

%build
%if 0%{?suse_version}
%define __builder ninja
%endif
# No %%check: the CI of phosphor-mode-scrolling runs the test suite, and the
# Nix package runs it in its sandbox.
%cmake \
    -DCMAKE_BUILD_TYPE=RelWithDebInfo \
    -DBUILD_TESTING=OFF \
    -DPHOSPHOR_EMBED_APP=facet \
    -DPHOSPHOR_MODE_SCROLLING_BUILD_ENGINE=OFF \
    -DPHOSPHORSHORTCUTS_USE_KGLOBALACCEL=OFF \
    -DPHOSPHOR_DEPS_ARCHIVES=%{_sourcedir}
%cmake_build

%install
%cmake_install
# Keep only placement-scrolling.so and control-abi.txt. The embedded libraries
# under %%{_libdir}/phosphor-works/facet and sibling placement modules belong
# to facet and phosphor-placement-settings.
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
install -Dm755 "%{buildroot}%{_libdir}/qt6/plugins/phosphor-works/control/placement-scrolling.so" \
    "$stage/placement-scrolling.so"
install -Dm644 "%{buildroot}%{_datadir}/phosphor-works/phosphor-mode-scrolling/control-abi.txt" \
    "$stage/control-abi.txt"
rm -rf "%{buildroot}"
install -Dm755 "$stage/placement-scrolling.so" \
    "%{buildroot}%{_libdir}/qt6/plugins/phosphor-works/control/placement-scrolling.so"
install -Dm644 "$stage/control-abi.txt" \
    "%{buildroot}%{_datadir}/phosphor-works/phosphor-mode-scrolling/control-abi.txt"

so=%{buildroot}%{_libdir}/qt6/plugins/phosphor-works/control/placement-scrolling.so
test -f "$so" || { echo "missing: $so" >&2; exit 1; }
dyn=$(readelf -d "$so")
printf '%%s\n' "$dyn" | grep -E 'Library r(un)?path: \[\$ORIGIN/\.\./\.\./\.\./\.\./phosphor-works/facet\]' >/dev/null ||
    { echo "wrong run path: $so" >&2; exit 1; }
test -s "%{buildroot}%{_datadir}/phosphor-works/phosphor-mode-scrolling/control-abi.txt" ||
    { echo "missing: %{_datadir}/phosphor-works/phosphor-mode-scrolling/control-abi.txt" >&2; exit 1; }

%files
%license LICENSES/LGPL-2.1-or-later.txt
%doc README.md
%dir %{_libdir}/qt6/plugins/phosphor-works
%dir %{_libdir}/qt6/plugins/phosphor-works/control
%{_libdir}/qt6/plugins/phosphor-works/control/placement-scrolling.so
%dir %{_datadir}/phosphor-works
%dir %{_datadir}/phosphor-works/phosphor-mode-scrolling
%{_datadir}/phosphor-works/phosphor-mode-scrolling/control-abi.txt

%changelog
* Fri Jan 01 2027 Phosphor Works Team <fuddlesworth@users.noreply.github.com> - 0.0.0-1
- Build-only recipe for phosphor-mode-scrolling. phosphor-mode-scrolling has no release yet.
