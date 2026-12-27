#!/usr/bin/env bash
# Install or update Blood Browser for Linux/WSL/macOS (Apple Silicon) into ~/.local/bin, verified against the release SHA256SUMS.
# Usage: install-blood.sh [version]   (default: latest release)
set -euo pipefail

repo="context-dot-dev/blood-browser"
version="${1:-$(curl -fsSL "https://api.github.com/repos/$repo/releases/latest" | sed -n 's/.*"tag_name": *"\([^"]*\)".*/\1/p')}"
case "$(uname -m)" in
  x86_64) arch=x64 ;;
  aarch64 | arm64) arch=arm64 ;;
  *) echo "unsupported CPU: $(uname -m)" >&2; exit 1 ;;
esac
os=linux
if [ "$(uname -s)" = Darwin ]; then
  os=macos
  [ "$arch" = arm64 ] || { echo "Blood ships macOS builds for Apple Silicon only" >&2; exit 1; }
fi
asset="blood-browser-$os-$arch.gz"
base="https://github.com/$repo/releases/download/$version"
dest="$HOME/.local/bin/blood-browser"

tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
curl -fsSL -o "$tmp/$asset" "$base/$asset"
curl -fsSL -o "$tmp/SHA256SUMS" "$base/SHA256SUMS"
sum="$(command -v sha256sum || echo 'shasum -a 256')"  # macOS has shasum, not sha256sum
(cd "$tmp" && grep " $asset\$" SHA256SUMS | $sum -c -)
gunzip "$tmp/$asset"
mkdir -p "$(dirname "$dest")"
install -m 755 "$tmp/${asset%.gz}" "$dest"
"$dest" --version
echo "installed: $dest"
