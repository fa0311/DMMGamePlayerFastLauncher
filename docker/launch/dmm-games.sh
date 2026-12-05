#!/bin/bash
# Install a game and put its launcher on the desktop.
set -euo pipefail

read -rp "Product ID of the game to install (e.g. mementomori): " product_id

dgp add "$product_id"
dgp install "$product_id"

launcher="$HOME/Desktop/$product_id.desktop"
cat > "$launcher" <<DESKTOP
[Desktop Entry]
Version=1.0
Type=Application
Name=$product_id
Comment=Launch $product_id via DMMGamePlayerFastLauncher
Exec=dgp launch $product_id
Terminal=true
Categories=Game;
DESKTOP
chmod +x "$launcher"

read -rp "Done. Press Enter to close."
