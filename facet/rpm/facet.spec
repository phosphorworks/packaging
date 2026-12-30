# SPDX-FileCopyrightText: 2026 Phosphor Works Team
# SPDX-License-Identifier: GPL-3.0-or-later
#
# The RPM recipe of Facet and its phosphor-placement-settings subpackage.
#
# Facet has no release yet. .github/workflows/app-packages.yml of the packaging
# repository builds this recipe from Facet's default branch, sets Version to
# the version in Facet's project() call, and publishes nothing.
#
# Requires Qt 6.11 and KF6 6.26.

Name:           facet
Version:        0.0.0
Release:        1%{?dist}
Summary:        Settings application for the phosphor-works suite

# GPL-3.0-or-later: Facet. LGPL-2.1-or-later: the private copy of the Phosphor
# libraries. MIT: Luau (compiled into phosphor-scripting), grisu3 in jsoncons,
# and Wayland protocols. BSL-1.0: jsoncons headers compiled into
# phosphor-fsloader. HPND-sell-variant: Wayland protocols compiled into
# phosphor-wayland. CC-BY-SA-4.0: the icons of the branding release. CC0-1.0:
# the AppStream metadata. OFL-1.1: the fonts Manrope and JetBrains Mono, which
# Phosphor.Design compiles in.
License:        GPL-3.0-or-later AND LGPL-2.1-or-later AND MIT AND BSL-1.0 AND HPND-sell-variant AND CC-BY-SA-4.0 AND CC0-1.0 AND OFL-1.1
URL:            https://github.com/phosphorworks/Facet
Source0:        %{url}/archive/refs/tags/v%{version}/%{name}-%{version}.tar.gz

# The archives that the build compiles or installs, each pinned (version, URL
# and SHA-256) in Facet's cmake/FacetDependencies.cmake, and Luau and jsoncons
# in cmake/PhosphorDependencies.cmake of the pinned phosphor-libs commit. The
# #/ fragment stores each under the FILE name of its pin. %%build gives the
# source directory to CMake as PHOSPHOR_DEPS_ARCHIVES, which checks each
# archive against its pin before it unpacks it, so the build never reaches the
# network. rpm has no hash field, so the hash is in the comment above each
# Source line. This spec names none of them: before a build,
# tools/recipe-pins.py of this repository replaces the "pinned-archives"
# marker lines with one Source line for each archive and the bundled()
# provides with the versions of the pins, from the pin files of the source
# tree that is built.
# pinned-archives: rpm-sources
# Fedora's policy for bundled libraries: security tools track it.
# pinned-archives: rpm-provides luau jsoncons

ExclusiveArch:  x86_64 aarch64

BuildRequires:  cmake >= 3.25
BuildRequires:  ninja-build
BuildRequires:  gcc-c++
BuildRequires:  pkgconf-pkg-config
BuildRequires:  extra-cmake-modules >= 6.26.0
BuildRequires:  pkgconfig(wayland-scanner)
BuildRequires:  qt6-qtbase-devel >= 6.11.0
BuildRequires:  qt6-qtbase-private-devel
BuildRequires:  qt6-qtdeclarative-devel
BuildRequires:  qt6-qtshadertools-devel
BuildRequires:  qt6-qtsvg-devel
BuildRequires:  qt6-qttools-devel
BuildRequires:  qt6-qtwayland-devel
BuildRequires:  kf6-kirigami-devel >= 6.26.0
BuildRequires:  pkgconfig(wayland-client) >= 1.22
BuildRequires:  pkgconfig(wayland-protocols) >= 1.37
BuildRequires:  vulkan-headers
# Native PipeWire audio capture for phosphor-audio, compiled in-tree with
# phosphor-libs and embedded for placement.so.
BuildRequires:  pkgconfig(libpipewire-0.3) >= 1.0.0

# rpm finds the shared libraries (including libpipewire-0.3) from the sonames.
# The QML modules and Qt plugins are loaded at run time, so no soname autoreq
# names them.
Requires:       qt6-qtbase >= 6.11.0
Requires:       qt6-qtdeclarative
Requires:       qt6-qtshadertools
Requires:       qt6-qtsvg
Requires:       qt6-qtwayland >= 6.11.0
Requires:       kf6-kirigami >= 6.26.0
# The pages that still use Kirigami are hard to read with the Fusion style,
# which Facet takes when this one is not installed.
Requires:       kf6-qqc2-desktop-style
Requires:       hicolor-icon-theme
# Desktop file, metainfo, icons and translations move here from PlasmaZones 3.7.
Conflicts:      plasmazones < 4.0

