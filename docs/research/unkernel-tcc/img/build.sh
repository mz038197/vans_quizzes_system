#!/bin/sh
# Build NAME.erofs from the released alpine.erofs plus Alpine packages.
# Runs in the vc159-erofs image (erofs-utils 1.9.4 with zstd).
set -eu
cd /w/img
header() { # header FILE NAME ID: the KWDISTRO header, prefetch = whole image
python3 - "$@" <<'PY'
import struct, sys, os
f, name, iid = sys.argv[1:4]
size = os.path.getsize(f)
h = b"KWDISTRO" + struct.pack("<IIQQ", 1, 128, size, size) + name.encode().ljust(32, b"\0") + iid.encode()[:64].ljust(64, b"\0")
assert len(h) == 128
with open(f, "r+b") as fp: fp.write(h)
PY
}
build() { # build NAME DISTRO PKGS...
  name=$1 distro=$2; shift 2
  st=/tmp/stage-$name
  rm -rf $st
  fsck.erofs --extract=$st alpine.orig.erofs >/dev/null
  cat $st/etc/apk/repositories $st/etc/kw-apk-lazy > /tmp/repos
  apk --root $st --arch aarch64 --repositories-file /tmp/repos \
      --keys-dir $st/etc/apk/keys --no-scripts --no-cache -q add "$@"
  rm -rf $st/var/cache/apk/* $st/lib/apk/db/scripts.tar 2>/dev/null || true
  echo "$distro" > $st/usr/lib/kw-distro
  id="$distro-3.24.4-$(tar -C $st -cf - --sort=name --mtime=@0 --owner=0 --group=0 . 2>/dev/null | sha256sum | cut -c1-12)"
  echo "$id" > $st/usr/lib/kw-image
  rm -f $name.erofs
  mkfs.erofs -zzstd,level=15 -C131072 -Efragments -Lkwroot -T0 $name.erofs $st >/dev/null
  fsck.erofs $name.erofs >/dev/null
  header $name.erofs "$distro" "$id"
  fsck.erofs $name.erofs >/dev/null
  echo "$name.erofs id=$id size=$(stat -c %s $name.erofs) gzip=$(gzip -9c $name.erofs | wc -c) tree=$(du -sk $st | cut -f1)KiB"
}
echo "orig size=$(stat -c %s alpine.orig.erofs) gzip=$(gzip -9c alpine.orig.erofs | wc -c)"
build alpine-tcc alpinetcc tcc tcc-libs-static musl-dev
build alpine-py alpinepy python3
build alpine-tccpy alpinetccpy tcc tcc-libs-static musl-dev python3
