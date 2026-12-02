#!/usr/bin/env bash
# Download the challenge dataset, verify its checksum, and unzip it into data/.
set -euo pipefail

URL="https://media.githubusercontent.com/media/flinters-vietnam/recruitment/main/fv-sec-001-software-engineer-challenge/ad_data.csv.zip"
SHA256="18264bc95be8ce8fb49c219f9ea3f385071fa0f942387982ad89a55f97d90deb"
DATA_DIR="$(cd "$(dirname "$0")/.." && pwd)/data"
ZIP="$DATA_DIR/ad_data.csv.zip"

sha256() {
  if command -v sha256sum >/dev/null; then sha256sum "$1"; else shasum -a 256 "$1"; fi | cut -d' ' -f1
}

mkdir -p "$DATA_DIR"

if [[ -f "$ZIP" && "$(sha256 "$ZIP")" == "$SHA256" ]]; then
  echo "Zip already present and verified: $ZIP"
else
  echo "Downloading dataset (~363MB)..."
  curl -fL --retry 3 -o "$ZIP.part" "$URL"
  actual="$(sha256 "$ZIP.part")"
  if [[ "$actual" != "$SHA256" ]]; then
    rm -f "$ZIP.part"
    echo "Checksum mismatch: expected $SHA256, got $actual" >&2
    exit 1
  fi
  mv "$ZIP.part" "$ZIP"
fi

unzip -o -q "$ZIP" -d "$DATA_DIR"
echo "Ready: $DATA_DIR/ad_data.csv"
