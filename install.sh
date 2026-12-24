#!/bin/bash
# Universal MCL Launcher Installer & Updater for Linux
# Created by Success

set -e

RED='\033[1;31m'
GREEN='\033[1;32m'
CYAN='\033[1;36m'
YELLOW='\033[1;33m'
RESET='\033[0m'

echo -e "${CYAN}==================================================${RESET}"
echo -e "${GREEN}        MCL LAUNCHER - SYSTEM INSTALLER           ${RESET}"
echo -e "${CYAN}==================================================${RESET}"

if [ "$(uname -s)" = "Darwin" ] && [ -z "$MCL_ALLOW_MAC" ]; then
    echo "MCL supports Windows and Linux only. macOS is not supported."
    exit 1
fi

# Check for root privileges
if [ "$EUID" -ne 0 ]; then
    echo -e "${RED}Error: This script must be run with root privileges (sudo).${RESET}"
    echo -e "Please run with: ${YELLOW}curl -sSL https://raw.githubusercontent.com/Success009/mcl-launcher/main/install.sh | sudo bash${RESET}"
    exit 1
fi

INSTALL_DIR="/opt/mcl"
IS_UPDATE=false

if [ -d "${INSTALL_DIR}" ] && [ -f "/usr/local/bin/mcl" ]; then
    IS_UPDATE=true
    echo -e "${YELLOW}[MODE] Existing installation detected at ${INSTALL_DIR}. Updating to latest version...${RESET}"
else
    echo -e "${YELLOW}[MODE] Fresh installation starting...${RESET}"
fi

# 1. Install or verify required system packages
echo -e "\n${YELLOW}[1/4] Verifying system dependencies...${RESET}"
if command -v apt-get &> /dev/null; then
    export DEBIAN_FRONTEND=noninteractive
    if ! python3 -m venv --help &>/dev/null || ! command -v git &>/dev/null || ! command -v curl &>/dev/null; then
        apt-get update -y -o Acquire::ForceIPv4=true || true
        apt-get install -y python3 python3-pip python3-venv python3-setuptools curl git tar -o Acquire::ForceIPv4=true || true
    fi
elif command -v dnf &> /dev/null; then
    dnf install -y python3 python3-pip curl git tar || true
elif command -v pacman &> /dev/null; then
    pacman -Sy --noconfirm python python-pip curl git tar || true
fi

# 2. Setup install directory and fetch latest files
echo -e "\n${YELLOW}[2/4] Fetching latest launcher files...${RESET}"
mkdir -p "${INSTALL_DIR}"

TEMP_DIR=$(mktemp -d)
trap 'rm -rf "${TEMP_DIR}"' EXIT

if [ -d "./mcl_launcher" ]; then
    echo "Using local source directories..."
    cp -r ./mcl_launcher "${INSTALL_DIR}/"
    [ -f "./setup.py" ] && cp ./setup.py "${INSTALL_DIR}/"
else
    echo "Downloading latest launcher from GitHub..."
    if curl -sSL --connect-timeout 10 "https://github.com/Success009/mcl-launcher/archive/refs/heads/main.tar.gz" -o "${TEMP_DIR}/mcl.tar.gz"; then
        tar -xzf "${TEMP_DIR}/mcl.tar.gz" -C "${TEMP_DIR}"
        EXTRACTED_FOLDER=$(find "${TEMP_DIR}" -maxdepth 1 -type d -name "mcl-launcher*" | head -n 1)
        cp -r "${EXTRACTED_FOLDER}/mcl_launcher" "${INSTALL_DIR}/"
        [ -f "${EXTRACTED_FOLDER}/setup.py" ] && cp "${EXTRACTED_FOLDER}/setup.py" "${INSTALL_DIR}/"
    else
        git clone --depth 1 https://github.com/Success009/mcl-launcher.git "${TEMP_DIR}/mcl-repo"
        cp -r "${TEMP_DIR}/mcl-repo/mcl_launcher" "${INSTALL_DIR}/"
        [ -f "${TEMP_DIR}/mcl-repo/setup.py" ] && cp "${TEMP_DIR}/mcl-repo/setup.py" "${INSTALL_DIR}/"
    fi
fi

# 3. Setup Python venv and install dependencies
echo -e "\n${YELLOW}[3/4] Installing Python environment and dependencies...${RESET}"
if [ ! -d "${INSTALL_DIR}/venv" ]; then
    python3 -m venv "${INSTALL_DIR}/venv"
fi
"${INSTALL_DIR}/venv/bin/pip" install --upgrade pip setuptools wheel --no-input
"${INSTALL_DIR}/venv/bin/pip" install "${INSTALL_DIR}" --no-input

# 4. Global execution wrapper
BIN_PATH="/usr/local/bin/mcl"
mkdir -p /usr/local/bin
echo -e "\n${YELLOW}[4/4] Setting up global 'mcl' command wrapper at ${BIN_PATH}...${RESET}"
cat << 'EOF' > "${BIN_PATH}"
#!/bin/bash
exec /opt/mcl/venv/bin/mcl "$@"
EOF

chmod 755 "${BIN_PATH}"
chmod -R 755 "${INSTALL_DIR}"

echo -e "\n${CYAN}==================================================${RESET}"
if [ "$IS_UPDATE" = true ]; then
    echo -e "${GREEN}     MCL LAUNCHER UPDATED SUCCESSFULLY!            ${RESET}"
else
    echo -e "${GREEN}     MCL LAUNCHER INSTALLED SUCCESSFULLY!          ${RESET}"
fi
echo -e "${CYAN}==================================================${RESET}"
echo -e "You can start the launcher from any terminal by running:"
echo -e "  ${YELLOW}mcl${RESET}"
echo -e "${CYAN}==================================================${RESET}"
