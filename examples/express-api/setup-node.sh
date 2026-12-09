#!/bin/sh
set -eu
# Install inside the disposable sandbox, outside /workspace so VFS stores no runtime.
case "$(uname -m)" in
  x86_64) arch=x64 ;;
  aarch64) arch=arm64 ;;
  *) echo 'Unsupported architecture' >&2; exit 1 ;;
esac
base=https://nodejs.org/dist/latest-v22.x
mkdir -p /tmp/skc-node
curl --fail --silent --show-error --location --max-time 90 "$base/SHASUMS256.txt" -o /tmp/skc-node/SHASUMS256.txt
archive=$(awk -v suffix="-linux-$arch.tar.gz" '$2 ~ suffix "$" { print $2 }' /tmp/skc-node/SHASUMS256.txt)
test -n "$archive"
curl --fail --silent --show-error --location --max-time 180 "$base/$archive" -o "/tmp/skc-node/$archive"
cd /tmp/skc-node
awk -v file="$archive" '$2 == file' SHASUMS256.txt | sha256sum --check -
tar -xzf "$archive" --strip-components=1
export PATH="/tmp/skc-node/bin:$PATH"
node --version
npm --version
