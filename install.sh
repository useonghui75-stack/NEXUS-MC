#!/usr/bin/env bash
set -e
echo "Installing NEXUS MC dependencies..."
sudo apt update && sudo apt install -y python3-pyqt5 python3-requests python3-psutil git
mkdir -p "$HOME/.local/share/applications"
cat << DESK > "$HOME/.local/share/applications/nexus-mc.desktop"
[Desktop Entry]
Type=Application
Name=NEXUS MC
Exec=python3 $(pwd)/main.py
Icon=$(pwd)/assets/nexus_icon.png
Terminal=false
Categories=Game;
DESK
echo "NEXUS MC installed! Run: python3 main.py"
