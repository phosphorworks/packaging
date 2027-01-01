# SPDX-FileCopyrightText: 2026 Phosphor Works Team
# SPDX-License-Identifier: GPL-3.0-or-later
#
# The RPM recipe of Afterglow, a terminal for Wayland.
#
# Afterglow has no release yet. .github/workflows/app-packages.yml of the
# packaging repository builds this recipe from Afterglow's default branch,
# sets Version to the version in Afterglow's project() call, and publishes
# nothing.
#
# Requires Qt 6.11.

Name:           afterglow
Version:        0.0.0
Release:        1%{?dist}
Summary:        Terminal for Wayland with shader effects and Luau scripts

# GPL-3.0-or-later: Afterglow. LGPL-2.1-or-later: the private copy of the
# Phosphor libraries, and glibc, which the static aglow holds. MIT and
# BSL-1.0: the Luau runtime and the jsoncons headers that phosphor-libs
# compiles in. MIT and HPND-sell-variant: the Wayland protocols that
# phosphor-wayland compiles in. Zlib, BSD-2-Clause, libpng-2.0, IJG,
# BSD-3-Clause and MIT: zlib-ng, xxHash, libpng, libjpeg-turbo, libwebp and
# Little CMS. Unicode-3.0: the Unicode Character Database. CC-BY-SA-4.0: the
# icons of the branding release. CC0-1.0: the AppStream metadata. OFL-1.1: the
# fonts Manrope and JetBrains Mono, which Phosphor.Design compiles in.
License:        GPL-3.0-or-later AND LGPL-2.1-or-later AND MIT AND BSL-1.0 AND HPND-sell-variant AND Zlib AND BSD-2-Clause AND BSD-3-Clause AND libpng-2.0 AND IJG AND Unicode-3.0 AND CC-BY-SA-4.0 AND CC0-1.0 AND OFL-1.1
URL:            https://github.com/phosphorworks/Afterglow
Source0:        %{url}/archive/refs/tags/v%{version}/%{name}-%{version}.tar.gz

# The archives that the build compiles or installs, each pinned (version, URL
# and SHA-256) in Afterglow's cmake/AfterglowDependencies.cmake, and Luau and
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
# Fedora's policy for bundled libraries: security tools track these.
# pinned-archives: rpm-provides luau jsoncons zlib-ng xxhash libpng libjpeg-turbo libwebp lcms2

ExclusiveArch:  x86_64 aarch64

BuildRequires:  cmake >= 3.25
%if 0%{?suse_version}
BuildRequires:  ninja
%else
BuildRequires:  ninja-build
%endif
BuildRequires:  gcc
BuildRequires:  gcc-c++
BuildRequires:  pkgconf-pkg-config
# phosphor-libs configures with KDE's CMake modules.
BuildRequires:  extra-cmake-modules
BuildRequires:  pkgconfig(wayland-scanner)
BuildRequires:  pkgconfig(wayland-client)
BuildRequires:  pkgconfig(xkbcommon)
# Native PipeWire audio capture for phosphor-audio.
BuildRequires:  pkgconfig(libpipewire-0.3) >= 1.0.0
BuildRequires:  pkgconfig(freetype2)
BuildRequires:  pkgconfig(harfbuzz)
BuildRequires:  pkgconfig(fribidi)
BuildRequires:  pkgconfig(fontconfig)
BuildRequires:  pkgconfig(libpcre2-8)
BuildRequires:  pkgconfig(libsystemd)
# phosphor-packages unpacks the archives of packages with it.
BuildRequires:  pkgconfig(libarchive) >= 3.6
# The SIMD code of libjpeg-turbo.
%ifarch x86_64
BuildRequires:  nasm
%endif
%if 0%{?suse_version}
BuildRequires:  cmake(Qt6Core) >= 6.11.0
BuildRequires:  cmake(Qt6Concurrent)
BuildRequires:  cmake(Qt6DBus)
BuildRequires:  cmake(Qt6Gui)
BuildRequires:  cmake(Qt6Network)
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
# tic compiles the terminfo entry.
BuildRequires:  ncurses-devel
# The static C runtime of aglow (gcc-c++ carries libstdc++.a on openSUSE).
BuildRequires:  glibc-devel-static
%else
BuildRequires:  qt6-qtbase-devel >= 6.11.0
BuildRequires:  qt6-qtbase-private-devel
BuildRequires:  qt6-qtdeclarative-devel
BuildRequires:  qt6-qtshadertools-devel
BuildRequires:  qt6-qtsvg-devel
BuildRequires:  qt6-qtwayland-devel
BuildRequires:  vulkan-headers
# tic compiles the terminfo entry.
BuildRequires:  ncurses
# The static C and C++ runtimes of aglow.
BuildRequires:  glibc-static
BuildRequires:  libstdc++-static
%endif

