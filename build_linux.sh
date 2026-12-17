#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

PYTHON="${PYTHON:-python3}"
PYINSTALLER="${PYINSTALLER:-}"

if [[ -z "$PYINSTALLER" ]]; then
  if "$PYTHON" -m PyInstaller --version >/dev/null 2>&1; then
    PYINSTALLER="$PYTHON -m PyInstaller"
  elif command -v pyinstaller >/dev/null 2>&1; then
    PYINSTALLER="pyinstaller"
  else
    echo "PyInstaller не найден. Установите: pip install -r requirements-linux.txt" >&2
    exit 1
  fi
fi

echo "==> Сборка Nexor (Linux)..."
$PYINSTALLER --clean --noconfirm nexor.spec

echo "==> Добавление скрипта установки, иконки и документации..."
cp -f install_linux.sh dist/Nexor/install_linux.sh
chmod +x dist/Nexor/install_linux.sh
cp -f README.md dist/Nexor/README.md
cp -f LICENSE dist/Nexor/LICENSE
mkdir -p dist/Nexor/assets
cp -f ui/assets/nexor.svg dist/Nexor/assets/nexor.svg
cp -f ui/assets/nexor.png dist/Nexor/assets/nexor.png

echo "==> Упаковка архива dist/Nexor-linux-x64.tar.gz..."
rm -f dist/Nexor-linux-x64.tar.gz
tar -C dist -czf dist/Nexor-linux-x64.tar.gz Nexor

echo ""
echo "Готово!"
echo "  Исполняемый файл: dist/Nexor/Nexor"
echo "  Архив для релиза: dist/Nexor-linux-x64.tar.gz"
