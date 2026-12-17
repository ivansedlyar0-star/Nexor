# Сборка Nexor в готовое приложение Windows (.exe) + архив релиза
$ErrorActionPreference = "Stop"

Write-Host "==> Создание виртуального окружения..." -ForegroundColor Cyan
if (-not (Test-Path ".venv")) {
    python -m venv .venv
}
.\.venv\Scripts\Activate.ps1

Write-Host "==> Установка зависимостей Windows (PySide6, pycaw, hidapi, PyInstaller)..." -ForegroundColor Cyan
python -m pip install --upgrade pip
pip install -r requirements-windows.txt

Write-Host "==> Сборка Nexor.exe..." -ForegroundColor Cyan
pyinstaller --clean --noconfirm nexor.spec

Write-Host "==> Упаковка архива Nexor-windows-x64.zip..." -ForegroundColor Cyan
Copy-Item -Force "README.md" "dist\Nexor\README.md"
Copy-Item -Force "LICENSE" "dist\Nexor\LICENSE"
if (Test-Path "dist\Nexor-windows-x64.zip") {
    Remove-Item "dist\Nexor-windows-x64.zip" -Force
}
Compress-Archive -Path "dist\Nexor\*" -DestinationPath "dist\Nexor-windows-x64.zip"

Write-Host "`nГотово!" -ForegroundColor Green
Write-Host "  Папка приложения: dist\Nexor\Nexor.exe" -ForegroundColor Gray
Write-Host "  Архив для релиза: dist\Nexor-windows-x64.zip" -ForegroundColor Gray
Write-Host "Для автозапуска с Windows включите переключатель «Автозапуск с системой» в Настройках Nexor." -ForegroundColor Gray
