import QtQuick
import QtQuick.Controls.Basic
import ".."
import "../components"

Item {
    id: root
    property var device: ({})
    property bool micMuted: false
    signal backRequested()
    signal commandRequested(string deviceId, string command, string paramsJson)
    signal shareFileRequested(string deviceId)
    signal toggleMicRequested()

    property bool showRgbPicker: false
    property bool showCapsList: false
    property string _lastSyncedId: ""

    readonly property string cat: device.category || "other"
    readonly property var caps: device.capabilities || []
    readonly property var st: device.state || ({})
    readonly property var battDetails: device.batteryDetails || ({})

    function findCap(key) {
        for (let i = 0; i < caps.length; i++) {
            if (caps[i].key === key) return caps[i]
        }
        return null
    }

    function send(cmd, obj) {
        root.commandRequested(device.id || "", cmd, JSON.stringify(obj || {}))
    }

    function _maybeSync() {
        let newId = device.id || ""
        if (visible && newId !== "" && newId !== _lastSyncedId) {
            _lastSyncedId = newId
            if (device.bekenHid && device.bekenAccessible) {
                root.send("read_hid_status", {})
            } else if (device.category === "headphones" && device.connected && findCap("spp_battery")) {
                root.send("query_spp_battery", {})
            }
        }
    }

    onVisibleChanged: {
        if (!visible) _lastSyncedId = ""
        else _maybeSync()
    }

    onDeviceChanged: {
        let newId = device.id || ""
        if (newId !== _lastSyncedId) {
            showRgbPicker = false
            showCapsList = false
            _maybeSync()
        }
    }

    // Back pill (echoes screenshot 2 top-left back arrow)
    Rectangle {
        id: backBtn
        anchors.top: parent.top
        anchors.left: parent.left
        width: 48
        height: 36
        radius: 14
        color: backMa.containsMouse ? Qt.rgba(1, 1, 1, 0.25) : Qt.rgba(1, 1, 1, 0.16)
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

    Row {
        anchors.fill: parent
        anchors.topMargin: 28
        spacing: 26

        // ── LEFT COLUMN: Big silhouette, name, battery pill (screenshot 2) ──
        Column {
            width: Math.round(parent.width * 0.37)
            anchors.verticalCenter: parent.verticalCenter
            spacing: 14

            DeviceIcon {
                anchors.horizontalCenter: parent.horizontalCenter
                width: 148
                height: 148
                category: root.cat
                highlighted: true
                bodyColor: Theme.textPrimary
                accentColor: Theme.accentBlue
            }

            Column {
                width: parent.width
                spacing: 4
                Text {
                    width: parent.width
                    horizontalAlignment: Text.AlignHCenter
                    text: root.device.name || "Устройство"
                    wrapMode: Text.WordWrap
                    font.family: Theme.fontFamily
                    font.pixelSize: 22
                    font.weight: Font.Bold
                    color: Theme.textPrimary
                }
                Text {
                    width: parent.width
                    horizontalAlignment: Text.AlignHCenter
                    text: (root.device.subtitle || "")
                    font.family: Theme.fontFamily
                    font.pixelSize: 12
                    color: Theme.textSecondary
                }
            }

            BatteryPill {
                visible: root.device.batteryPercent !== undefined && root.device.batteryPercent >= 0
                anchors.horizontalCenter: parent.horizontalCenter
                percent: root.device.batteryPercent !== undefined ? root.device.batteryPercent : -1
                charging: !!root.device.batteryCharging
            }

            // L / R / Case details for Galaxy Buds SPP
            Row {
                visible: root.battDetails.left !== undefined || root.battDetails.right !== undefined || root.battDetails.case !== undefined
                anchors.horizontalCenter: parent.horizontalCenter
                spacing: 8
                Repeater {
                    model: [
                        { lbl: "L", val: root.battDetails.left },
                        { lbl: "R", val: root.battDetails.right },
                        { lbl: "Кейс", val: root.battDetails.case }
                    ]
                    Rectangle {
                        visible: modelData.val !== undefined
                        height: 24
                        width: detTxt.implicitWidth + 16
                        radius: 12
                        color: Theme.moduleBg
                        border.color: Theme.hairline
                        border.width: 1
                        Text {
                            id: detTxt
                            anchors.centerIn: parent
                            text: modelData.lbl + " " + modelData.val + "%"
                            font.family: Theme.fontFamily
                            font.pixelSize: 12
                            font.weight: Font.DemiBold
                            color: Theme.textSecondary
                        }
                    }
                }
            }

            // Quick Bluetooth Connect / Disconnect pill
            Rectangle {
                visible: root.device.connection === "bluetooth"
                anchors.horizontalCenter: parent.horizontalCenter
                width: 164
                height: 36
                radius: 18
                color: btMa.containsMouse ? Qt.rgba(1, 1, 1, 0.22) : Theme.moduleBg
                border.color: root.device.connected ? Theme.statusGreen : Theme.hairline
                border.width: 1
                Text {
                    anchors.centerIn: parent
                    text: root.device.connected ? "Отключить BT" : "Подключить BT"
                    font.family: Theme.fontFamily
                    font.pixelSize: 13
                    font.weight: Font.DemiBold
                    color: Theme.textPrimary
                }
                MouseArea {
                    id: btMa
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: root.send(root.device.connected ? "disconnect" : "connect", {})
                }
            }
        }

        // ── RIGHT COLUMN: Dynamic control modules (screenshot 2) ──────────
        Flickable {
            width: parent.width - Math.round(parent.width * 0.37) - 26
            height: parent.height - 10
            contentHeight: modulesCol.implicitHeight + 16
            clip: true
            boundsBehavior: Flickable.StopAtBounds

            Column {
                id: modulesCol
                width: parent.width
                spacing: 12

                // ── HEADPHONES MODULES ─────────────────────────
                Rectangle {
                    visible: root.cat === "headphones"
                    width: parent.width
                    height: 108
                    radius: Theme.radiusModule
                    color: Theme.moduleBg
                    border.color: Theme.hairline
                    border.width: 1

                    Column {
                        anchors.fill: parent
                        anchors.margins: 16
                        spacing: 12
                        Row {
                            width: parent.width
                            spacing: 8
                            Text {
                                text: "Шумоподавление"
                                font.family: Theme.fontFamily
                                font.pixelSize: 15
                                font.weight: Font.DemiBold
                                color: Theme.textPrimary
                            }
                            Rectangle {
                                height: 18
                                width: ncBadge.implicitWidth + 12
                                radius: 9
                                color: {
                                    let c = root.findCap("noise_control")
                                    if (c && c.supported) return Qt.rgba(0.96, 0.77, 0.42, 0.22)
                                    return Qt.rgba(1, 1, 1, 0.1)
                                }
                                anchors.verticalCenter: parent.verticalCenter
                                Text {
                                    id: ncBadge
                                    anchors.centerIn: parent
                                    text: {
                                        let c = root.findCap("noise_control")
                                        return (c && c.supported) ? "SPP • эксп." : "Нет SPP"
                                    }
                                    font.family: Theme.fontFamily
                                    font.pixelSize: 10
                                    font.weight: Font.DemiBold
                                    color: {
                                        let c = root.findCap("noise_control")
                                        return (c && c.supported) ? Theme.statusAmber : Theme.textMuted
                                    }
                                }
                            }
                        }

                        SegmentedControl {
                            currentValue: root.st.noise_mode || "off"
                            options: [
                                { label: "Выкл", value: "off" },
                                { label: "Шумодав", value: "anc" },
                                { label: "Прозрачность", value: "ambient" }
                            ]
                            onSelected: function(v) { root.send("noise_mode", { mode: v }) }
                        }
                    }
                }

                Rectangle {
                    visible: root.cat === "headphones" || root.cat === "speaker"
                    width: parent.width
                    height: 92
                    radius: Theme.radiusModule
                    color: Theme.moduleBg
                    border.color: Theme.hairline
                    border.width: 1

                    Column {
                        anchors.fill: parent
                        anchors.margins: 16
                        spacing: 10
                        Item {
                            width: parent.width
                            height: 22
                            Text {
                                anchors.left: parent.left
                                anchors.verticalCenter: parent.verticalCenter
                                text: "Громкость"
                                font.family: Theme.fontFamily
                                font.pixelSize: 15
                                font.weight: Font.DemiBold
                                color: Theme.textPrimary
                            }
                            Text {
                                anchors.right: parent.right
                                anchors.verticalCenter: parent.verticalCenter
                                text: (root.st.volume !== undefined ? root.st.volume : 70) + "%"
                                font.family: Theme.fontFamily
                                font.pixelSize: 14
                                font.weight: Font.Bold
                                color: Theme.textSecondary
                            }
                        }
                        SleekSlider {
                            width: parent.width
                            from: 0
                            to: 100
                            value: root.st.volume !== undefined ? root.st.volume : 70
                            onValueCommitted: function(v) {
                                root.send(root.cat === "headphones" ? "headset_volume" : "set_volume", { volume: v })
                            }
                        }
                    }
                }

                Row {
                    visible: root.cat === "headphones"
                    width: parent.width
                    spacing: 10

                    Rectangle {
                        width: (parent.width - 10) / 2
                        height: 46
                        radius: 16
                        color: root.micMuted ? Qt.rgba(0.95, 0.47, 0.47, 0.25) : Theme.moduleBg
                        border.color: root.micMuted ? Theme.statusRed : Theme.hairline
                        border.width: 1
                        Text {
                            anchors.centerIn: parent
                            text: root.micMuted ? "Микрофон выкл." : "Микрофон вкл."
                            font.family: Theme.fontFamily
                            font.pixelSize: 13
                            font.weight: Font.DemiBold
                            color: root.micMuted ? Theme.statusRed : Theme.textPrimary
                        }
                        MouseArea {
                            anchors.fill: parent
                            cursorShape: Qt.PointingHandCursor
                            onClicked: root.toggleMicRequested()
                        }
                    }

                    Rectangle {
                        width: (parent.width - 10) / 2
                        height: 46
                        radius: 16
                        color: defHpMa.containsMouse ? Theme.moduleHover : Theme.moduleBg
                        border.color: root.st.is_default ? Theme.statusGreen : Theme.hairline
                        border.width: 1
                        Text {
                            anchors.centerIn: parent
                            text: root.st.is_default ? "✓ Активный выход" : "Сделать основным"
                            font.family: Theme.fontFamily
                            font.pixelSize: 13
                            font.weight: Font.DemiBold
                            color: Theme.textPrimary
                        }
                        MouseArea {
                            id: defHpMa
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: root.send("headset_set_default", {})
                        }
                    }
                }

                Rectangle {
                    visible: root.cat === "headphones" && root.findCap("spp_battery") !== null
                    width: parent.width
                    height: 44
                    radius: 16
                    color: sppMa.containsMouse ? Theme.moduleHover : Theme.moduleBg
                    border.color: Theme.hairline
                    border.width: 1
                    Text {
                        anchors.centerIn: parent
                        text: "Запросить заряд L / R / кейс (SPP)"
                        font.family: Theme.fontFamily
                        font.pixelSize: 13
                        font.weight: Font.Medium
                        color: Theme.textSecondary
                    }
                    MouseArea {
                        id: sppMa
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: root.send("query_spp_battery", {})
                    }
                }

                // ── SPEAKER DEFAULT OUTPUT ─────────────────────
                Rectangle {
                    visible: root.cat === "speaker"
                    width: parent.width
                    height: 48
                    radius: 16
                    color: spkDefMa.containsMouse ? Theme.moduleHover : Theme.moduleBg
                    border.color: root.st.is_default ? Theme.statusGreen : Theme.hairline
                    border.width: 1
                    Text {
                        anchors.centerIn: parent
                        text: root.st.is_default ? "✓ Выбрано выходом по умолчанию" : "Сделать выходом по умолчанию"
                        font.family: Theme.fontFamily
                        font.pixelSize: 14
                        font.weight: Font.DemiBold
                        color: Theme.textPrimary
                    }
                    MouseArea {
                        id: spkDefMa
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: root.send("set_default_sink", {})
                    }
                }

                // ── FURYCUBE G11 / BEKEN HID ACTION BAR ─────────
                Row {
                    visible: root.cat === "mouse" && !!root.device.bekenHid
                    width: parent.width
                    spacing: 10

                    Rectangle {
                        visible: !root.device.bekenAccessible
                        width: parent.width - 140
                        height: 44
                        radius: Theme.radiusPill
                        color: Qt.rgba(0.96, 0.77, 0.42, 0.20)
                        border.color: Theme.statusAmber
                        border.width: 1
                        Text {
                            anchors.centerIn: parent
                            text: "Открыть доступ (udev)"
                            font.family: Theme.fontFamily
                            font.pixelSize: 13
                            font.weight: Font.DemiBold
                            color: Theme.statusAmber
                        }
                        MouseArea {
                            anchors.fill: parent
                            cursorShape: Qt.PointingHandCursor
                            onClicked: root.send("install_udev", {})
                        }
                    }

                    Rectangle {
                        visible: !root.device.bekenAccessible
                        width: 130
                        height: 44
                        radius: Theme.radiusPill
                        color: cpUdevMa.containsMouse ? Theme.moduleHover : Theme.moduleBg
                        border.color: Theme.hairline
                        border.width: 1
                        Text {
                            anchors.centerIn: parent
                            text: "Копировать"
                            font.family: Theme.fontFamily
                            font.pixelSize: 12
                            font.weight: Font.Medium
                            color: Theme.textSecondary
                        }
                        MouseArea {
                            id: cpUdevMa
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: hubCtrl.copyToClipboard(
                                "echo 'SUBSYSTEM==\"hidraw\", ATTRS{idVendor}==\"1d57\", ATTRS{idProduct}==\"fa60\", MODE=\"0660\", TAG+=\"uaccess\"' | sudo tee /etc/udev/rules.d/60-nexor-hid.rules && sudo udevadm control --reload-rules && sudo udevadm trigger --subsystem-match=hidraw"
                            )
                        }
                    }

                    Rectangle {
                        visible: !!root.device.bekenAccessible
                        width: parent.width
                        height: 42
                        radius: Theme.radiusPill
                        color: hidSyncMa.containsMouse ? Theme.moduleHover : Theme.moduleBg
                        border.color: Theme.statusGreen
                        border.width: 1
                        Text {
                            anchors.centerIn: parent
                            text: "Считать заряд и настройки (Beken HID)"
                            font.family: Theme.fontFamily
                            font.pixelSize: 13
                            font.weight: Font.DemiBold
                            color: Theme.statusGreen
                        }
                        MouseArea {
                            id: hidSyncMa
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: root.send("read_hid_status", {})
                        }
                    }
                }

                // ── MOUSE: DPI ─────────────────────────────────
                Rectangle {
                    visible: root.cat === "mouse"
                    width: parent.width
                    height: 162
                    radius: Theme.radiusModule
                    color: Theme.moduleBg
                    border.color: Theme.hairline
                    border.width: 1

                    Column {
                        anchors.fill: parent
                        anchors.margins: 16
                        spacing: 10
                        Row {
                            width: parent.width
                            spacing: 8
                            Text {
                                text: "Настройка DPI"
                                font.family: Theme.fontFamily
                                font.pixelSize: 16
                                font.weight: Font.Bold
                                color: Theme.textPrimary
                            }
                            Rectangle {
                                height: 18
                                width: dpiStatus.implicitWidth + 12
                                radius: 9
                                color: {
                                    let c = root.findCap("dpi")
                                    return (c && c.supported) ? Qt.rgba(0.42, 0.85, 0.60, 0.2) : Qt.rgba(1, 1, 1, 0.09)
                                }
                                anchors.verticalCenter: parent.verticalCenter
                                Text {
                                    id: dpiStatus
                                    anchors.centerIn: parent
                                    text: {
                                        let c = root.findCap("dpi")
                                        if (c && c.supported) {
                                            return root.st.dpi_stage ? ("Ступень " + root.st.dpi_stage + " • " + c.backend) : c.backend
                                        }
                                        return root.device.bekenHid ? "Нужен udev" : "Профиль"
                                    }
                                    font.family: Theme.fontFamily
                                    font.pixelSize: 10
                                    font.weight: Font.DemiBold
                                    color: {
                                        let c = root.findCap("dpi")
                                        return (c && c.supported) ? Theme.statusGreen : Theme.statusAmber
                                    }
                                }
                            }
                        }
                        SleekSlider {
                            width: parent.width
                            from: 200
                            to: 10000
                            stepSize: 100
                            editable: true
                            suffix: "DPI"
                            value: root.st.dpi !== undefined ? root.st.dpi : 1600
                            onValueCommitted: function(v) { root.send("set_dpi", { dpi: v }) }
                        }
                        Row {
                            anchors.horizontalCenter: parent.horizontalCenter
                            spacing: 6
                            Repeater {
                                model: [800, 1200, 1600, 2400, 3200, 4800]
                                Rectangle {
                                    readonly property bool active: (root.st.dpi === modelData)
                                    height: 24
                                    width: dpTxt.implicitWidth + 14
                                    radius: 12
                                    color: active ? Qt.rgba(Theme.accentBlue.r, Theme.accentBlue.g, Theme.accentBlue.b, 0.28) : Qt.rgba(1, 1, 1, 0.08)
                                    border.color: active ? Theme.accentBlue : Theme.hairline
                                    border.width: 1
                                    Text {
                                        id: dpTxt
                                        anchors.centerIn: parent
                                        text: modelData.toString()
                                        font.family: Theme.fontFamily
                                        font.pixelSize: 11
                                        font.weight: active ? Font.DemiBold : Font.Medium
                                        color: active ? "#FFFFFF" : Theme.textSecondary
                                    }
                                    MouseArea {
                                        anchors.fill: parent
                                        cursorShape: Qt.PointingHandCursor
                                        onClicked: root.send("set_dpi", { dpi: modelData })
                                    }
                                }
                            }
                        }
                    }
                }

                // ── MOUSE / KEYBOARD: RGB COLOR WHEEL ──────────
                Rectangle {
                    visible: root.cat === "mouse" || root.cat === "keyboard"
                    width: parent.width
                    height: root.showRgbPicker ? 264 : 50
                    radius: Theme.radiusModule
                    color: rgbMa.containsMouse && !root.showRgbPicker ? Theme.moduleHover : Theme.moduleBg
                    border.color: Theme.hairline
                    border.width: 1
                    Behavior on height { NumberAnimation { duration: 220; easing.type: Easing.OutCubic } }
                    clip: true

                    Column {
                        anchors.fill: parent
                        anchors.margins: 14
                        spacing: 12

                        Item {
                            width: parent.width
                            height: 22
                            Text {
                                anchors.left: parent.left
                                anchors.verticalCenter: parent.verticalCenter
                                text: "Настройка подсветки"
                                font.family: Theme.fontFamily
                                font.pixelSize: 15
                                font.weight: Font.DemiBold
                                color: Theme.textPrimary
                            }
                            Rectangle {
                                anchors.right: parent.right
                                anchors.verticalCenter: parent.verticalCenter
                                width: 20
                                height: 20
                                radius: 10
                                color: root.st.rgb_color || Theme.accentBlue
                                border.color: Qt.rgba(1, 1, 1, 0.55)
                                border.width: 1.5
                            }
                        }

                        ColorWheel {
                            visible: root.showRgbPicker
                            anchors.horizontalCenter: parent.horizontalCenter
                            wheelSize: 132
                            colorHex: root.st.rgb_color || Theme.accentBlue
                            onColorPicked: function(hx) {
                                root.send("set_rgb", {
                                    color: hx,
                                    mode: root.st.rgb_mode || "static",
                                    brightness: root.st.rgb_brightness || 6
                                })
                            }
                        }

                        SegmentedControl {
                            visible: root.showRgbPicker
                            anchors.horizontalCenter: parent.horizontalCenter
                            compact: true
                            currentValue: root.st.rgb_mode || "static"
                            options: [
                                { label: "Статика", value: "static" },
                                { label: "Дыхание", value: "breathing" },
                                { label: "Неон", value: "neon" },
                                { label: "Волна", value: "wave" },
                                { label: "Выкл", value: "off" }
                            ]
                            onSelected: function(v) {
                                root.send("set_rgb", {
                                    color: root.st.rgb_color || "#8AB4F8",
                                    mode: v,
                                    brightness: root.st.rgb_brightness || 6
                                })
                            }
                        }
                    }

                    MouseArea {
                        id: rgbMa
                        anchors.top: parent.top
                        anchors.left: parent.left
                        anchors.right: parent.right
                        height: 48
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: root.showRgbPicker = !root.showRgbPicker
                    }
                }

                // ── MOUSE: POLLING RATE ────────────────────────
                Rectangle {
                    visible: root.cat === "mouse"
                    width: parent.width
                    height: 92
                    radius: Theme.radiusModule
                    color: Theme.moduleBg
                    border.color: Theme.hairline
                    border.width: 1

                    Column {
                        anchors.fill: parent
                        anchors.margins: 14
                        spacing: 10
                        Text {
                            text: "Частота опроса"
                            font.family: Theme.fontFamily
                            font.pixelSize: 15
                            font.weight: Font.DemiBold
                            color: Theme.textPrimary
                        }
                        SegmentedControl {
                            compact: true
                            currentValue: String(root.st.polling_rate || 1000)
                            options: [
                                { label: "125 Гц", value: "125" },
                                { label: "250 Гц", value: "250" },
                                { label: "500 Гц", value: "500" },
                                { label: "1000 Гц", value: "1000" }
                            ]
                            onSelected: function(v) { root.send("set_polling_rate", { rate: parseInt(v) }) }
                        }
                    }
                }

                // ── PHONE (LAN / KDE Connect) MODULES ──────────
                Rectangle {
                    visible: root.cat === "phone"
                    width: parent.width
                    height: 54
                    radius: Theme.radiusModule
                    color: storMa.containsMouse ? Theme.moduleHover : Theme.moduleBg
                    border.color: Theme.hairline
                    border.width: 1
                    Row {
                        anchors.fill: parent
                        anchors.leftMargin: 18
                        anchors.rightMargin: 18
                        Text {
                            text: "Общее хранилище"
                            font.family: Theme.fontFamily
                            font.pixelSize: 15
                            font.weight: Font.DemiBold
                            color: Theme.textPrimary
                            anchors.verticalCenter: parent.verticalCenter
                            width: parent.width - 80
                        }
                        Text {
                            text: "Открыть →"
                            font.family: Theme.fontFamily
                            font.pixelSize: 13
                            font.weight: Font.Medium
                            color: Theme.accentBlue
                            anchors.verticalCenter: parent.verticalCenter
                        }
                    }
                    MouseArea {
                        id: storMa
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: root.send("open_storage", {})
                    }
                }

                Row {
                    visible: root.cat === "phone"
                    width: parent.width
                    spacing: 10
                    Repeater {
                        model: [
                            { label: "Найти телефон", cmd: "ring" },
                            { label: "Отправить файл", cmd: "share" },
                            { label: "Пинг", cmd: "ping" }
                        ]
                        Rectangle {
                            width: (parent.width - 20) / 3
                            height: 48
                            radius: 16
                            color: phMa.containsMouse ? Theme.moduleHover : Theme.moduleBg
                            border.color: Theme.hairline
                            border.width: 1
                            Text {
                                anchors.centerIn: parent
                                text: modelData.label
                                font.family: Theme.fontFamily
                                font.pixelSize: 12
                                font.weight: Font.DemiBold
                                color: Theme.textPrimary
                            }
                            MouseArea {
                                id: phMa
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: {
                                    if (modelData.cmd === "share") root.shareFileRequested(root.device.id || "")
                                    else root.send(modelData.cmd, {})
                                }
                            }
                        }
                    }
                }

                // ── PRINTER MODULES ────────────────────────────
                Row {
                    visible: root.cat === "printer"
                    width: parent.width
                    spacing: 10
                    Rectangle {
                        width: (parent.width - 10) / 2
                        height: 48
                        radius: 16
                        color: pqMa.containsMouse ? Theme.moduleHover : Theme.moduleBg
                        border.color: Theme.hairline
                        border.width: 1
                        Text {
                            anchors.centerIn: parent
                            text: "Очередь печати"
                            font.family: Theme.fontFamily
                            font.pixelSize: 13
                            font.weight: Font.DemiBold
                            color: Theme.textPrimary
                        }
                        MouseArea {
                            id: pqMa
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: root.send("printer_queue", {})
                        }
                    }
                    Rectangle {
                        width: (parent.width - 10) / 2
                        height: 48
                        radius: 16
                        color: ptMa.containsMouse ? Theme.moduleHover : Theme.moduleBg
                        border.color: Theme.hairline
                        border.width: 1
                        Text {
                            anchors.centerIn: parent
                            text: "Пробная страница"
                            font.family: Theme.fontFamily
                            font.pixelSize: 13
                            font.weight: Font.DemiBold
                            color: Theme.textPrimary
                        }
                        MouseArea {
                            id: ptMa
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: root.send("printer_test", {})
                        }
                    }
                }

                // ── DISCOVERED CAPABILITIES REPORT (always accessible) ──
                Rectangle {
                    width: parent.width
                    height: root.showCapsList ? (46 + root.caps.length * 30 + 10) : 42
                    radius: 16
                    color: Qt.rgba(0, 0, 0, 0.16)
                    border.color: Theme.hairline
                    border.width: 1
                    clip: true
                    Behavior on height { NumberAnimation { duration: 160 } }

                    Column {
                        anchors.fill: parent
                        anchors.margins: 12
                        spacing: 6

                        Row {
                            width: parent.width
                            Text {
                                text: "Найденные команды (" + root.caps.length + ")"
                                font.family: Theme.fontFamily
                                font.pixelSize: 12
                                font.weight: Font.DemiBold
                                color: Theme.textSecondary
                                width: parent.width - 20
                            }
                            Text {
                                text: root.showCapsList ? "−" : "+"
                                font.pixelSize: 15
                                color: Theme.textMuted
                            }
                        }

                        Repeater {
                            model: root.caps
                            Row {
                                visible: root.showCapsList
                                width: parent.width
                                height: 24
                                spacing: 8
                                Rectangle {
                                    width: 7
                                    height: 7
                                    radius: 3.5
                                    anchors.verticalCenter: parent.verticalCenter
                                    color: modelData.supported ? (modelData.experimental ? Theme.statusAmber : Theme.statusGreen) : Theme.textMuted
                                }
                                Text {
                                    text: modelData.label + " — " + modelData.backend
                                    font.family: Theme.fontFamily
                                    font.pixelSize: 12
                                    color: modelData.supported ? Theme.textPrimary : Theme.textMuted
                                    elide: Text.ElideRight
                                    width: parent.width - 20
                                    anchors.verticalCenter: parent.verticalCenter
                                }
                            }
                        }
                    }

                    MouseArea {
                        anchors.top: parent.top
                        anchors.left: parent.left
                        anchors.right: parent.right
                        height: 40
                        cursorShape: Qt.PointingHandCursor
                        onClicked: root.showCapsList = !root.showCapsList
                    }
                }
            }
        }
    }
}
