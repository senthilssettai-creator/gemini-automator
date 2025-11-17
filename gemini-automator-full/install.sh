#!/usr/bin/env bash
set -e
APP_DIR="/opt/gemini-automator-full"
echo "Installing Gemini Automator to $APP_DIR"
if [[ $EUID -ne 0 ]]; then
    echo "You will be asked for sudo to copy files to $APP_DIR."
fi
sudo mkdir -p "$APP_DIR"
sudo cp -r ./* "$APP_DIR/"
sudo chmod +x "$APP_DIR"/*.sh "$APP_DIR"/*.py
echo "Files copied to $APP_DIR"
# desktop file
mkdir -p "$HOME/.local/share/applications"
cp resources/gemini-automator.desktop "$HOME/.local/share/applications/"
echo "Desktop file installed."
# systemd user unit
mkdir -p "$HOME/.config/systemd/user"
cp resources/gemini-automator.service "$HOME/.config/systemd/user/gemini-automator.service"
echo "Systemd user service installed."
echo "Run: systemctl --user daemon-reload && systemctl --user enable --now gemini-automator.service"
echo "Now initialize credential store:"
python3 - <<'PY'
from credential_store import init_store_interactive
try:
    init_store_interactive()
except Exception as e:
    print("Credential store setup failed:", e)
PY
echo "Install complete. Edit ~/.config/gemini-automator/config.json from the example if needed."
