#!/usr/bin/env bash
# Prints the tags .github/workflows/docker.yml pushes, one per line: <version>-c<last contest>,
# <version> and latest. The first one is fixed, so it is left out when the registry already has
# it. Only the registry's "not found" counts as missing: any other error (network, login, a
# registry failure) stops the script, so a fixed tag is never overwritten by mistake.
#
#   docker/image_tags.sh ghcr.io/nielsencampos/lotofacil
set -euo pipefail

image="${1:?usage: docker/image_tags.sh IMAGE}"
cd "$(dirname "$0")/.."

version=$(python3 -c 'import tomllib; print(tomllib.load(open("pyproject.toml", "rb"))["project"]["version"])')
contest=$(find data/raw -name '*.json' -printf '%f\n' | sed 's/\.json$//' | sort -n | tail -1)
fixed="$image:$version-c$contest"

if answer=$(docker buildx imagetools inspect "$fixed" 2>&1); then
    echo "$fixed already exists and never changes: not pushed again" >&2
elif [[ "$answer" == "ERROR: $fixed: not found" ]]; then
    echo "$fixed"
else
    printf 'cannot tell whether %s exists:\n%s\n' "$fixed" "$answer" >&2
    exit 1
fi
echo "$image:$version"
echo "$image:latest"
