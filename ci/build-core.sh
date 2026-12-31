#!/usr/bin/env bash
# Rebuild the Rkit core from the repository's checksum-locked offline source.
set -euo pipefail
arch=${1:?Specify amd64, arm64, 386 or armv7}
case $arch in amd64|arm64|386|armv7) ;; *) echo "Unsupported architecture: $arch" >&2; exit 2;; esac
repo_dir="$(cd "$(dirname "$0")/.." && pwd)"
read -r version name digest url < <(python3 - "$repo_dir/assets.lock.json" <<'PY'
import json
import sys

with open(sys.argv[1], encoding="utf-8") as manifest:
    lock = json.load(manifest)
    asset = next(entry for entry in lock["sources"] if entry.get("kind") == "offline-build")
    print(lock["core_version"], asset["name"], asset["sha256"], asset["url"])
PY
)
[[ "$digest" =~ ^[a-f0-9]{64}$ ]] || { echo "Invalid offline source digest." >&2; exit 2; }
[[ "$url" == https://github.com/LitchiCherry/Snell-hy2-vless-reality/releases/download/*/"$name" ]]
export GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOVCS='*:off' LC_ALL=C TZ=UTC
umask 022
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
if [[ -n ${2:-} ]]; then
  cp -- "$2" "$work/$name"
elif [[ -f "$name" ]]; then
  cp -- "$name" "$work/$name"
else
  curl -fsSL --retry 3 "$url" -o "$work/$name"
fi
echo "$digest  $work/$name" | sha256sum -c -
tar xzf "$work/$name" -C "$work"
mkdir -p dist
output="$PWD/dist/sing-box-$version-linux-$arch"
bash "$work/source/RKIT-BUILD.sh" "$arch" "$output"
go version -m "$output" > "dist/$arch.modules"