# Spec-local dependency generators (colon-separated):
#
# 1. kf6floor: requires the KDE Frameworks version of the build for each
#    libKF6* and libKirigami* library linked by ELF files, because KDE
#    Frameworks libraries carry no symbol versions. Checked in CI by
#    tools/check-kf6-floor.sh.
#
# 2. facetabi: reads the installed ABI manifests under
#    %{_datadir}/phosphor-works/facet/ and emits exact
#    `facet-abi(<kebab-repo>) = <digest>` Provides so app packages can require
#    the exact header digest that AbiStamp verifies at run time.
#    placement-abi.txt emits only phosphor-engine-libs because facet already
#    provides phosphor-libs and phosphor-placement-settings requires the exact
#    same version of facet.
%global _local_file_attrs kf6floor:facetabi
%global __kf6floor_magic ^(setuid,? )?(setgid,? )?(sticky )?ELF (32|64)-bit.*$
%global __kf6floor_exclude_path ^/usr/lib/debug/
%define __kf6floor_requires /bin/sh -c '\
    while read -r file; do objdump -p "$file"; done |\
    while read -r tag lib; do\
        case "$tag $lib" in "NEEDED libKF6"* | "NEEDED libKirigami"*) echo "$lib";; esac\
    done | sort -u |\
    while read -r lib; do\
        if dep=$(rpm -qf --qf "%%{NAME}%{?_isa} >= %%|EPOCH?{%%{EPOCH}:}:{}|%%{VERSION} " "%{_libdir}/$lib"); then\
            echo "$dep"\
        else\
            echo "kf6floor: no package owns %{_libdir}/$lib" >&2\
            echo "!no-package-owns-%{_libdir}/$lib"\
        fi\
    done'

%global __facetabi_path ^%{_datadir}/phosphor-works/facet/(facet|placement)-abi\.txt$
%define __facetabi_provides /bin/sh -c '\
    while read -r file; do\
        emitted=0\
        while read -r repo ver digest extra; do\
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
            case "$file" in\
                */facet-abi.txt)\
                    echo "facet-abi($norm) = $digest"\
                    emitted=1\
                    ;;\
                */placement-abi.txt)\
                    if [ "$norm" = "phosphor-engine-libs" ]; then\
                        echo "facet-abi($norm) = $digest"\
                        emitted=1\
                    fi\
                    ;;\
            esac\
        done < "$file"\
        if [ "$emitted" -eq 0 ]; then\
            echo "facetabi: no capability emitted from $file" >&2\
            echo "!empty-facet-abi"\
        fi\
    done'

%description
Facet is the settings application for the phosphor-works suite. Each installed
application registers its settings pages as a control module plugin. Facet
provides sidebar navigation, global search, staged Apply and Discard controls,
deep links, and aggregated release notes across installed modules.

%package -n phosphor-placement-settings
Summary:        Placement settings control module for Facet
License:        GPL-3.0-or-later AND LGPL-2.1-or-later
Requires:       facet%{?_isa} = %{version}-%{release}
# placement.so and its translation catalogs move here from PlasmaZones 3.7.
Conflicts:      plasmazones < 4.0

%description -n phosphor-placement-settings
The shared placement settings control module for Facet. It provides snapping,
tiling, scrolling, rules, shader, and animation configuration pages for
compatible phosphor-works placement hosts such as PlasmaZones and Phosphor.

%prep
%autosetup -n Facet-%{version}

%build
# No %%check: the CI of Facet runs the test suite, and the Nix package runs it
# in its sandbox.
%cmake \
    -DCMAKE_BUILD_TYPE=RelWithDebInfo \
    -DBUILD_TESTING=OFF \
    -DPHOSPHORSHORTCUTS_USE_KGLOBALACCEL=OFF \
    -DPHOSPHOR_DEPS_ARCHIVES=%{_sourcedir}
%cmake_build

%install
%cmake_install
# phosphor-engine-libs installs bundled algorithms, layouts and scrolling
# templates into %%{_datadir}/phosphor-works/. Those host-owned data trees
# belong to placement hosts (PlasmaZones, Phosphor), not Facet.
rm -rf \
    %{buildroot}%{_datadir}/phosphor-works/algorithms \
    %{buildroot}%{_datadir}/phosphor-works/layouts \
    %{buildroot}%{_datadir}/phosphor-works/scrolling-templates
