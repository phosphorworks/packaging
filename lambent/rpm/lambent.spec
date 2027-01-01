# SPDX-FileCopyrightText: 2026 Phosphor Works Team
# SPDX-License-Identifier: GPL-3.0-or-later
#
# The RPM recipe of Lambent, a desktop shell for Wayland in QML.
#
# Lambent has no release yet. .github/workflows/app-packages.yml of the
# packaging repository builds this recipe from Lambent's default branch, sets
# Version to the version in Lambent's project() call, and publishes nothing.
#
# Requires Qt 6.11 and KF6 6.26.

Name:           lambent
Version:        0.0.0
Release:        1%{?dist}
Summary:        Desktop shell for Wayland, written in QML

# GPL-3.0-or-later: Lambent. LGPL-2.1-or-later: the private copy of the
# Phosphor libraries and the surface decoration packs. BSL-1.0: the jsoncons
# headers that phosphor-fsloader compiles in. MIT and HPND-sell-variant: the
# Wayland protocols that phosphor-wayland compiles in.
# BSD-3-Clause and GPL-3.0-or-later: shaders of the decoration packs.
# CC-BY-SA-4.0: the icons of the branding release. CC0-1.0: the AppStream
# metadata. OFL-1.1: the fonts Manrope and JetBrains Mono, which
# Phosphor.Design compiles in.
License:        GPL-3.0-or-later AND LGPL-2.1-or-later AND MIT AND BSL-1.0 AND BSD-3-Clause AND HPND-sell-variant AND CC-BY-SA-4.0 AND CC0-1.0 AND OFL-1.1
URL:            https://github.com/phosphorworks/Lambent
Source0:        %{url}/archive/refs/tags/v%{version}/%{name}-%{version}.tar.gz

# The archives that the build compiles or installs, each pinned (version, URL
# and SHA-256) in Lambent's cmake/LambentDependencies.cmake, and Luau and
# jsoncons in cmake/PhosphorDependencies.cmake of the pinned phosphor-libs
# commit. The #/ fragment stores each under the FILE name of its pin. %%build
# gives the source directory to CMake as PHOSPHOR_DEPS_ARCHIVES, which checks
# each archive against its pin before it unpacks it, so the build never reaches
# the network. rpm has no hash field, so the hash is in the comment above each
# Source line. This spec names none of them: before a build,
# tools/recipe-pins.py of this repository replaces the "pinned-archives"
# marker lines with one Source line for each archive and the bundled()
# provides with the versions of the pins, from the pin files of the source
# tree that is built.
# pinned-archives: rpm-sources
# Fedora's policy for bundled libraries: security tools track it. The tree of
# phosphor-libs configures with Luau, but no library that Lambent installs
# holds it.
# pinned-archives: rpm-provides jsoncons

ExclusiveArch:  x86_64 aarch64

BuildRequires:  cmake >= 3.25
BuildRequires:  ninja-build
BuildRequires:  gcc-c++
BuildRequires:  extra-cmake-modules >= 6.26.0
BuildRequires:  pkgconfig(wayland-scanner)
BuildRequires:  qt6-qtbase-devel >= 6.11.0
BuildRequires:  qt6-qtbase-private-devel
BuildRequires:  qt6-qtdeclarative-devel
BuildRequires:  qt6-qtshadertools-devel
BuildRequires:  qt6-qtsvg-devel
BuildRequires:  qt6-qtwayland-devel
BuildRequires:  kf6-kirigami-devel >= 6.26.0
BuildRequires:  wayland-devel
BuildRequires:  libxkbcommon-devel
BuildRequires:  vulkan-headers
# phosphor-service-files writes zip archives with libarchive.
BuildRequires:  pkgconfig(libarchive) >= 3.6
# The service libraries of phosphor-shell-libs: audio (PipeWire), the
# PolicyKit agent, the lock screen (PAM) and external-display brightness
# (DDC/CI).
BuildRequires:  pkgconfig(libpipewire-0.3) >= 1.0.0
BuildRequires:  polkit-qt6-1-devel
BuildRequires:  pkgconfig(polkit-gobject-1)
BuildRequires:  pam-devel
BuildRequires:  pkgconfig(ddcutil)
BuildRequires:  systemd-rpm-macros

# The settings app, which shows the pages of Lambent.
Requires:       facet
# rpm finds the shared libraries from the sonames. The QML modules are not
# libraries that the executables link.
Requires:       qt6-qtdeclarative
Requires:       qt6-qtsvg
Requires:       qt6-qtwayland
Requires:       kf6-kirigami >= 6.26.0
Requires:       hicolor-icon-theme
# phosphor-service-files reads the type of a file from this database. Qt on
# Arch and Debian requires it already.
Requires:       shared-mime-info