# The settings app, which shows the pages of Afterglow.
Requires:       facet
# rpm finds the shared libraries from the sonames. The QML modules, Qt plugins
# and the Vulkan loader are loaded at run time, so no soname autoreq names them.
%if 0%{?suse_version}
Requires:       qt6-declarative-imports
Requires:       libQt6Svg6
Requires:       qt6-wayland
Requires:       libvulkan1
Recommends:     libvulkan_radeon
Recommends:     libvulkan_intel
%else
Requires:       qt6-qtdeclarative
Requires:       qt6-qtsvg
Requires:       qt6-qtwayland
Requires:       vulkan-loader
Recommends:     mesa-vulkan-drivers
%endif
Requires:       hicolor-icon-theme
# afterglow pkg add, update and sync run git for a Git source.
Requires:       git-core
Recommends:     bash-completion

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
# %%{_datadir}/phosphor-works/afterglow/facet-abi.txt and emits exact
# `facet-abi(<kebab-repo>) = <digest>` Requires so afterglow installs only
# alongside a Facet build matching the header digests that AbiStamp verifies at
# run time.
%global __facetabi_path ^%{_datadir}/phosphor-works/afterglow/facet-abi\.txt$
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
Afterglow is a terminal for Linux and Wayland. It uses Qt and Vulkan to
render text and visual effects. It has tabs, split panes, sessions that keep
running without a window (afterglow mux), shell integration for Bash, Zsh and
Fish, inline images, shader effects and Luau scripts and packages.

aglow is a static client for file transfer, drag and drop, images and the
clipboard, also on remote hosts.

%prep
%autosetup -n Afterglow-%{version}

%build
# No %%check: the test suite needs a Wayland display and a Vulkan driver for a
# part of its tests. The CI of Afterglow runs it, and the Nix package runs it
# in its sandbox.
%if 0%{?suse_version}
%define __builder ninja
%endif
%cmake \
    -DCMAKE_BUILD_TYPE=RelWithDebInfo \
    -DBUILD_TESTING=OFF \
    -DPHOSPHOR_DEPS_ARCHIVES=%{_sourcedir}
%cmake_build

%install
%cmake_install
# phosphor-components_*.qm and phosphor-settings_*.qm ship from Facet, which
# afterglow requires.
rm -f %{buildroot}%{_datadir}/phosphor-works/translations/phosphor-components_*.qm
rm -f %{buildroot}%{_datadir}/phosphor-works/translations/phosphor-settings_*.qm
rmdir --ignore-fail-on-non-empty %{buildroot}%{_datadir}/phosphor-works/translations 2>/dev/null || :
test -s %{buildroot}%{_datadir}/phosphor-works/afterglow/facet-abi.txt ||
    { echo "missing: %{_datadir}/phosphor-works/afterglow/facet-abi.txt" >&2; exit 1; }

%files
%license LICENSES/GPL-3.0-or-later.txt
%license LICENSES/LGPL-2.1-or-later.txt
# The license texts and the notices of the code that the programs compile in.
%license %{_datadir}/licenses/afterglow/
%doc README.md
%{_bindir}/afterglow
%{_bindir}/aglow
%{_bindir}/aglow-mux
# The private copy of the Phosphor libraries and their layer-shell plugin.
# The executables find them through their $ORIGIN run paths, so nothing is in
# the linker cache. The suite directory above it is shared by every Phosphor
# app.
%dir %{_libdir}/phosphor-works
%{_libdir}/phosphor-works/%{name}/
# The settings pages of Afterglow for Facet.
%dir %{_libdir}/qt6/plugins/phosphor-works
%dir %{_libdir}/qt6/plugins/phosphor-works/control
%{_libdir}/qt6/plugins/phosphor-works/control/afterglow.so
# The shaders, themes, shell integration and the other data.
%{_datadir}/phosphor-works/
%{_datadir}/applications/org.phosphor_works.Afterglow.desktop
%{_datadir}/metainfo/org.phosphor_works.Afterglow.metainfo.xml
%{_datadir}/icons/hicolor/*/apps/org.phosphor_works.Afterglow*
# The icons for light themes. No other package owns this theme directory.
%{_datadir}/icons/hicolor-light/
%{_datadir}/terminfo/a/afterglow
# openSUSE: own the shell completion directories so OBS's unowned-directory
# check passes when bash-completion, zsh and fish are not hard Requires.
%if 0%{?suse_version}
%dir %{_datadir}/bash-completion
%dir %{_datadir}/bash-completion/completions
%dir %{_datadir}/zsh
%dir %{_datadir}/zsh/site-functions
%dir %{_datadir}/fish
%dir %{_datadir}/fish/vendor_completions.d
%endif
%{_datadir}/bash-completion/completions/afterglow
%{_datadir}/bash-completion/completions/aglow
%{_datadir}/zsh/site-functions/_afterglow
%{_datadir}/zsh/site-functions/_aglow
%{_datadir}/fish/vendor_completions.d/afterglow.fish
%{_datadir}/fish/vendor_completions.d/aglow.fish

%changelog
* Sun Dec 06 2026 Phosphor Works Team <fuddlesworth@users.noreply.github.com> - 0.0.0-1
- Build-only recipe. Afterglow has no release yet.
