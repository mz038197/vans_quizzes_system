#!/bin/sh
# Build the C image of the 程式題 runner (VC-184): the Alpine image of unkernel with tcc and musl-dev.
# Needs Docker. Run it from any folder:
#   sh tools/c_image/build.sh
# It writes vendor/c-image/<id>/alpine-tcc.erofs and prints the id. Put the id in program_code.C_IMAGE_ID
# and remove the folder of the old id. The same content gives the same id (tools/c_image/image_id.py).
set -eu
here=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$here/../.." && pwd)
docker build -q -t vans-c-image "$here" >/dev/null
out=$(mktemp -d "$repo/vendor/c-image-build.XXXXXX")
trap 'rm -rf "$out"' EXIT
MSYS_NO_PATHCONV=1 docker run --rm -v "$here:/tools:ro" -v "$out:/out" vans-c-image sh /tools/make_image.sh
id=$(cat "$out/id")
mkdir -p "$repo/vendor/c-image/$id"
mv "$out/alpine-tcc.erofs" "$repo/vendor/c-image/$id/alpine-tcc.erofs"
echo "C image id: $id"
