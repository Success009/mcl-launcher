#!/bin/bash
# MCL Launcher Installer for Linux (Mint / Ubuntu / Debian)
# Created by Success

set -e

# ANSI styling colors
RED='\033[1;31m'
GREEN='\033[1;32m'
CYAN='\033[1;36m'
YELLOW='\033[1;33m'
RESET='\033[0m'

echo -e "${CYAN}==================================================${RESET}"
echo -e "${GREEN}        MCL LAUNCHER - SYSTEM INSTALLER           ${RESET}"
echo -e "${CYAN}==================================================${RESET}"
echo -e "Installing to secure location: /opt/mcl..."

# Check if running with root privileges
if [ "$EUID" -ne 0 ]; then
    echo -e "${RED}Error: This script must be run with root privileges.${RESET}"
    echo -e "Please run: sudo ./install.sh"
    exit 1
fi

# Detect package manager and install system dependencies
echo -e "\n${YELLOW}[1/4] Installing system dependencies via apt...${RESET}"
if command -v apt-get &> /dev/null; then
    apt-get update -y
    apt-get install -y python3 python3-pip python3-venv git
else
    echo -e "${RED}Error: Supported package manager (apt) not found. This script is optimized for Linux Mint/Debian/Ubuntu.${RESET}"
    exit 1
fi

# Set up secure installation directory
INSTALL_DIR="/opt/mcl"
echo -e "\n${YELLOW}[2/4] Setting up installation folders at ${INSTALL_DIR}...${RESET}"
rm -rf "${INSTALL_DIR}"
mkdir -p "${INSTALL_DIR}"

# Determine source files location
TEMP_DIR=""
if [ -d "./mcl_launcher" ]; then
    echo "Using local source directories..."
    cp -r "./mcl_launcher" "${INSTALL_DIR}/"
else
    echo "Local source not found. Downloading latest files from GitHub..."
    TEMP_DIR=$(mktemp -d)
    git clone https://github.com/Success009/mcl-launcher-linux.git "${TEMP_DIR}/mcl-launcher"
    cp -r "${TEMP_DIR}/mcl-launcher/mcl_launcher" "${INSTALL_DIR}/"
fi

# Set up virtual environment and install dependencies
echo -e "\n${YELLOW}[3/4] Creating secure Python environment and installing portablemc...${RESET}"
python3 -m venv "${INSTALL_DIR}/venv"
"${INSTALL_DIR}/venv/bin/pip" install --upgrade pip
"${INSTALL_DIR}/venv/bin/pip" install portablemc

# Create the global executable command mcl
BIN_PATH="/usr/local/bin/mcl"
echo -e "\n${YELLOW}[4/4] Creating global 'mcl' execution wrapper in ${BIN_PATH}...${RESET}"
cat << 'EOF' > "${BIN_PATH}"
#!/bin/bash
# Global MCL Launcher command execution wrapper
/opt/mcl/venv/bin/python3 -m mcl_launcher.cli "$@"
EOF

chmod +x "${BIN_PATH}"

# Ensure opt folder permissions are correct (readable by all users)
chmod -R 755 "${INSTALL_DIR}"

# Clean up temp folder if created
if [ -n "${TEMP_DIR}" ]; then
    rm -rf "${TEMP_DIR}"
fi

echo -e "\n${CYAN}==================================================${RESET}"
echo -e "${GREEN}     MCL LAUNCHER INSTALLED SUCCESSFULLY!          ${RESET}"
echo -e "${CYAN}==================================================${RESET}"
echo -e "Your friend can now launch the TUI dashboard by typing:"
echo -e "  ${YELLOW}mcl${RESET}"
echo -e "Or fuzzy-match to start a specific version immediately:"
echo -e "  ${YELLOW}mcl fabric${RESET}"
echo -e "${CYAN}==================================================${RESET}"
