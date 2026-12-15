#!/usr/bin/env bash
# GitHub-hosted Ubuntu 26.04 images may ship a Microsoft apt source that
# intermittently returns HTTP 403. It is not needed by this Blender pipeline.
# Disable only that third-party source, then install the Ubuntu packages used
# by all render/test workflows.
set -euo pipefail

for source in /etc/apt/sources.list /etc/apt/sources.list.d/*; do
    [[ -f "$source" ]] || continue
    if grep -q "packages.microsoft.com" "$source"; then
        sudo mv "$source" "\${source}.disabled"
        echo "Disabled blocked third-party apt source: $source"
    fi
done

sudo apt-get update
sudo apt-get install -y blender ffmpeg libegl1 libgl1 python3-numpy
