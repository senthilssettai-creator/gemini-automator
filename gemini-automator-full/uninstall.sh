#!/usr/bin/env bash
set -e
echo "Removing /opt/gemini-automator-full (requires sudo)"
sudo rm -rf /opt/gemini-automator-full
rm -f "$HOME/.local/share/applications/gemini-automator.desktop"
rm -f "$HOME/.config/systemd/user/gemini-automator.service"
echo "Uninstalled. You may want to run: systemctl --user daemon-reload"
