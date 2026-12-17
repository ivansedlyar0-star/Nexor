#!/usr/bin/env bash
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="$HOME/.local/share/applications"
ICON_SVG_DIR="$HOME/.local/share/icons/hicolor/scalable/apps"
ICON_PNG_DIR="$HOME/.local/share/icons/hicolor/256x256/apps"
DESKTOP_FILE="$APP_DIR/nexor.desktop"

mkdir -p "$APP_DIR" "$ICON_SVG_DIR" "$ICON_PNG_DIR"

# Install icon (supports both source checkout and extracted release archive)
if [[ -f "$DIR/ui/assets/nexor.svg" ]]; then
  cp -f "$DIR/ui/assets/nexor.svg" "$ICON_SVG_DIR/nexor.svg"
elif [[ -f "$DIR/assets/nexor.svg" ]]; then
  cp -f "$DIR/assets/nexor.svg" "$ICON_SVG_DIR/nexor.svg"
fi

if [[ -f "$DIR/ui/assets/nexor.png" ]]; then
  cp -f "$DIR/ui/assets/nexor.png" "$ICON_PNG_DIR/nexor.png"
elif [[ -f "$DIR/assets/nexor.png" ]]; then
  cp -f "$DIR/assets/nexor.png" "$ICON_PNG_DIR/nexor.png"
fi

# Prefer standalone bundled binary when present, fallback to Python source run
if [[ -x "$DIR/Nexor" ]]; then
  EXEC_CMD="\"$DIR/Nexor\""
  SCENARIO_PREFIX="\"$DIR/Nexor\""
else
  EXEC_CMD="python3 \"$DIR/main.py\""
  SCENARIO_PREFIX="python3 \"$DIR/main.py\""
fi

cat > "$DESKTOP_FILE" <<EOF
[Desktop Entry]
Type=Application
Name=Nexor
Comment=Единый центр управления устройствами, микшер и сценарии
Exec=$EXEC_CMD
Icon=nexor
Terminal=false
Categories=Utility;AudioVideo;Settings;
StartupWMClass=Nexor
EOF

chmod 644 "$DESKTOP_FILE"
if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database "$APP_DIR" >/dev/null 2>&1 || true
fi
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
  gtk-update-icon-cache -f -t "$HOME/.local/share/icons/hicolor" >/dev/null 2>&1 || true
fi

echo "Установлено!"
echo "  Ярлык:  $DESKTOP_FILE"
echo "  Иконка: $ICON_SVG_DIR/nexor.svg"
echo ""
echo "Для размытия стекла (frosted glass) в Hyprland добавьте в ~/.config/hypr/hyprland.conf:"
echo "  windowrule = blur, title:^(Nexor)$"
echo "  windowrule = ignorezero, title:^(Nexor)$"
echo "  windowrule = float, title:^(Nexor)$"
echo "  windowrule = center, title:^(Nexor)$"
echo ""
echo "Пример глобальных биндов для сценариев (кнопка 'Копировать binds' есть в приложении):"
echo "  bind = SUPER, KP_1, exec, $SCENARIO_PREFIX --run-scenario ambient_mute_mic"
echo "  bind = SUPER, KP_2, exec, $SCENARIO_PREFIX --run-scenario focus_anc"
