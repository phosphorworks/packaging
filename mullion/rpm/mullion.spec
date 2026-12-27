# SPDX-FileCopyrightText: 2026 Phosphor Works Team
# SPDX-License-Identifier: GPL-3.0-or-later
#
# The RPM recipe of Mullion, the layout and scrolling template editor for
# PlasmaZones and Phosphor.
#
# Mullion has no release yet. .github/workflows/app-packages.yml of the
# packaging repository builds this recipe from Mullion's default branch, sets
# Version to the version in Mullion's project() call, and publishes nothing.
#
# Requires Qt 6.11.

Name:           mullion
Version:        0.0.0
Release:        1%{?dist}
Summary:        Layout and scrolling template editor for PlasmaZones and Phosphor

# GPL-3.0-or-later: Mullion. LGPL-2.1-or-later: MullionCore and the private
# copy of the Phosphor libraries. MIT and BSL-1.0: jsoncons headers compiled
# into phosphor-fsloader (jsoncons is BSL-1.0 with grisu3 under MIT).
# HPND-sell-variant: Wayland protocols compiled into phosphor-wayland (pulled
# transitively by phosphor-screens-runtime). CC-BY-SA-4.0: the icons of the
# branding release. CC0-1.0: the desktop entry and AppStream metadata.
# OFL-1.1: the fonts Manrope and JetBrains Mono, which Phosphor.Design
# compiles in.
License:        GPL-3.0-or-later AND LGPL-2.1-or-later AND MIT AND BSL-1.0 AND HPND-sell-variant AND CC-BY-SA-4.0 AND CC0-1.0 AND OFL-1.1
URL:            https://github.com/phosphorworks/Mullion
Source0:        %{url}/archive/refs/tags/v%{version}/%{name}-%{version}.tar.gz

# The archives that the build compiles or installs, each pinned (version, URL
# and SHA-256) in Mullion's cmake/MullionDependencies.cmake, and Luau and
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
# phosphor-libs configures with Luau, but no library that Mullion installs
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
BuildRequires:  vulkan-headers
# Native PipeWire audio capture for phosphor-audio, compiled in-tree with
# phosphor-libs.
BuildRequires:  pkgconfig(libpipewire-0.3) >= 1.0.0

# rpm finds the shared libraries from the sonames. The QML modules and Qt
# plugins are loaded at run time, so no soname autoreq names them.
Requires:       qt6-qtdeclarative
Requires:       qt6-qtsvg
Requires:       qt6-qtwayland
Requires:       hicolor-icon-theme

%description
Mullion is a standalone visual editor for window snapping layouts and scrolling
templates used by PlasmaZones and Phosphor. Arrange zones on a canvas, edit
fixed and relative geometries, and save layouts shared across both hosts over
IPC.

%prep
%autosetup -n Mullion-%{version}

%build
# No %%check: the CI of Mullion runs the test suite, and the Nix package runs
# it in its sandbox.
%cmake \
    -DCMAKE_BUILD_TYPE=RelWithDebInfo \
    -DBUILD_TESTING=OFF \
    -DPHOSPHOR_DEPS_ARCHIVES=%{_sourcedir}
%cmake_build

%install
%cmake_install

%files
# The license texts (GPL-3.0-or-later, LGPL-2.1-or-later, CC0-1.0,
# CC-BY-SA-4.0) and the notices of the code and fonts that Mullion and its
# embedded Phosphor libraries compile in, installed in the license directory of
# the app (PHOSPHOR_EMBED_APP).
%license %{_datadir}/licenses/%{name}/
%doc README.md
%{_bindir}/mullion
# MullionCore and the private copy of the Phosphor libraries. The executable
# finds them through its $ORIGIN run path, so nothing is in the linker cache.
# The suite directory above it is shared by every Phosphor app.
%dir %{_libdir}/phosphor-works
%{_libdir}/phosphor-works/%{name}/
%{_datadir}/applications/org.phosphor_works.Mullion.desktop
%{_datadir}/metainfo/org.phosphor_works.Mullion.metainfo.xml
%{_datadir}/icons/hicolor/*/apps/org.phosphor_works.Mullion*
# The icons for light themes. No other package owns this theme directory.
%{_datadir}/icons/hicolor-light/

%changelog
* Sun Dec 27 2026 Phosphor Works Team <fuddlesworth@users.noreply.github.com> - 0.0.0-1
- Build-only recipe. Mullion has no release yet.
