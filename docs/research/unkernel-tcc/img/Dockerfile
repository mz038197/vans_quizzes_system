FROM alpine:3.24
RUN apk add -q build-base autoconf automake libtool pkgconf zstd-dev lz4-dev util-linux-dev python3 curl \
 && curl -sL https://github.com/erofs/erofs-utils/archive/refs/tags/v1.9.4.tar.gz | tar -xz -C /tmp \
 && cd /tmp/erofs-utils-1.9.4 && ./autogen.sh >/dev/null && ./configure --with-libzstd --with-lz4 --disable-fuse >/dev/null \
 && make -j8 >/dev/null && make install >/dev/null && fsck.erofs --version
