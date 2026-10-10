#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
ICLOUD="${PRODUCTS_ICLOUD_ROOT:-$HOME/Library/Mobile Documents/com~apple~CloudDocs/04_products/suumo_scraping}"

if [[ ! -d "$ICLOUD" ]]; then
  echo "iCloud data dir not found: $ICLOUD" >&2
  exit 1
fi

link() {
  local target="$1" linkpath="$2"
  if [[ -L "$linkpath" ]]; then
    rm "$linkpath"
  elif [[ -e "$linkpath" ]]; then
    echo "exists (not symlink), skip: $linkpath" >&2
    return
  fi
  ln -s "$target" "$linkpath"
  echo "linked $linkpath -> $target"
}

mkdir -p "$ICLOUD/output/land" "$ICLOUD/output/house" \
         "$ICLOUD/output/analysis_land" "$ICLOUD/output/analysis_house" \
         "$ICLOUD/input"

link "$ICLOUD/output/land" "$ROOT/Output_land"
link "$ICLOUD/output/analysis_land" "$ROOT/analysis_land"
link "$ICLOUD/output/house" "$ROOT/output"
link "$ICLOUD/output/analysis_house" "$ROOT/analysis"

echo "suumo_scraping iCloud links ready."
