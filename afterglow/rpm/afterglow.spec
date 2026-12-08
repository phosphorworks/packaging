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
# Requires Qt 6.10.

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
# icons of the branding release. CC0-1.0: the AppStream metadata.
License:        GPL-3.0-or-later AND LGPL-2.1-or-later AND MIT AND BSL-1.0 AND HPND-sell-variant AND Zlib AND BSD-2-Clause AND BSD-3-Clause AND libpng-2.0 AND IJG AND Unicode-3.0 AND CC-BY-SA-4.0 AND CC0-1.0
URL:            https://github.com/phosphorworks/Afterglow
Source0:        %{url}/archive/refs/tags/v%{version}/%{name}-%{version}.tar.gz

# The archives that the build compiles or installs, each pinned (version, URL
# and SHA-256) in Afterglow's cmake/AfterglowDependencies.cmake, and Luau and
# jsoncons in cmake/PhosphorDependencies.cmake of the pinned phosphor-libs
# commit. The #/ fragment stores each under the FILE name of its pin. %%build
# gives the source directory to CMake as PHOSPHOR_DEPS_ARCHIVES, which checks
# each archive against its pin before it unpacks it, so the build never reaches
# the network. rpm has no hash field, so the hash is in the comment above each
# Source line. tools/sync --check of the workspace repository reports a URL or
# a hash here that no pin names. Move them together with the pins.
# phosphor-libs-f27bc9f04baa21f1ad9cd13dcb35150399f08587.tar.gz sha256 1c36ad5707050cf07460d1601bf4ae5d7771cb3d5b72f8e46f2f7b0c1a9d994e
Source1:        https://github.com/phosphorworks/phosphor-libs/archive/f27bc9f04baa21f1ad9cd13dcb35150399f08587.tar.gz#/phosphor-libs-f27bc9f04baa21f1ad9cd13dcb35150399f08587.tar.gz
# zlib-ng-2.3.3.tar.gz sha256 f9c65aa9c852eb8255b636fd9f07ce1c406f061ec19a2e7d508b318ca0c907d1
Source2:        https://github.com/zlib-ng/zlib-ng/archive/refs/tags/2.3.3.tar.gz#/zlib-ng-2.3.3.tar.gz
# xxHash-0.8.4.tar.gz sha256 5738270935e7c3d38a79b3adf7c9692566ce7895a25f67de43ad52ab504acd32
Source3:        https://github.com/Cyan4973/xxHash/archive/refs/tags/v0.8.4.tar.gz#/xxHash-0.8.4.tar.gz
# libpng-1.6.59.tar.xz sha256 d80dd2a38a37f803cb9b6ac7b14bd6e74ddc3b654780a8380bdf93523fdb4389
Source4:        https://downloads.sourceforge.net/project/libpng/libpng16/1.6.59/libpng-1.6.59.tar.xz
# libjpeg-turbo-3.2.1.tar.gz sha256 c27ad72a68da151177929aa969ae773a2da5ac2af9ce946079314fdac8cece7f
Source5:        https://github.com/libjpeg-turbo/libjpeg-turbo/releases/download/3.2.1/libjpeg-turbo-3.2.1.tar.gz
# libwebp-1.6.0.tar.gz sha256 e4ab7009bf0629fd11982d4c2aa83964cf244cffba7347ecd39019a9e38c4564
Source6:        https://storage.googleapis.com/downloads.webmproject.org/releases/webp/libwebp-1.6.0.tar.gz
# lcms2-2.20.tar.gz sha256 18ff5504fa9cc8a2b1f3591180d90ead16c8a2ea78e530523b46eab70e1ca6b9
Source7:        https://github.com/mm2/Little-CMS/releases/download/lcms2.20/lcms2-2.20.tar.gz
# phosphor-branding-0.3.1.tar.gz sha256 d6ec9261d4391148f5c21dfb02be410214d42ea675f1558a826042d63f495094
Source8:        https://github.com/phosphorworks/branding/releases/download/v0.3.1/phosphor-branding-0.3.1.tar.gz#/phosphor-branding-0.3.1.tar.gz
# luau-0.745.tar.gz sha256 53c22773bace6cabbabaead576fbc08d11a0317fce11a3dbf9d027dda6849248
Source9:        https://github.com/luau-lang/luau/archive/refs/tags/0.745.tar.gz#/luau-0.745.tar.gz
# jsoncons-1.10.0.tar.gz sha256 c829350a2eece662beb378143e2ab1c1cbb07d703687bf168626665a8a7d8bc1
Source10:       https://github.com/danielaparker/jsoncons/archive/refs/tags/v1.10.0.tar.gz#/jsoncons-1.10.0.tar.gz
# Fedora's policy for bundled libraries: security tools track these.
Provides:       bundled(luau) = 0.745
Provides:       bundled(jsoncons) = 1.10.0
Provides:       bundled(zlib-ng) = 2.3.3
Provides:       bundled(xxhash) = 0.8.4
Provides:       bundled(libpng) = 1.6.59
Provides:       bundled(libjpeg-turbo) = 3.2.1
Provides:       bundled(libwebp) = 1.6.0
Provides:       bundled(lcms2) = 2.20

