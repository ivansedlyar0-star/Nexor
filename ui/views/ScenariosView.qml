import QtQuick
import QtQuick.Controls.Basic
import ".."
import "../components"

Item {
    id: root
    property var scenarios: []
    property var logs: []
    property string hotkeyMode: ""
    property string hyprlandSnippet: ""

    signal runRequested(string scenarioId)
    signal toggleRequested(string scenarioId, bool enabled)
    signal deleteRequested(string scenarioId)
    signal saveRequested(string scenarioJson)
    signal copySnippetRequested(string text)

    property bool editorOpen: false
    property string editId: ""
    property string editName: ""
    property string editHotkey: "Win+Num3"
    property var editActions: []

    function openNew() {
        editId = ""
        editName = ""
        editHotkey = "Win+Num3"
        editActions = [
            { type: "headphones_noise_mode", params: { mode: "ambient" } },
            { type: "mic_mute", params: { state: "mute" } }
        ]
        editorOpen = true
    }

    function openEdit(sc) {
        editId = sc.id || ""
        editName = sc.name || ""
        editHotkey = sc.hotkey || ""
        let copied = []
        for (let i = 0; i < (sc.actions || []).length; i++) {
            copied.push({
                type: sc.actions[i].type,
                params: JSON.parse(JSON.stringify(sc.actions[i].params || {}))
            })
        }
        editActions = copied
        editorOpen = true
    }

    function addAction(actionType) {
        let copy = editActions.slice()
        let defaults = {
            "headphones_noise_mode": { mode: "ambient" },
            "mic_mute": { state: "mute" },
            "master_volume": { volume: 40 },
            "app_volume": { app: "discord", volume: 100 },
            "phone_ring": {},
            "device_dpi": { dpi: 1600 },
            "device_rgb": { color: "#8AB4F8", mode: "static" },
            "notify": { title: "Nexor", message: "Сценарий выполнен" },
            "delay": { ms: 300 },
            "shell": { command: "" }
        }
        copy.push({ type: actionType, params: defaults[actionType] || {} })
        editActions = copy
    }

    function removeAction(idx) {
        let copy = editActions.slice()
        copy.splice(idx, 1)
        editActions = copy
    }

    function updateActionParam(idx, key, val) {
        let copy = editActions.slice()
        let p = JSON.parse(JSON.stringify(copy[idx].params || {}))
        p[key] = val
        copy[idx] = { type: copy[idx].type, params: p }
        editActions = copy
    }

    function actionTitle(t) {
        let map = {
            "headphones_noise_mode": "Наушники: ANC / Прозрачность",
            "mic_mute": "Микрофон",
            "master_volume": "Общая громкость",
            "app_volume": "Громкость приложения",
            "phone_ring": "Найти телефон",
            "device_dpi": "DPI мыши",
            "device_rgb": "Подсветка",
            "notify": "Уведомление",
            "delay": "Пауза",
            "shell": "Команда"
        }
        return map[t] || t
    }

    // ── LIST VIEW ─────────────────────────────────────────────────────
    Column {
        anchors.fill: parent
        spacing: 12
        visible: !root.editorOpen

        Row {
            width: parent.width
            spacing: 10

            Column {
                width: parent.width - 280
                spacing: 2
                Text {
                    text: "Сценарии и горячие клавиши"
                    font.family: Theme.fontFamily
                    font.pixelSize: 16
                    font.weight: Font.Bold
                    color: Theme.textPrimary
                }
                Text {
                    text: root.hotkeyMode
                    font.family: Theme.fontFamily
                    font.pixelSize: 12
                    color: Theme.textMuted
                    elide: Text.ElideRight
                    width: parent.width
                }
            }

            Rectangle {
                width: 124
                height: 34
                radius: 17
                visible: root.hyprlandSnippet !== ""
                color: hyprMa.containsMouse ? Theme.moduleHover : Theme.moduleBg
                border.color: Theme.hairline
                border.width: 1
                anchors.verticalCenter: parent.verticalCenter
                Text {
                    anchors.centerIn: parent
                    text: "Копировать binds"
                    font.family: Theme.fontFamily
                    font.pixelSize: 12
                    font.weight: Font.Medium
                    color: Theme.textSecondary
                }
                MouseArea {
                    id: hyprMa
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: root.copySnippetRequested(root.hyprlandSnippet)
                }
            }

            Rectangle {
                width: 136
                height: 34
                radius: 17
                color: newMa.containsMouse ? "#FFFFFF" : Theme.pillActive
                anchors.verticalCenter: parent.verticalCenter
                Text {
                    anchors.centerIn: parent
                    text: "+ Новый сценарий"
                    font.family: Theme.fontFamily
                    font.pixelSize: 12
                    font.weight: Font.DemiBold
                    color: Theme.textInverse
                }
                MouseArea {
                    id: newMa
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: root.openNew()
                }
            }
        }

        // Scenario cards
        Flickable {
            width: parent.width
            height: parent.height - 134
            contentHeight: scCol.implicitHeight + 10
            clip: true
            boundsBehavior: Flickable.StopAtBounds

            Column {
                id: scCol
                width: parent.width
                spacing: 10

                Repeater {
                    model: root.scenarios
                    delegate: Rectangle {
                        width: scCol.width
                        height: Math.max(88, cardInner.implicitHeight + 26)
                        radius: Theme.radiusModule
                        color: Theme.moduleBg
                        border.color: Theme.hairline
                        border.width: 1
                        opacity: modelData.enabled ? 1.0 : 0.56

                        Column {
                            id: cardInner
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.verticalCenter: parent.verticalCenter
                            anchors.margins: 16
                            spacing: 9

                            Row {
                                width: parent.width
                                spacing: 10

                                // Hotkey pill
                                Rectangle {
                                    height: 26
                                    width: Math.max(76, hkText.implicitWidth + 18)
                                    radius: 9
                                    color: Qt.rgba(0.54, 0.71, 0.97, 0.18)
                                    border.color: Qt.rgba(0.54, 0.71, 0.97, 0.45)
                                    border.width: 1
                                    anchors.verticalCenter: parent.verticalCenter
                                    Text {
                                        id: hkText
                                        anchors.centerIn: parent
                                        text: modelData.hotkey || "Без клавиш"
                                        font.family: Theme.monoFamily
                                        font.pixelSize: 12
                                        font.weight: Font.DemiBold
                                        color: Theme.accentBlue
                                    }
                                }

                                Text {
                                    text: modelData.name
                                    font.family: Theme.fontFamily
                                    font.pixelSize: 15
                                    font.weight: Font.Bold
                                    color: Theme.textPrimary
                                    anchors.verticalCenter: parent.verticalCenter
                                    width: parent.width - 260
                                    elide: Text.ElideRight
                                }

                                // Run button
                                Rectangle {
                                    width: 62
                                    height: 28
                                    radius: 14
                                    anchors.verticalCenter: parent.verticalCenter
                                    color: runMa.containsMouse ? "#FFFFFF" : Qt.rgba(1, 1, 1, 0.16)
                                    Text {
                                        anchors.centerIn: parent
                                        text: "▶ Пуск"
                                        font.family: Theme.fontFamily
                                        font.pixelSize: 12
                                        font.weight: Font.DemiBold
                                        color: runMa.containsMouse ? Theme.textInverse : Theme.textPrimary
                                    }
                                    MouseArea {
                                        id: runMa
                                        anchors.fill: parent
                                        hoverEnabled: true
                                        cursorShape: Qt.PointingHandCursor
                                        onClicked: root.runRequested(modelData.id)
                                    }
                                }

                                // Edit icon
                                Rectangle {
                                    width: 28
                                    height: 28
                                    radius: 14
                                    anchors.verticalCenter: parent.verticalCenter
                                    color: Qt.rgba(1, 1, 1, 0.08)
                                    Text {
                                        anchors.centerIn: parent
                                        text: "✎"
                                        font.pixelSize: 13
                                        color: Theme.textSecondary
                                    }
                                    MouseArea {
                                        anchors.fill: parent
                                        cursorShape: Qt.PointingHandCursor
                                        onClicked: root.openEdit(modelData)
                                    }
                                }

                                ToggleSwitch {
                                    anchors.verticalCenter: parent.verticalCenter
                                    checked: !!modelData.enabled
                                    onToggled: function(v) { root.toggleRequested(modelData.id, v) }
                                }
                            }

                            // MacroDroid-style action flow chips
                            Flow {
                                width: parent.width
                                spacing: 6
                                property var acts: modelData.actions || []
                                Repeater {
                                    model: parent.acts
                                    delegate: Row {
                                        spacing: 6
                                        Rectangle {
                                            height: 24
                                            width: chipLbl.implicitWidth + 16
                                            radius: 12
                                            color: Qt.rgba(1, 1, 1, 0.08)
                                            Text {
                                                id: chipLbl
                                                anchors.centerIn: parent
                                                text: modelData.label || modelData.type
                                                font.family: Theme.fontFamily
                                                font.pixelSize: 12
                                                color: Theme.textSecondary
                                            }
                                        }
                                        Text {
                                            visible: index < ((parent.parent.acts || []).length - 1)
                                            text: "→"
                                            color: Theme.textMuted
                                            font.pixelSize: 12
                                            anchors.verticalCenter: parent.verticalCenter
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }

        // Compact execution log footer
        Rectangle {
            width: parent.width
            height: 76
            radius: 16
            color: Qt.rgba(0, 0, 0, 0.22)
            border.color: Theme.hairline
            border.width: 1

            Column {
                anchors.fill: parent
                anchors.margins: 11
                spacing: 4
                Text {
                    text: "Журнал выполнения"
                    font.family: Theme.fontFamily
                    font.pixelSize: 11
                    font.weight: Font.DemiBold
                    color: Theme.textMuted
                }
                Text {
                    visible: root.logs.length === 0
                    text: "Нажмите «▶ Пуск» или горячую клавишу сценария, чтобы увидеть результат каждого шага."
                    font.family: Theme.fontFamily
                    font.pixelSize: 12
                    color: Theme.textMuted
                    opacity: 0.72
                }
                ListView {
                    visible: root.logs.length > 0
                    width: parent.width
                    height: 38
                    clip: true
                    model: root.logs
                    delegate: Text {
                        width: parent.width
                        elide: Text.ElideRight
                        font.family: Theme.monoFamily
                        font.pixelSize: 11
                        color: modelData.ok ? Theme.statusGreen : Theme.statusAmber
                        text: "[" + modelData.timestamp + "] " + modelData.step + " — " + modelData.message
                    }
                }
            }
        }
    }

    // ── MACRODROID-STYLE SCENARIO EDITOR ──────────────────────────────
    Column {
        anchors.fill: parent
        spacing: 12
        visible: root.editorOpen

        Row {
            width: parent.width
            spacing: 12
            Rectangle {
                width: 40
                height: 32
                radius: 12
                color: Qt.rgba(1, 1, 1, 0.14)
                Text { anchors.centerIn: parent; text: "←"; color: Theme.textPrimary; font.pixelSize: 16 }
                MouseArea {
                    anchors.fill: parent
                    cursorShape: Qt.PointingHandCursor
                    onClicked: root.editorOpen = false
                }
            }
            Text {
                text: root.editId === "" ? "Новый сценарий" : "Редактирование сценария"
                font.family: Theme.fontFamily
                font.pixelSize: 16
                font.weight: Font.Bold
                color: Theme.textPrimary
                anchors.verticalCenter: parent.verticalCenter
                width: parent.width - 240
            }
            Rectangle {
                visible: root.editId !== ""
                width: 82
                height: 32
                radius: 16
                color: Qt.rgba(0.95, 0.47, 0.47, 0.2)
                border.color: Theme.statusRed
                border.width: 1
                Text { anchors.centerIn: parent; text: "Удалить"; color: Theme.statusRed; font.pixelSize: 12; font.weight: Font.DemiBold }
                MouseArea {
                    anchors.fill: parent
                    cursorShape: Qt.PointingHandCursor
                    onClicked: {
                        root.deleteRequested(root.editId)
                        root.editorOpen = false
                    }
                }
            }
            Rectangle {
                width: 96
                height: 32
                radius: 16
                color: Theme.pillActive
                Text { anchors.centerIn: parent; text: "Сохранить"; color: Theme.textInverse; font.pixelSize: 12; font.weight: Font.DemiBold }
                MouseArea {
                    anchors.fill: parent
                    cursorShape: Qt.PointingHandCursor
                    onClicked: {
                        root.saveRequested(JSON.stringify({
                            id: root.editId,
                            name: root.editName || "Мой сценарий",
                            hotkey: root.editHotkey,
                            enabled: true,
                            actions: root.editActions
                        }))
                        root.editorOpen = false
                    }
                }
            }
        }

        // Trigger row
        Row {
            width: parent.width
            spacing: 12
            Rectangle {
                width: parent.width * 0.52
                height: 44
                radius: 14
                color: Theme.moduleBg
                border.color: Theme.hairline
                border.width: 1
                TextInput {
                    anchors.fill: parent
                    anchors.leftMargin: 14
                    anchors.rightMargin: 14
                    verticalAlignment: TextInput.AlignVCenter
                    color: Theme.textPrimary
                    font.family: Theme.fontFamily
                    font.pixelSize: 13
                    text: root.editName
                    onTextChanged: root.editName = text
                    Text {
                        visible: !parent.text
                        anchors.verticalCenter: parent.verticalCenter
                        text: "Название (напр. Режим игры)"
                        color: Theme.textMuted
                        font.pixelSize: 13
                    }
                }
            }
            Rectangle {
                width: parent.width * 0.48 - 12
                height: 44
                radius: 14
                color: Theme.moduleBg
                border.color: Theme.accentBlue
                border.width: 1
                TextInput {
                    anchors.fill: parent
                    anchors.leftMargin: 14
                    anchors.rightMargin: 14
                    verticalAlignment: TextInput.AlignVCenter
                    color: Theme.accentBlue
                    font.family: Theme.monoFamily
                    font.pixelSize: 13
                    text: root.editHotkey
                    onTextChanged: root.editHotkey = text
                }
            }
        }

        // Quick hotkey preset chips
        Row {
            spacing: 6
            Text { text: "Триггер:"; color: Theme.textMuted; font.pixelSize: 12; anchors.verticalCenter: parent.verticalCenter }
            Repeater {
                model: ["Win+Num1", "Win+Num2", "Win+Num3", "Ctrl+Shift+M", "Alt+F9"]
                Rectangle {
                    height: 24
                    width: prLbl.implicitWidth + 14
                    radius: 12
                    color: root.editHotkey === modelData ? Qt.rgba(0.54, 0.71, 0.97, 0.25) : Theme.moduleBg
                    border.color: root.editHotkey === modelData ? Theme.accentBlue : Theme.hairline
                    border.width: 1
                    Text { id: prLbl; anchors.centerIn: parent; text: modelData; font.family: Theme.monoFamily; font.pixelSize: 11; color: Theme.textPrimary }
                    MouseArea {
                        anchors.fill: parent
                        cursorShape: Qt.PointingHandCursor
                        onClicked: root.editHotkey = modelData
                    }
                }
            }
        }

        // Actions list
        Flickable {
            width: parent.width
            height: parent.height - 196
            contentHeight: actCol.implicitHeight + 10
            clip: true
            Column {
                id: actCol
                width: parent.width
                spacing: 8
                Repeater {
                    model: root.editActions
                    delegate: Rectangle {
                        width: actCol.width
                        height: 52
                        radius: 14
                        color: Theme.moduleBg
                        border.color: Theme.hairline
                        border.width: 1

                        Row {
                            anchors.fill: parent
                            anchors.leftMargin: 14
                            anchors.rightMargin: 10
                            spacing: 10

                            Text {
                                text: (index + 1) + ". " + root.actionTitle(modelData.type)
                                font.family: Theme.fontFamily
                                font.pixelSize: 12
                                font.weight: Font.DemiBold
                                color: Theme.textPrimary
                                anchors.verticalCenter: parent.verticalCenter
                                width: 190
                                elide: Text.ElideRight
                            }

                            // Inline param editor tailored to action type
                            SegmentedControl {
                                visible: modelData.type === "headphones_noise_mode"
                                compact: true
                                currentValue: (modelData.params || {}).mode || "ambient"
                                options: [
                                    { label: "Выкл", value: "off" },
                                    { label: "ANC", value: "anc" },
                                    { label: "Прозр.", value: "ambient" }
                                ]
                                onSelected: function(v) { root.updateActionParam(index, "mode", v) }
                                anchors.verticalCenter: parent.verticalCenter
                            }

                            SegmentedControl {
                                visible: modelData.type === "mic_mute"
                                compact: true
                                currentValue: (modelData.params || {}).state || "mute"
                                options: [
                                    { label: "Выкл", value: "mute" },
                                    { label: "Вкл", value: "unmute" },
                                    { label: "Перекл", value: "toggle" }
                                ]
                                onSelected: function(v) { root.updateActionParam(index, "state", v) }
                                anchors.verticalCenter: parent.verticalCenter
                            }

                            SleekSlider {
                                visible: modelData.type === "master_volume" || modelData.type === "app_volume"
                                width: 160
                                anchors.verticalCenter: parent.verticalCenter
                                from: 0; to: 100
                                value: (modelData.params || {}).volume !== undefined ? modelData.params.volume : 50
                                onValueCommitted: function(v) { root.updateActionParam(index, "volume", v) }
                            }

                            Rectangle {
                                visible: modelData.type === "app_volume" || modelData.type === "notify" || modelData.type === "shell"
                                width: modelData.type === "app_volume" ? 110 : 210
                                height: 30
                                radius: 10
                                color: Qt.rgba(0, 0, 0, 0.25)
                                anchors.verticalCenter: parent.verticalCenter
                                TextInput {
                                    anchors.fill: parent
                                    anchors.leftMargin: 8; anchors.rightMargin: 8
                                    verticalAlignment: TextInput.AlignVCenter
                                    color: Theme.textPrimary
                                    font.pixelSize: 12
                                    text: {
                                        let p = modelData.params || {}
                                        if (modelData.type === "app_volume") return p.app || "discord"
                                        if (modelData.type === "notify") return p.message || ""
                                        return p.command || ""
                                    }
                                    onEditingFinished: {
                                        let key = modelData.type === "app_volume" ? "app" : (modelData.type === "notify" ? "message" : "command")
                                        root.updateActionParam(index, key, text)
                                    }
                                }
                            }

                            Item { width: 1; height: 1; visible: modelData.type === "phone_ring" }

                            Rectangle {
                                width: 26; height: 26; radius: 13
                                anchors.verticalCenter: parent.verticalCenter
                                color: Qt.rgba(1, 1, 1, 0.08)
                                Text { anchors.centerIn: parent; text: "×"; color: Theme.textSecondary; font.pixelSize: 14 }
                                MouseArea {
                                    anchors.fill: parent
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: root.removeAction(index)
                                }
                            }
                        }
                    }
                }
            }
        }

        // Add step bar
        Flow {
            width: parent.width
            spacing: 6
            Repeater {
                model: [
                    { t: "headphones_noise_mode", lbl: "+ Наушники" },
                    { t: "mic_mute", lbl: "+ Микрофон" },
                    { t: "master_volume", lbl: "+ Громкость" },
                    { t: "app_volume", lbl: "+ Приложение" },
                    { t: "phone_ring", lbl: "+ Найти телефон" },
                    { t: "device_dpi", lbl: "+ DPI" },
                    { t: "notify", lbl: "+ Уведомление" }
                ]
                Rectangle {
                    height: 28
                    width: addLbl.implicitWidth + 18
                    radius: 14
                    color: Theme.moduleBg
                    border.color: Theme.hairline
                    border.width: 1
                    Text { id: addLbl; anchors.centerIn: parent; text: modelData.lbl; font.family: Theme.fontFamily; font.pixelSize: 12; color: Theme.accentBlue }
                    MouseArea {
                        anchors.fill: parent
                        cursorShape: Qt.PointingHandCursor
                        onClicked: root.addAction(modelData.t)
                    }
                }
            }
        }
    }
}
