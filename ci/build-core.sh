#!/usr/bin/env bash
# Rkit 2026-12-29: rebuild sing-box 1.14.12 with maintained dependency revisions.
set -euo pipefail
arch=$1
case $arch in amd64|arm64|386|armv7) ;; *) exit 2;; esac
revision=68c269c0f816ab3740a29f8531ba544e56694506
version=1.14.12-rkit.1
name=sing-box-$version-linux-$arch
export LC_ALL=C TZ=UTC GOTOOLCHAIN=go1.26.12 CGO_ENABLED=0 GOOS=linux
export GOPROXY=https://proxy.golang.org GOSUMDB=sum.golang.org
umask 022
mkdir -p dist "$name" source
curl -fsSL --retry 3 "https://github.com/SagerNet/sing-box/archive/$revision.tar.gz" -o upstream.tar.gz
echo '2684f51119544bca7a5a71d3b9aff12eca1b776b4681a18626d24557a8cd14b1  upstream.tar.gz' | sha256sum -c -
tar -xzf upstream.tar.gz -C source --strip-components=1
cp ci/build-core.sh source/RKIT-BUILD.sh
cp source/LICENSE "$name/"
(
 cd source
 go version
 go mod edit -require=github.com/andybalholm/brotli@v1.3.0 \
   -require=github.com/go-chi/chi/v5@v5.5.0 -require=github.com/go-jose/go-jose/v4@v4.1.9 \
   -require=github.com/insomniacslk/dhcp@v0.0.0-20261014062924-c6bb46ad3f3a \
   -require=github.com/klauspost/compress@v1.21.0 -require=github.com/pion/dtls/v3@v3.1.16 \
   -require=github.com/pkg/sftp@v1.13.13 -require=golang.org/x/crypto@v0.62.0 \
   -require=golang.org/x/mod@v0.44.0 -require=golang.org/x/net@v0.65.0 \
   -require=google.golang.org/grpc@v1.86.0
 export GOARCH=$arch
 if [[ $arch == armv7 ]]; then export GOARCH=arm GOARM=7; fi
 go build -mod=mod -buildvcs=false -trimpath -tags with_quic,with_utls,badlinkname,tfogo_checklinkname0 \
   -ldflags "-checklinkname=0 -s -w -buildid= -X github.com/sagernet/sing-box/constant.Version=$version+$revision" \
   -o "../$name/sing-box" ./cmd/sing-box
 go mod verify
)
go version -m "$name/sing-box" | tee "dist/$arch.modules"
pack() { tar --sort=name --mtime=@0 --owner=0 --group=0 --numeric-owner --mode='u+rwX,go+rX,go-w' -cf - "$1" | gzip -n > "dist/$2.tar.gz"; }
pack "$name" "$name"
if [[ $arch == amd64 ]]; then
 "$name/sing-box" version
 pack source "sing-box-$version-source"
fi
sha256sum dist/*.tar.gz
