#!/bin/bash
# MCL Launcher setup for Linux. Run with: bash mcl-setup-linux.sh
set -e -o pipefail
if ! command -v curl >/dev/null; then
    echo "Please install curl first, then run this file again."
    exit 1
fi
cd /tmp
curl -fsSL https://raw.githubusercontent.com/Success009/mcl-launcher/main/install.sh | sudo bash
