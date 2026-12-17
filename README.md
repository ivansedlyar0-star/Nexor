<p align="center">
  <img src="ui/assets/nexor.svg" alt="Nexor logo" width="112" height="112" />
</p>

<h1 align="center">Nexor</h1>

<p align="center">
  Минималистичный кроссплатформенный центр управления беспроводными и проводными устройствами,<br/>
  микшер приложений и MacroDroid-подобные сценарии по горячим клавишам — в одном окне.
</p>

<p align="center">
  <a href="https://github.com/ivansedlyar0-star/Nexor/releases/latest">
    <img alt="Release" src="https://img.shields.io/github/v/release/ivansedlyar0-star/Nexor?style=flat-square&color=10b981&label=release" />
  </a>
  <a href="https://github.com/ivansedlyar0-star/Nexor/actions/workflows/release.yml">
    <img alt="Build & Tests" src="https://github.com/ivansedlyar0-star/Nexor/actions/workflows/release.yml/badge.svg" />
  </a>
  <img alt="Platform" src="https://img.shields.io/badge/platform-Linux%20%7C%20Windows%2010%2F11-1a1617?style=flat-square" />
  <img alt="UI" src="https://img.shields.io/badge/UI-Qt%206%20%2F%20QML%20Liquid%20Glass-4f46e5?style=flat-square" />
  <img alt="License" src="https://img.shields.io/badge/license-MIT-64748b?style=flat-square" />
</p>

<p align="center">
  <a href="https://github.com/ivansedlyar0-star/Nexor/releases/latest"><b>Скачать для Windows и Linux</b></a>
  ·
  <a href="#поддерживаемые-устройства">Поддерживаемые устройства</a>
  ·
  <a href="#установка">Установка</a>
</p>

---

## Зачем нужен Nexor

Вместо 4–5 отдельных программ для наушников, мыши, телефона, микшера и хоткеев — один лёгкий интерфейс в стиле **Liquid Glass / Material You**:

- **Единая картотека устройств** — автопоиск при первом запуске и подбор рабочих команд, плюс кнопка *«Подключить новое устройство»* в настройках.
- **Свободный «револьвер»** — горизонтальный или вертикальный режим карусели с плавной инерцией (в духе Rhythia) и настраиваемой чувствительностью (`0.5× .. 2.5×`), либо классический ряд карточек.
- **Ненавязчивый микшер** — отдельная громкость по каждому приложению (группирует несколько потоков одного приложения, например игры, Discord и музыку), мастер-громкость и быстрый mute микрофона.
- **Сценарии как в MacroDroid** — цепочки действий по горячим клавишам: например, `Win+Num1` → включить прозрачность на наушниках, выключить микрофон и показать уведомление; `Win+Num2` → включить ANC, вернуть микрофон и приглушить музыку до 30%.
- **Темы оформления** — `Liquid Glass`, `Material You` (считывает системную палитру), `Система`, `Графит` и `Свой цвет` с RGB-кругом, настройкой прозрачности, скруглений и бликов.

<p align="center">
  <img src="docs/preview-revolver.png" alt="Nexor — карусель устройств" width="49%" />
  <img src="docs/preview-settings.png" alt="Nexor — настройки и чувствительность" width="49%" />
</p>

---

## Поддерживаемые устройства

| Категория | Протокол / Бэкенд | Что умеет | Статус / Проверено |
| --- | --- | --- | --- |
| **Наушники Samsung Galaxy Buds** | Bluetooth (BlueZ / Windows PnP) + **Galaxy Buds SPP (RFCOMM)** | Заряд L / R / кейса, переключение **Выкл / ANC / Прозрачность**, громкость, микрофон, выбор основного выхода | ✅ Проверено вживую на **Samsung Galaxy Buds Core** (Linux) |
| **Прочие Bluetooth-наушники** | BlueZ `Battery1` / UPower (Linux), PnP `DEVPKEY_Bluetooth_Battery` (Windows) | Заряд (если отдаётся системой), подключение/отключение, громкость, микрофон, основной выход | ⚠️ Зависит от модели и ОС |
| **Мыши Beken / Compx (`1d57:fa60`, `fa55`, `fa61`)** | Прямой HID (`/dev/hidrawN` на Linux, `hidapi` на Windows) | Заряд (`0x03`), **DPI активной ступени (`0x04`)** + пресеты `800..4800`, **RGB-круг и режимы (`0x05`)**, частота опроса `125–1000 Гц` (`0x06`) | ✅ Проверено вживую на **Furycube G11** (Linux); совместимо с семейством Beken/Compx (напр. Attack Shark X3/X6/X11/R1 — уточняйте раскладку дескриптора) |
| **Прочие игровые мыши и клавиатуры** | `ratbagctl` (`libratbag`), `Solaar` (Logitech), `OpenRGB` | Заряд (Solaar), DPI и частота опроса (libratbag), подсветка (OpenRGB) | ⚙️ При наличии установленных утилит |
| **Смартфоны по LAN** | **KDE Connect** (D-Bus/SFTP на Linux, `kdeconnect-cli` на Windows) + встроенный **Nexor Companion HTTP** (порт `48721`) | Заряд, «Найти телефон», пинг, отправка файлов, открытие общего хранилища / `Nexor Shared` | ✅ Проверено вживую на **Samsung Galaxy S22** (Linux) |
| **Аудиовыходы / колонки и микшер** | **PipeWire / PulseAudio** (`pactl` / `wpctl`, Linux), **WASAPI** (`pycaw`, Windows) | Баланс громкости приложений, мастер-громкость, mute микрофона, смена устройства вывода | ✅ Linux проверен вживую; Windows реализован через `pycaw` |
| **Принтеры и питание ПК** | CUPS / `Get-Printer`, ACPI / `psutil` | Отображение принтеров, статус и процент заряда батареи ноутбука/ПК | ✅ Linux проверен вживую |