ExclusiveArch:  x86_64 aarch64

BuildRequires:  cmake >= 3.25
BuildRequires:  ninja-build
BuildRequires:  gcc
BuildRequires:  gcc-c++
BuildRequires:  pkgconf-pkg-config
# phosphor-libs configures with KDE's CMake modules.
BuildRequires:  extra-cmake-modules
BuildRequires:  pkgconfig(wayland-scanner)
BuildRequires:  qt6-qtbase-devel >= 6.10.0
BuildRequires:  qt6-qtbase-private-devel
BuildRequires:  qt6-qtdeclarative-devel
BuildRequires:  qt6-qtshadertools-devel
BuildRequires:  qt6-qtsvg-devel
BuildRequires:  qt6-qtwayland-devel
BuildRequires:  kf6-kwindowsystem-devel
BuildRequires:  wayland-devel
BuildRequires:  libxkbcommon-devel
BuildRequires:  vulkan-headers
BuildRequires:  freetype-devel
BuildRequires:  harfbuzz-devel
BuildRequires:  fribidi-devel
BuildRequires:  fontconfig-devel
BuildRequires:  pcre2-devel
BuildRequires:  systemd-devel
# phosphor-packages unpacks the archives of packages with it.
BuildRequires:  libarchive-devel >= 3.6
# The SIMD code of libjpeg-turbo.
BuildRequires:  nasm
# tic compiles the terminfo entry.
BuildRequires:  ncurses
# The static C and C++ runtimes of aglow.
BuildRequires:  glibc-static
BuildRequires:  libstdc++-static

# rpm finds the shared libraries from the sonames. The QML modules are not
# libraries that the executables link.
Requires:       qt6-qtdeclarative
Requires:       qt6-qtsvg
Requires:       qt6-qtwayland
Requires:       hicolor-icon-theme
# afterglow pkg add, update and sync run git for a Git source.
Requires:       git-core
Recommends:     bash-completion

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
# The license texts and the notices of the code that the programs compile in.
%license %{_datadir}/licenses/afterglow/
%doc README.md
%{_bindir}/afterglow
%{_bindir}/aglow
%{_bindir}/aglow-mux
%{_bindir}/aglow-agent-hook
%{_bindir}/aglow-session-start
# The private copy of the Phosphor libraries and their layer-shell plugin.
# The executables find them through their $ORIGIN run paths, so nothing is in
# the linker cache. The suite directory above it is shared by every Phosphor
# app.
%dir %{_libdir}/phosphor-works
%{_libdir}/phosphor-works/%{name}/
# The shaders, themes, shell integration, packages and the other data.
%{_datadir}/phosphor-works/
%{_datadir}/applications/org.phosphor_works.Afterglow.desktop
%{_datadir}/metainfo/org.phosphor_works.Afterglow.metainfo.xml
%{_datadir}/icons/hicolor/*/apps/org.phosphor_works.Afterglow*
# The icons for light themes. No other package owns this theme directory.
%{_datadir}/icons/hicolor-light/
%{_datadir}/terminfo/a/afterglow
%{_datadir}/bash-completion/completions/afterglow
%{_datadir}/bash-completion/completions/aglow
%{_datadir}/zsh/site-functions/_afterglow
%{_datadir}/zsh/site-functions/_aglow
%{_datadir}/fish/vendor_completions.d/afterglow.fish
%{_datadir}/fish/vendor_completions.d/aglow.fish

%changelog
* Sun Dec 06 2026 Phosphor Works Team <fuddlesworth@users.noreply.github.com> - 0.0.0-1
- Build-only recipe. Afterglow has no release yet.
