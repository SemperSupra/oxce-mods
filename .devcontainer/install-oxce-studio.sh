#!/usr/bin/env bash
set -euo pipefail

# Experimental web extension. The release tag may move, so verify the bytes.
url='https://github.com/SemperSupra/oxce-mod-studio/releases/download/studio-exp-current/oxce-mod-studio-experimental-0.0.1-g3a3d4626.vsix'
digest='2b4e0c2b285e37ab05bd09f3b905678da7c8826987a46785d133d759f78bd4ca'

if ! command -v code >/dev/null 2>&1; then
  echo 'OXCE Studio setup requires the VS Code CLI. Open this repository in Codespaces and rerun this script.' >&2
  exit 1
fi

tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
curl --fail --location --silent --show-error --retry 2 "$url" -o "$tmp/studio.vsix"
printf '%s  %s\n' "$digest" "$tmp/studio.vsix" | sha256sum --check --status || {
  echo 'OXCE Studio VSIX digest mismatch. Nothing was installed.' >&2
  exit 1
}
code --install-extension "$tmp/studio.vsix" --force
if ! code --list-extensions --show-versions | grep -iq '^sempersupra\.oxce-mod-studio@0\.0\.1$'; then
  echo 'VS Code did not report OXCE Mod Studio 0.0.1 after installation.' >&2
  exit 1
fi
echo 'OXCE Mod Studio experimental 0.0.1 installed from the pinned VSIX.'
