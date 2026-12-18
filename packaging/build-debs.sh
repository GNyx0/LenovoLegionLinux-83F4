#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 GNyx0
#
# Build the three Debian packages without requiring root.  The packages are
# written to dist/ and are NOT installed automatically.
set -euo pipefail

REPO="$(cd "$(dirname "$0")/.." && pwd)"
OUT="${OUT:-$REPO/dist}"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

PKG_VERSION="1.0.1-1"
MAINTAINER="GNyx0 <245481215+GNyx0@users.noreply.github.com>"
UI_SRC="$REPO/python/legion_linux/legion_linux"
KERNEL_SRC="$REPO/kernel_module"
DAEMON_DIR="$REPO/extra/service/legiond"
PACK="$REPO/packaging"

die() { echo "build-debs: $*" >&2; exit 1; }

for tool in dpkg-deb gcc make python3 md5sum gzip; do
    command -v "$tool" >/dev/null 2>&1 || die "missing tool: $tool"
done
[ -f /usr/include/ini.h ] || die "libinih-dev is required (missing /usr/include/ini.h)"
[ -f "$UI_SRC/legion_control/app.py" ] || die "Legion Control sources not found"

mkdir -p "$OUT"
rm -f "$OUT"/*.deb "$OUT"/SHA256SUMS

# Build the newer legiond once.
make -C "$DAEMON_DIR" all >/dev/null
[ -x "$DAEMON_DIR/legiond" ] || die "legiond build failed"
[ -x "$DAEMON_DIR/legiond-ctl" ] || die "legiond-ctl build failed"

make_stage() {
    local name="$1"
    local stage="$WORK/$name"
    rm -rf "$stage"
    mkdir -p "$stage/DEBIAN" "$stage/usr/share/doc/$name"
    echo "$stage"
}

install_common_docs() {
    local name="$1" stage="$2"
    local doc="$stage/usr/share/doc/$name"
    install -m 0644 "$REPO/README_83F4.md" "$doc/README.md"
    install -m 0644 "$REPO/NOTICE.md" "$REPO/DISCLAIMER.md" "$doc/"
    install -m 0644 "$REPO/LICENSE" "$doc/LICENSE-upstream-GPL-2.0"
    install -m 0644 "$REPO/LICENSE-GPL-3.0-or-later" "$doc/LICENSE-GPL-3.0-or-later"
}

finish_docs() {
    local name="$1" stage="$2" copyright="$3" changelog="$4"
    local doc="$stage/usr/share/doc/$name"
    install -m 0644 "$copyright" "$doc/copyright"
    gzip -9 -c "$changelog" > "$doc/changelog.Debian.gz"
    chmod 0644 "$doc/changelog.Debian.gz"
}

write_control() {
    local name="$1" stage="$2" control="$3"
    local kb
    kb="$(du -sk "$stage" | cut -f1)"
    awk -v kb="$kb" '
        /^Description:/ && !done { print "Installed-Size: " kb; done=1 }
        { print }
    ' "$control" > "$stage/DEBIAN/control"
    chmod 0644 "$stage/DEBIAN/control"
}

write_md5sums() {
    local stage="$1"
    (cd "$stage" && find . -type f ! -path './DEBIAN/*' -print0 | sort -z | xargs -0 md5sum) > "$stage/DEBIAN/md5sums"
    chmod 0644 "$stage/DEBIAN/md5sums"
}

build_deb() {
    local name="$1" stage="$2"
    write_control "$name" "$stage" "$PACK/$name/control"
    write_md5sums "$stage"
    local arch
    arch="$(awk -F': ' '/^Architecture:/ { print $2; exit }' "$stage/DEBIAN/control")"
    dpkg-deb --root-owner-group -Zxz --build "$stage" "$OUT/${name}_${PKG_VERSION}_${arch}.deb" >/dev/null
}

# ---------------------------------------------------------------------------
# 1. legion-control (Architecture: all)
# ---------------------------------------------------------------------------
pkg=legion-control
stage="$(make_stage "$pkg")"
app_root="$stage/usr/share/legion-control/legion_linux"
install -d "$app_root/legion_control/pages"
install -m 0644 "$UI_SRC/__init__.py" "$app_root/__init__.py"
install -m 0644 "$UI_SRC/legion_control_app.py" "$app_root/legion_control_app.py"
for f in "$UI_SRC"/legion_control/*.py; do
    install -m 0644 "$f" "$app_root/legion_control/$(basename "$f")"
done
for f in "$UI_SRC"/legion_control/pages/*.py; do
    install -m 0644 "$f" "$app_root/legion_control/pages/$(basename "$f")"
done
install -d "$stage/usr/bin" "$stage/usr/share/applications" \
    "$stage/usr/share/icons/hicolor/256x256/apps"
install -m 0755 "$PACK/legion-control/legion-control" "$stage/usr/bin/legion-control"
ln -s legion-control "$stage/usr/bin/legion-gui-83f4"
install -m 0644 "$PACK/legion-control/legion-control.desktop" \
    "$stage/usr/share/applications/legion-control-83f4.desktop"
install -m 0644 "$PACK/icons/legion-control.png" \
    "$stage/usr/share/icons/hicolor/256x256/apps/legion-control.png"
install_common_docs "$pkg" "$stage"
finish_docs "$pkg" "$stage" "$PACK/legion-control/copyright" "$PACK/legion-control/changelog"

# ---------------------------------------------------------------------------
# 2. legiond-83f4 (Architecture: amd64)
# ---------------------------------------------------------------------------
pkg=legiond-83f4
stage="$(make_stage "$pkg")"
install -d "$stage/usr/bin" "$stage/usr/lib/systemd/system" "$stage/etc/legion_linux"
install -m 0755 "$DAEMON_DIR/legiond" "$stage/usr/bin/legiond"
install -m 0755 "$DAEMON_DIR/legiond-ctl" "$stage/usr/bin/legiond-ctl"
install -m 0644 "$PACK/legiond-83f4/legiond.service" "$stage/usr/lib/systemd/system/legiond.service"
install -m 0644 "$PACK/legiond-83f4/legiond.ini" "$stage/etc/legion_linux/legiond.ini"
install -m 0755 "$PACK/legiond-83f4/postinst" "$stage/DEBIAN/postinst"
install -m 0755 "$PACK/legiond-83f4/prerm" "$stage/DEBIAN/prerm"
install -m 0755 "$PACK/legiond-83f4/postrm" "$stage/DEBIAN/postrm"
echo "/etc/legion_linux/legiond.ini" > "$stage/DEBIAN/conffiles"
chmod 0644 "$stage/DEBIAN/conffiles"
install_common_docs "$pkg" "$stage"
finish_docs "$pkg" "$stage" "$PACK/legiond-83f4/copyright" "$PACK/legiond-83f4/changelog"

# ---------------------------------------------------------------------------
# 3. lenovolegionlinux-83f4-dkms (Architecture: amd64)
# ---------------------------------------------------------------------------
pkg=lenovolegionlinux-83f4-dkms
stage="$(make_stage "$pkg")"
dkms_src="$stage/usr/src/lenovolegionlinux-83f4-1.0.0"
install -d "$dkms_src"
for f in Makefile legion-laptop.c legion-laptop-unused-snippets.c issue-warning.sh; do
    install -m 0644 "$KERNEL_SRC/$f" "$dkms_src/$f"
done
chmod 0755 "$dkms_src/issue-warning.sh"
install -m 0644 "$PACK/lenovolegionlinux-83f4-dkms/dkms.conf" "$dkms_src/dkms.conf"
install -m 0755 "$PACK/lenovolegionlinux-83f4-dkms/postinst" "$stage/DEBIAN/postinst"
install -m 0755 "$PACK/lenovolegionlinux-83f4-dkms/prerm" "$stage/DEBIAN/prerm"
install_common_docs "$pkg" "$stage"
finish_docs "$pkg" "$stage" "$PACK/lenovolegionlinux-83f4-dkms/copyright" "$PACK/lenovolegionlinux-83f4-dkms/changelog"

# ---------------------------------------------------------------------------
# Build all packages
# ---------------------------------------------------------------------------
build_deb legion-control "$WORK/legion-control"
build_deb legiond-83f4 "$WORK/legiond-83f4"
build_deb lenovolegionlinux-83f4-dkms "$WORK/lenovolegionlinux-83f4-dkms"

(cd "$OUT" && sha256sum ./*.deb > SHA256SUMS)
echo "Built packages in $OUT:"
ls -lh "$OUT"