> [!NOTE]
> Настройка **незаметно переносит** данные из старого каталога `linkhub` / `LinkHub` при первом запуске Nexor (`~/.config/nexor` на Linux, `%APPDATA%\Nexor` на Windows).

---

## Установка

### Готовые сборки (рекомендуется)

Скачайте последний релиз в разделе [**Releases**](https://github.com/ivansedlyar0-star/Nexor/releases/latest):

#### Windows 10 / 11
1. Скачайте архив **`Nexor-windows-x64.zip`** и распакуйте его в удобную папку (например, `C:\Program Files\Nexor` или `%LOCALAPPDATA%\Nexor`).
2. Запустите `Nexor.exe`.
3. В *Настройках* можно включить **«Автозапуск с системой»** (записывается в `HKCU\Software\Microsoft\Windows\CurrentVersion\Run`).
4. На Windows 11 автоматически включаются скругления и полупрозрачный эффект DWM Acrylic.

> [!IMPORTANT]
> **Про статус Windows-версии:** Windows-архив собирается автоматически через GitHub Actions (`windows-latest`), где проходят компиляция, модульные тесты и QML smoke-test. Аппаратное поведение `pycaw`, `hidapi`, `RegisterHotKey` и `kdeconnect-cli` на реальной машине с Windows рекомендуется перепроверить после установки.

#### Linux (Arch / CachyOS / Ubuntu / Fedora)
1. Скачайте архив **`Nexor-linux-x64.tar.gz`** и распакуйте:
   ```bash
   tar -xzf Nexor-linux-x64.tar.gz
   cd Nexor
   ```
2. Добавьте ярлык и иконку в меню приложений (опционально):
   ```bash
   bash install_linux.sh
   ```
3. Запустите приложение из меню приложений или через `./Nexor`.

---

### Запуск и сборка из исходников

```bash
git clone https://github.com/ivansedlyar0-star/Nexor.git
cd Nexor
```

#### Linux
Системные зависимости: Python 3.10+, `PySide6`, `psutil`, для расширенных функций — `pactl`/`wpctl`, `bluez`/`bluetoothctl`, `kdeconnect-cli`, `notify-send` (опционально: `libratbag`, `solaar`, `openrgb`).

```bash
pip install -r requirements.txt
python3 main.py
```

Сборка standalone-версии и архива `dist/Nexor-linux-x64.tar.gz`:

```bash
pip install -r requirements-linux.txt
bash build_linux.sh
```

#### Windows (PowerShell)
```powershell
.\build_windows.ps1
```
Скрипт создаст `.venv`, установит `requirements-windows.txt` (`PySide6`, `psutil`, `pycaw`, `comtypes`, `pywin32`, `hidapi`, `pyinstaller`), соберёт `dist\Nexor\Nexor.exe` и упакует `dist\Nexor-windows-x64.zip`.

---

## Полезная настройка на Linux

### 1. Права доступа для мышей Furycube G11 / Beken (`1d57:fa60`)
Чтобы управлять DPI, подсветкой и частотой опроса без `root`, нажмите в карточке мыши **«Открыть доступ (udev)»** либо выполните один раз:

```bash
echo 'SUBSYSTEM=="hidraw", ATTRS{idVendor}=="1d57", ATTRS{idProduct}=="fa60", MODE="0660", TAG+="uaccess"' | sudo tee /etc/udev/rules.d/60-nexor-hid.rules
sudo udevadm control --reload-rules && sudo udevadm trigger --subsystem-match=hidraw
```
*(Если мышь сразу не ответила — переподключите 2.4G-приёмник.)*

### 2. Размытие стекла и глобальные бинды в Hyprland
Добавьте в `~/.config/hypr/hyprland.conf`:

```ini
windowrule = blur, title:^(Nexor)$
windowrule = ignorezero, title:^(Nexor)$
windowrule = float, title:^(Nexor)$
windowrule = center, title:^(Nexor)$
```

Для глобальных горячих клавиш сценариев в Wayland откройте вкладку **Сценарии** и нажмите кнопку копирования готовых строк `bind = ...`, либо используйте CLI:

```bash
# Запустить в трее
Nexor --minimized

# Выполнить автопоиск и вывести JSON
Nexor --scan-only

# Выполнить сценарий по ID
Nexor --run-scenario ambient_mute_mic
```

---

## Тестирование и CI

```bash
python3 -m unittest discover -s tests -v
```

Workflow [`.github/workflows/release.yml`](.github/workflows/release.yml) автоматически:
1. Запускает проверку компиляции, unit-тесты и headless QML smoke-test на **Ubuntu** и **Windows**.
2. Собирает `Nexor-linux-x64.tar.gz` и `Nexor-windows-x64.zip`.
3. При пуше тега `v*` публикует оба архива в **GitHub Releases**.

---

## Лицензия

Распространяется под лицензией [MIT](LICENSE).
Реализация протокола Beken/Compx `1d57:fa60` вдохновлена открытым проектом [grivia0/ATKsoft](https://github.com/grivia0/ATKsoft) (MIT).
