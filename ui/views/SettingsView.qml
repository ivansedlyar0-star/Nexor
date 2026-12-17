import QtQuick
import QtQuick.Controls.Basic
import ".."
import "../components"

Item {
    id: root
    property var configMap: ({})
    property var platformInfo: ({})
    property var nearbyDevices: []
    property bool scanningNearby: false
    property bool discovering: false
    property bool companionRunning: false
    property string companionUrl: ""

    signal backRequested()
    signal scanAllRequested()
    signal scanNearbyRequested()
    signal pairDeviceRequested(string mac)
    signal configChangedReq(string key, var value)
    signal companionToggled(bool enabled)
    signal openSharedFolderRequested()
    signal copyUrlRequested(string url)
    signal resetRegistryRequested()

    // Back pill
    Rectangle {
        anchors.top: parent.top
        anchors.left: parent.left
        width: 48
        height: 36
        radius: Theme.radiusPill
        color: backMa.containsMouse ? Qt.rgba(1, 1, 1, 0.25) : Qt.rgba(1, 1, 1, 0.14)
        border.color: Theme.hairline
        border.width: 1
        Icon {
            anchors.centerIn: parent
            name: "arrow-left"
            width: 19; height: 19
            color: Theme.textPrimary
        }
        MouseArea {
            id: backMa
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: root.backRequested()
        }
    }

    Text {
        anchors.top: parent.top
        anchors.topMargin: 6
        anchors.left: parent.left
        anchors.leftMargin: 62
        text: "Настройки"
        font.family: Theme.fontFamily
        font.pixelSize: 20
        font.weight: Font.Bold
        color: Theme.textPrimary
    }

    Flickable {
        anchors.fill: parent
        anchors.topMargin: 48
        contentHeight: col.implicitHeight + 22
        clip: true
        boundsBehavior: Flickable.StopAtBounds

        Column {
            id: col
            width: parent.width
            spacing: 11

            // ── Primary CTA: "Подключить новое устройство" ──────────
            Rectangle {
                width: parent.width
                height: 76 + (root.nearbyDevices.length > 0 ? 12 + root.nearbyDevices.length * 44 : 0)
                radius: Theme.radiusModule
                color: Theme.moduleBg
                border.color: Theme.hairline
                border.width: 1
                Behavior on height { NumberAnimation { duration: 180 } }
                clip: true

                Column {
                    anchors.fill: parent
                    anchors.margins: 15
                    spacing: 10

                    Row {
                        width: parent.width
                        spacing: 14
                        Column {
                            width: parent.width - 254
                            anchors.verticalCenter: parent.verticalCenter
                            spacing: 2
                            Text {
                                text: "Новые устройства"
                                font.family: Theme.fontFamily
                                font.pixelSize: 15
                                font.weight: Font.Bold
                                color: Theme.textPrimary
                            }
                            Text {
                                text: root.scanningNearby
                                      ? "Сканирование Bluetooth и шин…"
                                      : "Поиск по Bluetooth, USB/HID, аудио и LAN"
                                font.family: Theme.fontFamily
                                font.pixelSize: 12
                                color: Theme.textSecondary
                            }
                        }
                        Rectangle {
                            width: 240
                            height: 40
                            radius: 20
                            anchors.verticalCenter: parent.verticalCenter
                            color: addDevMa.containsMouse ? "#FFFFFF" : Theme.pillActive
                            Text {
                                anchors.centerIn: parent
                                text: root.scanningNearby ? "Поиск…" : "+ Подключить новое устройство"
                                font.family: Theme.fontFamily
                                font.pixelSize: 12
                                font.weight: Font.DemiBold
                                color: Theme.textInverse
                            }
                            MouseArea {
                                id: addDevMa
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: {
                                    root.scanNearbyRequested()
                                    root.scanAllRequested()
                                }
                            }
                        }
                    }

                    Repeater {
                        model: root.nearbyDevices
                        Rectangle {
                            width: col.width - 30
                            height: 38
                            radius: 12
                            color: Qt.rgba(0, 0, 0, 0.22)
                            Row {
                                anchors.fill: parent
                                anchors.leftMargin: 12
                                anchors.rightMargin: 8
                                spacing: 10
                                Column {
                                    width: parent.width - 116
                                    anchors.verticalCenter: parent.verticalCenter
                                    Text {
                                        text: modelData.name
                                        font.family: Theme.fontFamily
                                        font.pixelSize: 13
                                        font.weight: Font.DemiBold
                                        color: Theme.textPrimary
                                        elide: Text.ElideRight
                                        width: parent.width
                                    }
                                    Text {
                                        text: modelData.address + (modelData.paired ? " • сопряжено" : "")
                                        font.family: Theme.monoFamily
                                        font.pixelSize: 10
                                        color: Theme.textMuted
                                    }
                                }
                                Rectangle {
                                    width: 100
                                    height: 26
                                    radius: 13
                                    anchors.verticalCenter: parent.verticalCenter
                                    color: Qt.rgba(Theme.accentBlue.r, Theme.accentBlue.g, Theme.accentBlue.b, 0.22)
                                    Text {
                                        anchors.centerIn: parent
                                        text: modelData.paired ? "Подключить" : "Сопрячь"
                                        font.family: Theme.fontFamily
                                        font.pixelSize: 12
                                        font.weight: Font.DemiBold
                                        color: Theme.accentBlue
                                    }
                                    MouseArea {
                                        anchors.fill: parent
                                        cursorShape: Qt.PointingHandCursor
                                        onClicked: root.pairDeviceRequested(modelData.address)
                                    }
                                }
                            }
                        }
                    }
                }
            }

            // ── Device Scroll / Layout Mode ("Револьвер" vs "Ряд") ──
            Rectangle {
                id: layoutCard
                readonly property string mode: root.configMap.layout_mode || "flat"
                readonly property bool isRevolver: mode === "revolver_h" || mode === "revolver_v"
                readonly property real sensVal: root.configMap.revolver_sensitivity !== undefined ? root.configMap.revolver_sensitivity : 1.0
                width: parent.width
                height: isRevolver ? 136 : 86
                radius: Theme.radiusModule
                color: Theme.moduleBg
                border.color: Theme.hairline
                border.width: 1
                clip: true
                Behavior on height { NumberAnimation { duration: 200; easing.type: Easing.OutCubic } }

                Column {
                    anchors.fill: parent
                    anchors.margins: 14
                    spacing: 10
                    Text {
                        text: "Прокрутка устройств"
                        font.family: Theme.fontFamily
                        font.pixelSize: 14
                        font.weight: Font.Bold
                        color: Theme.textPrimary
                    }
                    SegmentedControl {
                        compact: true
                        currentValue: layoutCard.mode
                        options: [
                            { label: "Ряд (обычный)", value: "flat" },
                            { label: "Револьвер (гориз.)", value: "revolver_h" },
                            { label: "Револьвер (верт.)", value: "revolver_v" }
                        ]
                        onSelected: function(v) { root.configChangedReq("layout_mode", v) }
                    }
                    Row {
                        width: parent.width
                        visible: layoutCard.isRevolver
                        Text {
                            text: "Чувствительность"
                            font.family: Theme.fontFamily
                            font.pixelSize: 13
                            font.weight: Font.Medium
                            color: Theme.textPrimary
                            width: 170
                            anchors.verticalCenter: parent.verticalCenter
                        }
                        SleekSlider {
                            width: parent.width - 220
                            anchors.verticalCenter: parent.verticalCenter
                            from: 50
                            to: 250
                            stepSize: 10
                            value: Math.round(layoutCard.sensVal * 100)
                            onValueCommitted: function(v) { root.configChangedReq("revolver_sensitivity", v / 100.0) }
                        }
                        Text {
                            width: 44
                            horizontalAlignment: Text.AlignRight
                            text: Number(layoutCard.sensVal).toFixed(1) + "×"
                            font.family: Theme.monoFamily
                            font.pixelSize: 12
                            color: Theme.textSecondary
                            anchors.verticalCenter: parent.verticalCenter
                        }
                    }
                }
            }

            // ── Theme & Visual Customization ────────────────────────
            Rectangle {
                readonly property bool showCustomWheel: (root.configMap.theme_style || "liquid_glass") === "custom"
                width: parent.width
                height: showCustomWheel ? 364 : 208
                radius: Theme.radiusModule
                color: Theme.moduleBg
                border.color: Theme.hairline
                border.width: 1
                Behavior on height { NumberAnimation { duration: 220; easing.type: Easing.OutCubic } }
                clip: true

                Column {
                    anchors.fill: parent
                    anchors.margins: 15
                    spacing: 11

                    Item {
                        width: parent.width
                        height: 22
                        Text {
                            anchors.left: parent.left
                            anchors.verticalCenter: parent.verticalCenter
                            text: "Оформление и тема"
                            font.family: Theme.fontFamily
                            font.pixelSize: 14
                            font.weight: Font.Bold
                            color: Theme.textPrimary
                        }
                        Row {
                            anchors.right: parent.right
                            anchors.verticalCenter: parent.verticalCenter
                            spacing: 6
                            Rectangle {
                                width: 10; height: 10; radius: 5
                                color: Theme.accentBlue
                                anchors.verticalCenter: parent.verticalCenter
                            }
                            Text {
                                text: Theme.styleSource
                                font.family: Theme.fontFamily
                                font.pixelSize: 11
                                color: Theme.textSecondary
                                anchors.verticalCenter: parent.verticalCenter
                            }
                        }
                    }

                    SegmentedControl {
                        compact: true
                        currentValue: root.configMap.theme_style || "liquid_glass"
                        options: [
                            { label: "Liquid Glass", value: "liquid_glass" },
                            { label: "Material You", value: "material_you" },
                            { label: "Система", value: "system" },
                            { label: "Графит", value: "graphite" },
                            { label: "Свой цвет", value: "custom" }
                        ]
                        onSelected: function(v) { root.configChangedReq("theme_style", v) }
                    }

                    ColorWheel {
                        visible: (root.configMap.theme_style || "liquid_glass") === "custom"
                        anchors.horizontalCenter: parent.horizontalCenter
                        wheelSize: 132
                        colorHex: root.configMap.custom_accent || "#8AB4F8"
                        onColorPicked: function(hx) { root.configChangedReq("custom_accent", hx) }
                    }

                    Row {
                        width: parent.width
                        Text {
                            text: "Прозрачность стекла"
                            font.family: Theme.fontFamily
                            font.pixelSize: 13
                            font.weight: Font.Medium
                            color: Theme.textPrimary
                            width: 170
                            anchors.verticalCenter: parent.verticalCenter
                        }
                        SleekSlider {
                            width: parent.width - 220
                            anchors.verticalCenter: parent.verticalCenter
                            from: 45; to: 96
                            value: Math.round((root.configMap.glass_opacity !== undefined ? root.configMap.glass_opacity : 0.78) * 100)
                            onValueCommitted: function(v) { root.configChangedReq("glass_opacity", v / 100.0) }
                        }
                        Text {
                            width: 44
                            horizontalAlignment: Text.AlignRight
                            text: Math.round((root.configMap.glass_opacity !== undefined ? root.configMap.glass_opacity : 0.78) * 100) + "%"
                            font.pixelSize: 12
                            color: Theme.textSecondary
                            anchors.verticalCenter: parent.verticalCenter
                        }
                    }

                    Row {
                        width: parent.width
                        spacing: 14
                        Text {
                            text: "Скругление"
                            font.family: Theme.fontFamily
                            font.pixelSize: 13
                            color: Theme.textPrimary
                            anchors.verticalCenter: parent.verticalCenter
                        }
                        SegmentedControl {
                            compact: true
                            currentValue: root.configMap.corner_style || "soft"
                            options: [
                                { label: "Мягкие", value: "soft" },
                                { label: "Средние", value: "medium" },
                                { label: "Строгие", value: "sharp" }
                            ]
                            onSelected: function(v) { root.configChangedReq("corner_style", v) }
                        }
                        Item { width: 12; height: 1 }
                        Text {
                            text: "Блики"
                            font.family: Theme.fontFamily
                            font.pixelSize: 13
                            color: Theme.textPrimary
                            anchors.verticalCenter: parent.verticalCenter
                        }
                        ToggleSwitch {
                            checked: root.configMap.card_sheen !== false
                            anchors.verticalCenter: parent.verticalCenter
                            onToggled: function(v) { root.configChangedReq("card_sheen", v) }
                        }
                    }
                }
            }

            // ── Mobile LAN Companion Server ─────────────────────────
            Rectangle {
                width: parent.width
                height: root.companionRunning ? 104 : 68
                radius: Theme.radiusModule
                color: Theme.moduleBg
                border.color: Theme.hairline
                border.width: 1
                Behavior on height { NumberAnimation { duration: 160 } }
                clip: true

                Column {
                    anchors.fill: parent
                    anchors.margins: 15
                    spacing: 10
                    Row {
                        width: parent.width
                        Column {
                            width: parent.width - 56
                            spacing: 2
                            Text {
                                text: "LAN-сервер для телефона (без KDE Connect)"
                                font.family: Theme.fontFamily
                                font.pixelSize: 14
                                font.weight: Font.DemiBold
                                color: Theme.textPrimary
                            }
                            Text {
                                text: "Общая папка и заряд через браузер по Wi-Fi"
                                font.family: Theme.fontFamily
                                font.pixelSize: 12
                                color: Theme.textSecondary
                            }
                        }
                        ToggleSwitch {
                            checked: root.companionRunning
                            anchors.verticalCenter: parent.verticalCenter
                            onToggled: function(v) { root.companionToggled(v) }
                        }
                    }

                    Row {
                        visible: root.companionRunning
                        width: parent.width
                        spacing: 10
                        Text {
                            text: root.companionUrl
                            font.family: Theme.monoFamily
                            font.pixelSize: 12
                            color: Theme.accentBlue
                            anchors.verticalCenter: parent.verticalCenter
                            width: parent.width - 210
                        }
                        Rectangle {
                            width: 96; height: 28; radius: 14
                            color: Qt.rgba(1, 1, 1, 0.12)
                            Text { anchors.centerIn: parent; text: "Копировать"; font.pixelSize: 12; color: Theme.textPrimary }
                            MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: root.copyUrlRequested(root.companionUrl) }
                        }
                        Rectangle {
                            width: 96; height: 28; radius: 14
                            color: Qt.rgba(1, 1, 1, 0.12)
                            Text { anchors.centerIn: parent; text: "Папка"; font.pixelSize: 12; color: Theme.textPrimary }
                            MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: root.openSharedFolderRequested() }
                        }
                    }
                }
            }

            // ── System switches ─────────────────────────────────────
            Rectangle {
                width: parent.width
                height: 118
                radius: Theme.radiusModule
                color: Theme.moduleBg
                border.color: Theme.hairline
                border.width: 1

                Column {
                    anchors.fill: parent
                    anchors.margins: 14
                    spacing: 9
                    Row {
                        width: parent.width
                        Text { text: "Автозапуск с системой"; font.family: Theme.fontFamily; font.pixelSize: 13; color: Theme.textPrimary; width: parent.width - 52; anchors.verticalCenter: parent.verticalCenter }
                        ToggleSwitch { checked: !!root.configMap.autostart_enabled; onToggled: function(v) { root.configChangedReq("autostart_enabled", v) } }
                    }
                    Row {
                        width: parent.width
                        Text { text: "Показывать отключённые устройства"; font.family: Theme.fontFamily; font.pixelSize: 13; color: Theme.textPrimary; width: parent.width - 52; anchors.verticalCenter: parent.verticalCenter }
                        ToggleSwitch { checked: root.configMap.show_offline_devices !== false; onToggled: function(v) { root.configChangedReq("show_offline_devices", v) } }
                    }
                    Row {
                        width: parent.width
                        Text { text: "Глобальные горячие клавиши (Windows API)"; font.family: Theme.fontFamily; font.pixelSize: 13; color: Theme.textPrimary; width: parent.width - 52; anchors.verticalCenter: parent.verticalCenter }
                        ToggleSwitch { checked: root.configMap.global_hotkeys_enabled !== false; onToggled: function(v) { root.configChangedReq("global_hotkeys_enabled", v) } }
                    }
                }
            }

            // ── Platform stack & reset ──────────────────────────────
            Rectangle {
                width: parent.width
                height: 82
                radius: Theme.radiusModule
                color: Qt.rgba(0, 0, 0, 0.20)
                border.color: Theme.hairline
                border.width: 1

                Column {
                    anchors.fill: parent
                    anchors.margins: 14
                    spacing: 3
                    Text { text: "Активный стек платформы"; font.family: Theme.fontFamily; font.pixelSize: 13; font.weight: Font.Bold; color: Theme.textPrimary }
                    Text { text: "ОС: " + (root.platformInfo.os || "") + "  •  Аудио: " + (root.platformInfo.audio || ""); font.pixelSize: 12; color: Theme.textSecondary }
                    Text { text: "Windows: build_windows.ps1 (PyInstaller + pycaw + hidapi + DWM Acrylic)"; font.pixelSize: 12; color: Theme.accentBlue }
                }
            }

            Row {
                width: parent.width
                spacing: 10
                Rectangle {
                    width: (parent.width - 10) / 2
                    height: 38
                    radius: 14
                    color: Theme.moduleBg
                    border.color: Theme.hairline
                    border.width: 1
                    Text { anchors.centerIn: parent; text: root.discovering ? "Идёт поиск…" : "Повторить автопоиск команд"; font.pixelSize: 12; font.weight: Font.DemiBold; color: Theme.textPrimary }
                    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: root.scanAllRequested() }
                }
                Rectangle {
                    width: (parent.width - 10) / 2
                    height: 38
                    radius: 14
                    color: Qt.rgba(0.95, 0.47, 0.47, 0.14)
                    border.color: Qt.rgba(0.95, 0.47, 0.47, 0.35)
                    border.width: 1
                    Text { anchors.centerIn: parent; text: "Сбросить реестр устройств"; font.pixelSize: 12; font.weight: Font.DemiBold; color: Theme.statusRed }
                    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: root.resetRegistryRequested() }
                }
            }
        }
    }
}
