#!/bin/bash
# MCL Launcher Automated Installer for Linux (Mint / Ubuntu / Debian / Arch)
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

# Check for root privileges
if [ "$EUID" -ne 0 ]; then
    echo -e "${RED}Error: This script must be run with root privileges (sudo).${RESET}"
    echo -e "Please run with: ${YELLOW}sudo bash install.sh${RESET} or ${YELLOW}curl -sSL ... | sudo bash${RESET}"
    exit 1
fi

echo -e "\n${YELLOW}[1/4] Installing system dependencies...${RESET}"
if command -v apt-get &> /dev/null; then
    export DEBIAN_FRONTEND=noninteractive
    apt-get update -y || true
    apt-get install -y python3 python3-pip python3-venv python3-setuptools curl git tar || true
elif command -v dnf &> /dev/null; then
    dnf install -y python3 python3-pip curl git tar || true
elif command -v pacman &> /dev/null; then
    pacman -Sy --noconfirm python python-pip curl git tar || true
fi

INSTALL_DIR="/opt/mcl"
echo -e "\n${YELLOW}[2/4] Setting up secure directory at ${INSTALL_DIR}...${RESET}"
rm -rf "${INSTALL_DIR}"
mkdir -p "${INSTALL_DIR}"

TEMP_DIR=$(mktemp -d)
trap 'rm -rf "${TEMP_DIR}"' EXIT

if [ -d "./mcl_launcher" ]; then
    echo "Found local project files. Copying directly..."
    cp -r ./mcl_launcher "${INSTALL_DIR}/"
    [ -f "./setup.py" ] && cp ./setup.py "${INSTALL_DIR}/"
else
    echo "Downloading latest launcher from GitHub..."
    if curl -sSL "https://github.com/Success009/mcl-launcher-linux/archive/refs/heads/main.tar.gz" -o "${TEMP_DIR}/mcl.tar.gz"; then
        tar -xzf "${TEMP_DIR}/mcl.tar.gz" -C "${TEMP_DIR}"
        cp -r "${TEMP_DIR}/mcl-launcher-linux-main/mcl_launcher" "${INSTALL_DIR}/"
        [ -f "${TEMP_DIR}/mcl-launcher-linux-main/setup.py" ] && cp "${TEMP_DIR}/mcl-launcher-linux-main/setup.py" "${INSTALL_DIR}/"
    else
        git clone https://github.com/Success009/mcl-launcher-linux.git "${TEMP_DIR}/mcl-repo"
        cp -r "${TEMP_DIR}/mcl-repo/mcl_launcher" "${INSTALL_DIR}/"
        [ -f "${TEMP_DIR}/mcl-repo/setup.py" ] && cp "${TEMP_DIR}/mcl-repo/setup.py" "${INSTALL_DIR}/"
    fi
fi

echo -e "\n${YELLOW}[3/4] Configuring isolated Python environment...${RESET}"
python3 -m venv "${INSTALL_DIR}/venv"
"${INSTALL_DIR}/venv/bin/pip" install --upgrade pip setuptools wheel
"${INSTALL_DIR}/venv/bin/pip" install portablemc

BIN_PATH="/usr/local/bin/mcl"
echo -e "\n${YELLOW}[4/4] Creating global 'mcl' command wrapper at ${BIN_PATH}...${RESET}"
cat << 'EOF' > "${BIN_PATH}"
#!/bin/bash
# Global MCL Launcher execution wrapper
export PYTHONPATH="/opt/mcl:${PYTHONPATH}"
exec /opt/mcl/venv/bin/python3 -m mcl_launcher.cli "$@"
EOF

chmod 755 "${BIN_PATH}"
chmod -R 755 "${INSTALL_DIR}"

echo -e "\n${CYAN}==================================================${RESET}"
echo -e "${GREEN}     MCL LAUNCHER INSTALLED SUCCESSFULLY!          ${RESET}"
echo -e "${CYAN}==================================================${RESET}"
echo -e "You can now start the launcher from any terminal by running:"
echo -e "  ${YELLOW}mcl${RESET}"
echo -e "${CYAN}==================================================${RESET}"
