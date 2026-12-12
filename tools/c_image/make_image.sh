#!/bin/sh
# Runs in the vans-c-image container (see build.sh). Writes /out/alpine-tcc.erofs and /out/id.
set -eu
UNKERNEL_VERSION=0.3.0-261211-8c60aa6
ORIG_SHA256=562fe5903b78ff621cb06ba89c16a07a62eb951fbbad3a2873975a09541c28bc
DISTRO=alpinetcc
ID_PREFIX=$DISTRO-3.24.4
PACKAGES="tcc tcc-libs-static musl-dev"

cd /tmp
curl -sfL -o alpine.orig.erofs \
  "https://github.com/pithings/unkernel/releases/download/v$UNKERNEL_VERSION/alpine.erofs"
echo "$ORIG_SHA256  alpine.orig.erofs" | sha256sum -c - >/dev/null

st=/tmp/stage
rm -rf $st
fsck.erofs --extract=$st alpine.orig.erofs >/dev/null
# The community repository (tcc is there) is in /etc/kw-apk-lazy of the released image.
cat $st/etc/apk/repositories $st/etc/kw-apk-lazy > /tmp/repos
# apk writes the time of the run into var/log/apk.log. Keep the old log, so that the tree (and the id) depends
# only on the packages.
cp -p $st/var/log/apk.log /tmp/apk.log
apk --root $st --arch aarch64 --repositories-file /tmp/repos \
    --keys-dir $st/etc/apk/keys --no-scripts --no-cache -q add $PACKAGES
rm -rf $st/var/cache/apk/* $st/lib/apk/db/scripts.tar
cp -p /tmp/apk.log $st/var/log/apk.log
echo "$DISTRO" > $st/usr/lib/kw-distro
id=$(python3 /tools/image_id.py $st $ID_PREFIX)
echo "$id" > $st/usr/lib/kw-image

img=/out/alpine-tcc.erofs
mkfs.erofs -zzstd,level=15 -C131072 -Efragments -Lkwroot -T0 $img $st >/dev/null
# The KWDISTRO header of unkernel in the first 128 bytes; prefetch = the whole image (one download).
python3 - $img $DISTRO "$id" <<'PY'
import os, struct, sys
f, name, iid = sys.argv[1:4]
size = os.path.getsize(f)
h = b"KWDISTRO" + struct.pack("<IIQQ", 1, 128, size, size) + name.encode().ljust(32, b"\0") + iid.encode()[:64].ljust(64, b"\0")
assert len(h) == 128
with open(f, "r+b") as fp:
    fp.write(h)
PY
fsck.erofs $img >/dev/null
echo "$id" > /out/id
echo "$id size=$(stat -c %s $img)"
