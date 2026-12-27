# SPDX-FileCopyrightText: 2026 Phosphor Works Team
# SPDX-License-Identifier: GPL-3.0-or-later
#
# The RPM recipe of Phosphor, the Wayland compositor of the phosphor-works suite.
#
# Phosphor has no release yet. .github/workflows/app-packages.yml of the
# packaging repository builds this recipe from Phosphor's default branch, sets
# Version to the version in Phosphor's project() call, and publishes nothing.
#
# Requires Qt 6.11 and KF6 6.26.

Name:           phosphor
Version:        0.0.0
Release:        1%{?dist}
Summary:        Wayland compositor with a Vulkan QRhi renderer and in-process placement

# GPL-3.0-or-later: Phosphor. LGPL-2.1-or-later: the private copy of the
# Phosphor libraries and the shader packs. MIT: Luau (compiled into
# phosphor-scripting) and Wayland protocols. BSL-1.0: the jsoncons headers
# that phosphor-fsloader compiles in. HPND-sell-variant: Wayland protocols.
# BSD-3-Clause and GPL-3.0-or-later: shaders of the shader packs.
# CC-BY-SA-4.0: the cursor themes of the branding release. OFL-1.1: the
# fonts Manrope and JetBrains Mono, which Phosphor.Design compiles in.
License:        GPL-3.0-or-later AND LGPL-2.1-or-later AND MIT AND BSL-1.0 AND BSD-3-Clause AND HPND-sell-variant AND CC-BY-SA-4.0 AND OFL-1.1
URL:            https://github.com/phosphorworks/Phosphor
Source0:        %{url}/archive/refs/tags/v%{version}/%{name}-%{version}.tar.gz

# The archives that the build compiles or installs, each pinned (version, URL
# and SHA-256) in Phosphor's cmake/PhosphorCompositorDependencies.cmake, and
# Luau and jsoncons in cmake/PhosphorDependencies.cmake of the pinned
# phosphor-libs commit. The #/ fragment stores each under the FILE name of its
# pin. %%build gives the source directory to CMake as PHOSPHOR_DEPS_ARCHIVES,
# which checks each archive against its pin before it unpacks it, so the build
# never reaches the network. rpm has no hash field, so the hash is in the
# comment above each Source line. This spec names none of them: before a build,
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
BuildRequires:  qt6-qtwayland-devel
BuildRequires:  kf6-kirigami-devel >= 6.26.0
BuildRequires:  pkgconfig(wayland-server) >= 1.22
BuildRequires:  pkgconfig(wayland-client) >= 1.22
BuildRequires:  pkgconfig(wayland-protocols) >= 1.37
BuildRequires:  pkgconfig(libdrm) >= 2.4.100
BuildRequires:  pkgconfig(libudev)
BuildRequires:  pkgconfig(libinput)
BuildRequires:  pkgconfig(libseat)
BuildRequires:  pkgconfig(xkbcommon) >= 1.5.0
# Native PipeWire audio capture for phosphor-audio.
BuildRequires:  pkgconfig(libpipewire-0.3) >= 1.0.0
BuildRequires:  pkgconfig(xcb)
BuildRequires:  pkgconfig(xcb-composite)
BuildRequires:  pkgconfig(xcb-icccm)
BuildRequires:  pkgconfig(xcb-sync)
BuildRequires:  pkgconfig(xcb-xfixes)
BuildRequires:  vulkan-headers
BuildRequires:  vulkan-loader-devel
BuildRequires:  systemd-rpm-macros

# rpm finds the shared libraries from the sonames. The QML modules and
# libvulkan.so.1 (loaded via dlopen) are not linked directly by the binaries.
Requires:       qt6-qtdeclarative
Requires:       qt6-qtsvg
Requires:       qt6-qtwayland
Requires:       kf6-kirigami >= 6.26.0
Requires:       vulkan-loader
Recommends:     mesa-vulkan-drivers
Recommends:     xorg-x11-server-Xwayland
Recommends:     mullion

%description
Phosphor is the Wayland compositor of the phosphor-works suite. It pairs a
Qt-free data-oriented core with a Vulkan QRhi renderer and native DRM/KMS and
nested Wayland backends. It also includes rootless XWayland, in-process window
placement, and shader effects.

%prep
%autosetup -n Phosphor-%{version}

%build
# No %%check: the test suite needs a Vulkan driver and a Wayland runtime. The
# CI of Phosphor runs it, and the Nix package runs it in its sandbox.
%cmake \
    -DCMAKE_BUILD_TYPE=RelWithDebInfo \
    -DBUILD_TESTING=OFF \
    -DPHOSPHOR_DEPS_ARCHIVES=%{_sourcedir}
%cmake_build

%install
%cmake_install
install -Dm644 %{_vpath_builddir}/_phosphor_deps/phosphor-libs-*/COPYING.LESSER \
    %{buildroot}%{_datadir}/licenses/%{name}/COPYING.LESSER

%files
%license LICENSES/GPL-3.0-or-later.txt
# The notices of the code that Phosphor and the Phosphor libraries compile in
# (including COPYING.LESSER for the embedded LGPL-2.1-or-later libraries),
# installed in the license directory of the app (PHOSPHOR_EMBED_APP).
%license %{_datadir}/licenses/%{name}/
%doc README.md
%{_bindir}/phosphor
%{_bindir}/phosphorctl
%{_mandir}/man1/phosphorctl.1*
%{_datadir}/bash-completion/completions/phosphorctl
%{_datadir}/zsh/site-functions/_phosphorctl
%{_datadir}/fish/vendor_completions.d/phosphorctl.fish
# The private copy of the Phosphor libraries. The executables find them through
# their $ORIGIN run paths, so nothing is in the linker cache. The suite
# directory above it is shared by every Phosphor app.
%dir %{_libdir}/phosphor-works
%{_libdir}/phosphor-works/%{name}/
%dir %{_libdir}/qt6/plugins/phosphor-works
%dir %{_libdir}/qt6/plugins/phosphor-works/control
%{_libdir}/qt6/plugins/phosphor-works/control/placement.so
%{_libdir}/qt6/plugins/phosphor-works/control/phosphor.so
%{_datadir}/phosphor-works/
%{_datadir}/icons/Phosphor/
%{_datadir}/icons/Phosphor-Light/
%{_datadir}/wayland-sessions/phosphor.desktop
%{_datadir}/xdg-desktop-portal/phosphor-portals.conf
%{_userunitdir}/phosphor-session.target

%changelog
* Tue Dec 15 2026 Phosphor Works Team <fuddlesworth@users.noreply.github.com> - 0.0.0-1
- Build-only recipe. Phosphor has no release yet.