# The KDE Frameworks floor of the build. Each KDE Frameworks release adds API,
# and its libraries have no symbol versions. Thus the soname requirements also
# accept an older release than the one that the build compiled against. The
# code of an app can use newer API when its build finds it (version checks
# such as KCONFIG_VERSION). A PlasmaZones package built against KF 6.33 thus
# installed over KF 6.32, and plasmazonesd then stopped on an undefined symbol.
# Qt needs no such floor: its symbol versions (Qt_6.11) are in the soname
# requirements.
#
# This spec-local dependency generator reads each ELF file of the package and
# finds each KDE Frameworks library that the file links (libKF6*, libKirigami*).
# For each one, it requires the build root package that owns the library, at
# the version of the build or later. For example, a package that links KConfig
# and builds against KF 6.33 requires kf6-kconfig(x86-64) >= 6.33.0 on Fedora,
# and libKF6ConfigCore6(x86-64) >= 6.33.0 on openSUSE. Thus the floor follows
# each build, with no list of libraries or package names to keep current.
#
# rpm ignores the exit status of a generator, but it stops the build on a
# malformed dependency. Thus a library that no package owns stops the build.
# When the generator gives no floor at all, the build passes. The CI build
# jobs thus check each package with tools/check-kf6-floor.sh of the packaging
# repository. The query format ends with a space, because rpm passes no
# backslash escape through to rpm -qf. With the space, two owners of one
# library give two requirements on one line, which rpm reads correctly. The
# generator is a %%define, because a %%global expands the escaped query format
# too early.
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

# Spec-local dependency generator: reads the installed ABI manifest at
# %%{_datadir}/phosphor-works/lambent/facet-abi.txt and emits exact
# `facet-abi(<kebab-repo>) = <digest>` Requires so lambent installs only
# alongside a Facet build matching the header digests that AbiStamp verifies at
# run time.
%global __facetabi_path ^%{_datadir}/phosphor-works/lambent/facet-abi\.txt$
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
Lambent is a desktop shell for Wayland, written in QML. Its bar shows the
windows of each screen in their positions. Its panels open as layer surfaces
and bar drawers anchored to the bar. It runs under each Wayland compositor
that has wlr-layer-shell.

%prep
%autosetup -n Lambent-%{version}

%build
# No %%check: the test suite needs a session D-Bus and a Wayland display. The
# CI of Lambent runs it, and the Nix package runs it in its sandbox.
%cmake \
    -DCMAKE_BUILD_TYPE=RelWithDebInfo \
    -DBUILD_TESTING=OFF \
    -DPHOSPHOR_DEPS_ARCHIVES=%{_sourcedir}
%cmake_build

%install
%cmake_install
# phosphor-components_*.qm and phosphor-settings_*.qm ship from Facet, which
# lambent requires.
rm -f %{buildroot}%{_datadir}/phosphor-works/translations/phosphor-components_*.qm
rm -f %{buildroot}%{_datadir}/phosphor-works/translations/phosphor-settings_*.qm
rmdir --ignore-fail-on-non-empty %{buildroot}%{_datadir}/phosphor-works/translations 2>/dev/null || :
test -s %{buildroot}%{_datadir}/phosphor-works/lambent/facet-abi.txt ||
    { echo "missing: %{_datadir}/phosphor-works/lambent/facet-abi.txt" >&2; exit 1; }

%post
%systemd_user_post lambent.service

%preun
%systemd_user_preun lambent.service

%files
%license LICENSES/GPL-3.0-or-later.txt
%license LICENSES/LGPL-2.1-or-later.txt
# The notices of the code that the Phosphor libraries compile in, which their
# CMake installs in the license directory of the app (PHOSPHOR_EMBED_APP).
%license %{_datadir}/licenses/%{name}/
%doc README.md
%{_bindir}/lambent
%{_bindir}/lambentctl
%{_mandir}/man1/lambentctl.1*
%{_datadir}/bash-completion/completions/lambentctl
%{_datadir}/zsh/site-functions/_lambentctl
%{_datadir}/fish/vendor_completions.d/lambentctl.fish
# The private copy of the Phosphor libraries and their layer-shell plugin.
# The executables find them through their $ORIGIN run paths, so nothing is in
# the linker cache. The suite directory above it is shared by every Phosphor
# app.
%dir %{_libdir}/phosphor-works
%{_libdir}/phosphor-works/%{name}/
# The settings pages of Lambent for Facet.
%dir %{_libdir}/qt6/plugins/phosphor-works
%dir %{_libdir}/qt6/plugins/phosphor-works/control
%{_libdir}/qt6/plugins/phosphor-works/control/lambent.so
# The shell tree, the decoration packs and the other data of the suite.
%{_datadir}/phosphor-works/
%{_datadir}/applications/org.phosphor_works.Lambent.desktop
%{_datadir}/metainfo/org.phosphor_works.Lambent.metainfo.xml
%{_datadir}/icons/hicolor/*/apps/org.phosphor_works.Lambent*
# The icons for light themes. No other package owns this theme directory.
%{_datadir}/icons/hicolor-light/
%{_datadir}/dbus-1/services/org.freedesktop.impl.portal.desktop.lambent.service
%{_datadir}/xdg-desktop-portal/portals/lambent.portal
%{_userunitdir}/lambent.service

%changelog
* Sun Dec 06 2026 Phosphor Works Team <fuddlesworth@users.noreply.github.com> - 0.0.0-1
- Build-only recipe. Lambent has no release yet.