# The placement control modules load through Facet's module catalog and reach
# the private libraries four levels up from
# %%{_libdir}/qt6/plugins/phosphor-works/control.
for mod in placement placement-snapping placement-tiling placement-scrolling; do
    so=%{buildroot}%{_libdir}/qt6/plugins/phosphor-works/control/${mod}.so
    test -f "$so" || { echo "missing: $so" >&2; exit 1; }
    dyn=$(readelf -d "$so")
    printf '%%s\n' "$dyn" | grep -E 'Library r(un)?path: \[\$ORIGIN/\.\./\.\./\.\./\.\./phosphor-works/facet\]' >/dev/null ||
        { echo "wrong run path: $so" >&2; exit 1; }
done

for file in \
    %{_libdir}/phosphor-works/%{name}/libPhosphorControl.so.0 \
    %{_datadir}/phosphor-works/facet/facet-abi.txt \
    %{_datadir}/phosphor-works/facet/placement-abi.txt \
    %{_datadir}/phosphor-works/translations/facet_de.qm \
    %{_datadir}/phosphor-works/translations/control-module-placement_de.qm \
    %{_datadir}/phosphor-works/translations/phosphor-components_de.qm \
    %{_datadir}/phosphor-works/translations/phosphor-settings_en.qm \
    %{_datadir}/licenses/%{name}/GPL-3.0-or-later.txt \
    %{_datadir}/licenses/%{name}/LGPL-2.1-or-later.txt \
    %{_datadir}/licenses/%{name}/CC0-1.0.txt \
    %{_datadir}/licenses/%{name}/CC-BY-SA-4.0.txt \
    %{_datadir}/licenses/%{name}/LICENSE.Lua \
    %{_datadir}/licenses/%{name}/LICENSE.Luau \
    %{_datadir}/licenses/%{name}/LICENSE.jsoncons \
    %{_datadir}/licenses/%{name}/LICENSE.wayland-protocols \
    %{_datadir}/licenses/%{name}/LICENSE.Manrope \
    %{_datadir}/licenses/%{name}/LICENSE.JetBrainsMono; do
    test -s "%{buildroot}$file" || { echo "missing: $file" >&2; exit 1; }
done

%files
# The license texts (GPL-3.0-or-later, LGPL-2.1-or-later, CC0-1.0,
# CC-BY-SA-4.0) and the notices of the code and fonts that Facet and its
# embedded Phosphor libraries compile in, installed in the license directory of
# the app (PHOSPHOR_EMBED_APP).
%license %{_datadir}/licenses/%{name}/
%doc README.md
%{_bindir}/facet
# The private copy of the Phosphor libraries and shared QML modules. Facet and
# placement.so find them through their $ORIGIN run paths, so nothing is in the
# linker cache. The suite directory above it is shared by every Phosphor app.
%dir %{_libdir}/phosphor-works
%{_libdir}/phosphor-works/%{name}/
%{_datadir}/applications/org.phosphor_works.Facet.desktop
%{_datadir}/metainfo/org.phosphor_works.Facet.metainfo.xml
%{_datadir}/icons/hicolor/*/apps/org.phosphor_works.Facet*
# The icons for light themes. No other package owns this theme directory.
%{_datadir}/icons/hicolor-light/
%dir %{_datadir}/phosphor-works
%dir %{_datadir}/phosphor-works/facet
%{_datadir}/phosphor-works/facet/facet-abi.txt
%{_datadir}/phosphor-works/facet/pluau.d.luau
%dir %{_datadir}/phosphor-works/translations
%{_datadir}/phosphor-works/translations/facet_*.qm
%{_datadir}/phosphor-works/translations/phosphor-components_*.qm
%{_datadir}/phosphor-works/translations/phosphor-settings_*.qm

%files -n phosphor-placement-settings
%license LICENSES/GPL-3.0-or-later.txt
%license LICENSES/LGPL-2.1-or-later.txt
%dir %{_libdir}/qt6/plugins/phosphor-works
%dir %{_libdir}/qt6/plugins/phosphor-works/control
%{_libdir}/qt6/plugins/phosphor-works/control/placement.so
%{_libdir}/qt6/plugins/phosphor-works/control/placement-snapping.so
%{_libdir}/qt6/plugins/phosphor-works/control/placement-tiling.so
%{_libdir}/qt6/plugins/phosphor-works/control/placement-scrolling.so
%dir %{_datadir}/phosphor-works
%dir %{_datadir}/phosphor-works/facet
%{_datadir}/phosphor-works/facet/placement-abi.txt
%dir %{_datadir}/phosphor-works/translations
%{_datadir}/phosphor-works/translations/control-module-placement_*.qm

%changelog
* Mon Dec 28 2026 Phosphor Works Team <fuddlesworth@users.noreply.github.com> - 0.0.0-1
- Build-only recipe for facet and phosphor-placement-settings. Facet has no release yet.
