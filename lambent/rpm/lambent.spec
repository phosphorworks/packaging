# SPDX-FileCopyrightText: 2026 Phosphor Works Team
# SPDX-License-Identifier: GPL-3.0-or-later
#
# The RPM recipe of Lambent, a desktop shell for Wayland in QML.
#
# Lambent has no release yet. .github/workflows/app-packages.yml of the
# packaging repository builds this recipe from Lambent's default branch, sets
# Version to the version in Lambent's project() call, and publishes nothing.
#
# Requires Qt 6.10 and KF6 6.26.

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
# metadata.
License:        GPL-3.0-or-later AND LGPL-2.1-or-later AND MIT AND BSL-1.0 AND BSD-3-Clause AND HPND-sell-variant AND CC-BY-SA-4.0 AND CC0-1.0
URL:            https://github.com/phosphorworks/Lambent
Source0:        %{url}/archive/refs/tags/v%{version}/%{name}-%{version}.tar.gz

# The archives that the build compiles or installs, each pinned (version, URL
# and SHA-256) in Lambent's cmake/LambentDependencies.cmake, and Luau and
# jsoncons in cmake/PhosphorDependencies.cmake of the pinned phosphor-libs
# commit. The #/ fragment stores each under the FILE name of its pin. %%build
# gives the source directory to CMake as PHOSPHOR_DEPS_ARCHIVES, which checks
# each archive against its pin before it unpacks it, so the build never reaches
# the network. rpm has no hash field, so the hash is in the comment above each
# Source line. tools/sync --check of the workspace repository reports a URL or
# a hash here that no pin names. Move them together with the pins.
# phosphor-libs-f27bc9f04baa21f1ad9cd13dcb35150399f08587.tar.gz sha256 1c36ad5707050cf07460d1601bf4ae5d7771cb3d5b72f8e46f2f7b0c1a9d994e
Source1:        https://github.com/phosphorworks/phosphor-libs/archive/f27bc9f04baa21f1ad9cd13dcb35150399f08587.tar.gz#/phosphor-libs-f27bc9f04baa21f1ad9cd13dcb35150399f08587.tar.gz
# phosphor-shell-libs-6028d83155be74d53968b2191cb449aa4c62c52d.tar.gz sha256 b786cfcdbef9ad66a1de25e139be0e2d02a470f3e32de2538b9142abcdbc4611
Source2:        https://github.com/phosphorworks/phosphor-shell-libs/archive/6028d83155be74d53968b2191cb449aa4c62c52d.tar.gz#/phosphor-shell-libs-6028d83155be74d53968b2191cb449aa4c62c52d.tar.gz
# phosphor-engine-libs-646fab8fc8e23729b51ef634a0abdc3cf06e1cfe.tar.gz sha256 ea4e07bf509bb45beb651b9896216ca1ba692b3cd7cd4659f8876715291fb5fb
Source3:        https://github.com/phosphorworks/phosphor-engine-libs/archive/646fab8fc8e23729b51ef634a0abdc3cf06e1cfe.tar.gz#/phosphor-engine-libs-646fab8fc8e23729b51ef634a0abdc3cf06e1cfe.tar.gz
# phosphor-shader-packs-cd6bab31f2c82ea284984ceb216c696ca9f76107.tar.gz sha256 bd8d6feafe05118f369c243cdbc94082f7d74570d9d198ed07af6e9a1d1dddea
Source4:        https://github.com/phosphorworks/phosphor-shader-packs/archive/cd6bab31f2c82ea284984ceb216c696ca9f76107.tar.gz#/phosphor-shader-packs-cd6bab31f2c82ea284984ceb216c696ca9f76107.tar.gz
# phosphor-branding-0.3.1.tar.gz sha256 d6ec9261d4391148f5c21dfb02be410214d42ea675f1558a826042d63f495094
Source5:        https://github.com/phosphorworks/branding/releases/download/v0.3.1/phosphor-branding-0.3.1.tar.gz#/phosphor-branding-0.3.1.tar.gz
# luau-0.745.tar.gz sha256 53c22773bace6cabbabaead576fbc08d11a0317fce11a3dbf9d027dda6849248
Source6:        https://github.com/luau-lang/luau/archive/refs/tags/0.745.tar.gz#/luau-0.745.tar.gz
# jsoncons-1.10.0.tar.gz sha256 c829350a2eece662beb378143e2ab1c1cbb07d703687bf168626665a8a7d8bc1
Source7:        https://github.com/danielaparker/jsoncons/archive/refs/tags/v1.10.0.tar.gz#/jsoncons-1.10.0.tar.gz
# Fedora's policy for bundled libraries: security tools track it. The tree of
# phosphor-libs configures with Luau, but no library that Lambent installs
# holds it.
Provides:       bundled(jsoncons) = 1.10.0

ExclusiveArch:  x86_64 aarch64

BuildRequires:  cmake >= 3.25
BuildRequires:  ninja-build
BuildRequires:  gcc-c++
BuildRequires:  extra-cmake-modules >= 6.26.0
BuildRequires:  pkgconfig(wayland-scanner)
BuildRequires:  qt6-qtbase-devel >= 6.10.0
BuildRequires:  qt6-qtbase-private-devel
BuildRequires:  qt6-qtdeclarative-devel
BuildRequires:  qt6-qtshadertools-devel
BuildRequires:  qt6-qtsvg-devel
BuildRequires:  qt6-qtwayland-devel
BuildRequires:  kf6-kirigami-devel >= 6.26.0
BuildRequires:  kf6-kwindowsystem-devel
BuildRequires:  wayland-devel
BuildRequires:  libxkbcommon-devel
BuildRequires:  vulkan-headers
# The service libraries of phosphor-shell-libs: audio (PipeWire), the
# PolicyKit agent, the lock screen (PAM) and external-display brightness
# (DDC/CI).
BuildRequires:  pkgconfig(libpipewire-0.3) >= 1.0.0
BuildRequires:  polkit-qt6-1-devel
BuildRequires:  pam-devel
BuildRequires:  pkgconfig(ddcutil)
BuildRequires:  systemd-rpm-macros

# rpm finds the shared libraries from the sonames. The QML modules are not
# libraries that the executables link.
Requires:       qt6-qtdeclarative
Requires:       qt6-qtsvg
Requires:       qt6-qtwayland
Requires:       kf6-kirigami >= 6.26.0
Requires:       hicolor-icon-theme

%description
Lambent is a desktop shell for Wayland, written in QML. Its bar shows the
windows of each screen in their positions. Its popouts open where the window
placement engine puts them, as windows do. It runs under each Wayland
compositor that has wlr-layer-shell.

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
# The private copy of the Phosphor libraries and their layer-shell plugin.
# The executables find them through their $ORIGIN run paths, so nothing is in
# the linker cache. The suite directory above it is shared by every Phosphor
# app.
%dir %{_libdir}/phosphor-works
%{_libdir}/phosphor-works/%{name}/
# The shell tree, the decoration packs and the other data of the suite.
%{_datadir}/phosphor-works/
%{_datadir}/applications/org.phosphor_works.Lambent.desktop
%{_datadir}/metainfo/org.phosphor_works.Lambent.metainfo.xml
%{_datadir}/icons/hicolor/*/apps/org.phosphor_works.Lambent*
# The icons for light themes. No other package owns this theme directory.
%{_datadir}/icons/hicolor-light/
%{_userunitdir}/lambent.service

%changelog
* Sun Dec 06 2026 Phosphor Works Team <fuddlesworth@users.noreply.github.com> - 0.0.0-1
- Build-only recipe. Lambent has no release yet.
