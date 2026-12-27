# SPDX-FileCopyrightText: 2026 Phosphor Works Team
# SPDX-License-Identifier: GPL-3.0-or-later
#
# The RPM recipe of Lanthorn, a moddable Wayland greeter for greetd and
# Phosphor.
#
# Lanthorn has no release yet. .github/workflows/app-packages.yml of the
# packaging repository builds this recipe from Lanthorn's default branch, sets
# Version to the version in Lanthorn's project() call, and publishes nothing.
#
# Requires Qt 6.11.

Name:           lanthorn
Version:        0.0.0
Release:        1%{?dist}
Summary:        Moddable Wayland greeter for greetd and Phosphor

# GPL-3.0-or-later: Lanthorn. LGPL-2.1-or-later: LanthornCore and the private
# copy of the Phosphor libraries. MIT and BSL-1.0: jsoncons headers compiled
# into phosphor-fsloader (jsoncons is BSL-1.0 with grisu3 under MIT), and MIT
# Wayland protocols. HPND-sell-variant: Wayland protocols compiled into
# phosphor-wayland. CC-BY-SA-4.0: the icons of the branding release. CC0-1.0:
# the desktop entry and AppStream metadata. OFL-1.1: the fonts Manrope and
# JetBrains Mono, which Phosphor.Design compiles in.
License:        GPL-3.0-or-later AND LGPL-2.1-or-later AND MIT AND BSL-1.0 AND HPND-sell-variant AND CC-BY-SA-4.0 AND CC0-1.0 AND OFL-1.1
URL:            https://github.com/phosphorworks/Lanthorn
Source0:        %{url}/archive/refs/tags/v%{version}/%{name}-%{version}.tar.gz

# The archives that the build compiles or installs, each pinned (version, URL
# and SHA-256) in Lanthorn's cmake/LanthornDependencies.cmake, and Luau and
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
# phosphor-libs configures with Luau, but no library that Lanthorn installs
# holds it.
# pinned-archives: rpm-provides jsoncons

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
BuildRequires:  qt6-qtwayland-devel
BuildRequires:  pkgconfig(wayland-client) >= 1.22
BuildRequires:  pkgconfig(wayland-protocols) >= 1.37
BuildRequires:  pkgconfig(xkbcommon)
BuildRequires:  vulkan-headers
# phosphor-packages unpacks package archives with libarchive.
BuildRequires:  pkgconfig(libarchive) >= 3.6
# Native PipeWire audio capture for phosphor-audio, compiled in-tree with
# phosphor-libs.
BuildRequires:  pkgconfig(libpipewire-0.3) >= 1.0.0

# rpm finds the shared libraries from the sonames. The QML modules and Qt
# plugins are loaded at run time, so no soname autoreq names them.
Requires:       qt6-qtdeclarative
Requires:       qt6-qtsvg
Requires:       qt6-qtwayland
Requires:       hicolor-icon-theme
Suggests:       greetd
Suggests:       phosphor

%description
Lanthorn is a Wayland login greeter for greetd and the Phosphor compositor. It
authenticates users through greetd and launches Wayland and X11 sessions.

Lanthorn supports system-installed widgets, themes, layouts, and shader packs
using the Phosphor Works appearance format. A built-in fallback layout keeps
login available when a mod fails to load.

%prep
%autosetup -n Lanthorn-%{version}

%build
# No %%check: the CI of Lanthorn runs the test suite, and the Nix package runs
# it in its sandbox.
%cmake \
    -DCMAKE_BUILD_TYPE=RelWithDebInfo \
    -DBUILD_TESTING=OFF \
    -DPHOSPHOR_DEPS_ARCHIVES=%{_sourcedir}
%cmake_build

%install
%cmake_install

%files
%license LICENSES/GPL-3.0-or-later.txt
%license LICENSES/LGPL-2.1-or-later.txt
%license LICENSES/CC0-1.0.txt
# The notices of the code and fonts that Lanthorn's embedded Phosphor libraries
# compile in, installed in the license directory of the app (PHOSPHOR_EMBED_APP).
%license %{_datadir}/licenses/%{name}/
%doc README.md
%{_bindir}/lanthorn
# LanthornCore, the private copy of the Phosphor libraries, and their
# layer-shell plugin. The executable finds them through its $ORIGIN run path,
# so nothing is in the linker cache. The suite directory above it is shared by
# every Phosphor app.
%dir %{_libdir}/phosphor-works
%{_libdir}/phosphor-works/%{name}/
%{_datadir}/applications/org.phosphor_works.Lanthorn.desktop
%{_datadir}/metainfo/org.phosphor_works.Lanthorn.metainfo.xml
%{_datadir}/icons/hicolor/*/apps/org.phosphor_works.Lanthorn*
# The icons for light themes. No other package owns this theme directory.
%{_datadir}/icons/hicolor-light/

%changelog
* Sun Dec 27 2026 Phosphor Works Team <fuddlesworth@users.noreply.github.com> - 0.0.0-1
- Build-only recipe. Lanthorn has no release yet.
