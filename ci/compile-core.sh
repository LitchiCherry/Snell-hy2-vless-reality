#!/usr/bin/env bash
# Compile from an extracted, vendored source bundle.
set -euo pipefail
arch=${1:?Specify amd64, arm64, 386 or armv7}
out=${2:?Specify an absolute output path}
case $out in /*) ;; *) echo "Output path must be absolute." >&2; exit 2;; esac
case $arch in amd64|arm64|386|armv7) ;; *) echo "Unsupported architecture: $arch" >&2; exit 2;; esac
export GOENV=off GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOVCS='*:off' GOFLAGS=
export CGO_ENABLED=0 GOOS=linux GOARCH="$arch" LC_ALL=C TZ=UTC
unset GOARM GOAMD64 GOARM64 GO386 GOEXPERIMENT GOWORK
export GOWORK=off
if [[ $arch == armv7 ]]; then export GOARCH=arm GOARM=7; fi
[[ "$(go env GOVERSION)" == go1.26.12 ]] || {
  echo "Install Go 1.26.12 before compiling." >&2
  exit 2
}
cd "$(dirname "$0")"
[[ -f vendor/modules.txt ]] || { echo "Missing vendored Go dependencies." >&2; exit 2; }
go build -mod=vendor -buildvcs=false -trimpath -tags with_quic,with_utls,badlinkname,tfogo_checklinkname0 \
  -ldflags "-checklinkname=0 -s -w -buildid= -X github.com/sagernet/sing-box/constant.Version=1.14.12-rkit.1+68c269c0f816ab3740a29f8531ba544e56694506" \
  -o "$out" ./cmd/sing-box
