import QtQuick
import QtQuick.Window
import "."
import "components"
import "views"

Window {
    id: win
    width: 880
    height: 556
    visible: true
    title: "Nexor"
    color: "transparent"
    flags: Qt.Window | Qt.FramelessWindowHint

    // Current navigation state: "devices" | "detail" | "mixer" | "scenarios" | "settings"
    property string activeView: "devices"
    property string activeDeviceId: ""

    readonly property var currentDevice: {
        let list = hubCtrl.devices
        for (let i = 0; i < list.length; i++) {
            if (list[i].id === win.activeDeviceId) return list[i]
        }
        return ({})
    }

    function syncTheme() {
        Theme.applyTokens(
            hubCtrl.themeTokens,
            hubCtrl.configMap.corner_style || "soft",
            hubCtrl.configMap.card_sheen !== false
        )
    }

    Component.onCompleted: syncTheme()

    Connections {
        target: hubCtrl
        function onThemeChanged() { win.syncTheme() }
        function onConfigChanged() { win.syncTheme() }
        function onToastRequested(msg, isErr) { toast.show(msg, isErr) }
    }

    // Translucent Liquid Glass shell
    Rectangle {
        id: shell
        anchors.fill: parent
        radius: Theme.radiusWindow
        color: {
            let base = Qt.color(Theme.windowTint)
            let op = hubCtrl.configMap.glass_opacity !== undefined ? hubCtrl.configMap.glass_opacity : 0.62
            if (Theme.styleName === "liquid_glass") op = Math.min(op, 0.56)
            return Qt.rgba(base.r, base.g, base.b, op)
        }
        border.color: "transparent"
        border.width: 0
        clip: true
        focus: true

        Behavior on radius { NumberAnimation { duration: 180 } }
        Behavior on color { ColorAnimation { duration: 220 } }

        // Crisp optical Fresnel glass bezel (zero cursor-following blob!)
        LiquidBackdrop {
            anchors.fill: parent
            cornerRadius: shell.radius
            active: Theme.showSheen
        }

        // Keyboard navigation & in-app scenario hotkeys
        Keys.onPressed: function(event) {
            if (hubCtrl.firstRun) return

            let parts = []
            if (event.modifiers & Qt.MetaModifier) parts.push("Win")
            if (event.modifiers & Qt.ControlModifier) parts.push("Ctrl")
            if (event.modifiers & Qt.AltModifier) parts.push("Alt")
            if (event.modifiers & Qt.ShiftModifier) parts.push("Shift")
            if (parts.length > 0) {
                let k = ""
                if (event.key >= Qt.Key_0 && event.key <= Qt.Key_9) {
                    k = (event.modifiers & Qt.KeypadModifier)
                        ? ("Num" + (event.key - Qt.Key_0))
                        : String(event.key - Qt.Key_0)
                } else if (event.key >= Qt.Key_A && event.key <= Qt.Key_Z) {
                    k = String.fromCharCode(event.key)
                } else if (event.key >= Qt.Key_F1 && event.key <= Qt.Key_F12) {
                    k = "F" + (event.key - Qt.Key_F1 + 1)
                }
                if (k !== "") {
                    hubCtrl.handleInAppHotkey(parts.join("+") + "+" + k)
                }
            }

            if (event.key === Qt.Key_Escape) {
                if (win.activeView === "detail" || win.activeView === "settings") {
                    win.activeView = "devices"
                } else {
                    win.close()
                }
            } else if (win.activeView === "devices") {
                if (event.key === Qt.Key_Left || event.key === Qt.Key_Up) devicesView.moveFocus(-1)
                else if (event.key === Qt.Key_Right || event.key === Qt.Key_Down) devicesView.moveFocus(1)
                else if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter) devicesView.openFocused()
            }
        }

        // ── DRAGGABLE HEADER BAR ──────────────────────────────────────
        Item {
            id: topBar
            visible: !hubCtrl.firstRun
            anchors.top: parent.top
            anchors.left: parent.left
            anchors.right: parent.right
            height: 62

            MouseArea {
                anchors.fill: parent
                onPressed: win.startSystemMove()
            }

            // Crisp Lucide Settings icon pill
            Rectangle {
                anchors.left: parent.left
                anchors.leftMargin: 22
                anchors.verticalCenter: parent.verticalCenter
                width: 44
                height: 36
                radius: Theme.radiusPill
                visible: win.activeView !== "settings" && win.activeView !== "detail"
                color: gearMa.containsMouse ? Qt.rgba(1, 1, 1, 0.22) : Qt.rgba(1, 1, 1, 0.12)
                border.color: Theme.hairline
                border.width: 1

                Icon {
                    anchors.centerIn: parent
                    name: "settings"
                    width: 18; height: 18
                    color: Theme.textPrimary
                    strokeWidth: 1.8
                }
                MouseArea {
                    id: gearMa
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: win.activeView = "settings"
                }
            }

            // Center nav pill
            SegmentedControl {
                anchors.centerIn: parent
                compact: true
                visible: win.activeView !== "detail" && win.activeView !== "settings"
                currentValue: win.activeView
                options: [
                    { label: "Устройства", value: "devices" },
                    { label: "Микшер", value: "mixer" },
                    { label: "Сценарии", value: "scenarios" }
                ]
                onSelected: function(v) { win.activeView = v }
            }

            // Lucide right window controls
            Row {
                anchors.right: parent.right
                anchors.rightMargin: 20
                anchors.verticalCenter: parent.verticalCenter
                spacing: 6

                Rectangle {
                    width: 30; height: 30; radius: 15
                    color: refMa.containsMouse ? Qt.rgba(1, 1, 1, 0.16) : "transparent"
                    Icon { anchors.centerIn: parent; name: "refresh-cw"; width: 15; height: 15; color: Theme.textSecondary }
                    MouseArea {
                        id: refMa
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: {
                            hubCtrl.runDiscovery(false)
                            hubCtrl.refreshAudio()
                        }
                    }
                }
                Rectangle {
                    width: 30; height: 30; radius: 15
                    color: minMa.containsMouse ? Qt.rgba(1, 1, 1, 0.16) : "transparent"
                    Icon { anchors.centerIn: parent; name: "minus"; width: 16; height: 16; color: Theme.textSecondary }
                    MouseArea {
                        id: minMa
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: win.showMinimized()
                    }
                }
                Rectangle {
                    width: 30; height: 30; radius: 15
                    color: clsMa.containsMouse ? Qt.rgba(0.95, 0.47, 0.47, 0.34) : "transparent"
                    Icon { anchors.centerIn: parent; name: "x"; width: 16; height: 16; color: Theme.textSecondary }
                    MouseArea {
                        id: clsMa
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: win.close()
                    }
                }
            }
        }

        // ── CONTENT STAGE ─────────────────────────────────────────────
        Item {
            id: stage
            visible: !hubCtrl.firstRun
            anchors.top: topBar.bottom
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            anchors.leftMargin: 28
            anchors.rightMargin: 28
            anchors.bottomMargin: 22

            DevicesView {
                id: devicesView
                anchors.fill: parent
                visible: win.activeView === "devices"
                opacity: visible ? 1.0 : 0.0
                Behavior on opacity { NumberAnimation { duration: 160 } }
                allDevices: hubCtrl.devices
                layoutMode: hubCtrl.configMap.layout_mode || "flat"
                scrollSensitivity: hubCtrl.configMap.revolver_sensitivity !== undefined ? hubCtrl.configMap.revolver_sensitivity : 1.0
                onDeviceSelected: function(dev) {
                    win.activeDeviceId = dev.id
                    win.activeView = "detail"
                }
                onPinRequested: function(id) { hubCtrl.togglePinDevice(id) }
                onOpenSettingsRequested: win.activeView = "settings"
            }

            DeviceDetailView {
                id: detailView
                anchors.fill: parent
                visible: win.activeView === "detail"
                opacity: visible ? 1.0 : 0.0
                Behavior on opacity { NumberAnimation { duration: 160 } }
                device: win.currentDevice
                micMuted: hubCtrl.micMuted
                onBackRequested: win.activeView = "devices"
                onCommandRequested: function(id, cmd, params) {
                    hubCtrl.executeDeviceCommand(id, cmd, params)
                }
                onShareFileRequested: function(id) { hubCtrl.pickFileAndShare(id) }
                onToggleMicRequested: hubCtrl.toggleMicMute()
            }

            MixerView {
                id: mixerView
                anchors.fill: parent
                visible: win.activeView === "mixer"
                opacity: visible ? 1.0 : 0.0
                Behavior on opacity { NumberAnimation { duration: 160 } }
                streams: hubCtrl.audioStreams
                outputs: hubCtrl.audioOutputs
                masterVolume: hubCtrl.masterVolume
                masterMuted: hubCtrl.masterMuted
                micMuted: hubCtrl.micMuted
                onMasterVolumeChangedReq: function(v) { hubCtrl.setMasterVolume(v) }
                onMasterMuteToggled: function(m) { hubCtrl.setMasterMute(m) }
                onMicMuteToggled: hubCtrl.toggleMicMute()
                onStreamVolumeChangedReq: function(ids, v) { hubCtrl.setStreamVolume(ids, v) }
                onStreamMuteToggled: function(ids, m) { hubCtrl.setStreamMute(ids, m) }
                onDefaultSinkRequested: function(sid) { hubCtrl.setDefaultSink(sid) }
                onRefreshRequested: hubCtrl.refreshAudio()
            }

            ScenariosView {
                id: scenariosView
                anchors.fill: parent
                visible: win.activeView === "scenarios"
                opacity: visible ? 1.0 : 0.0
                Behavior on opacity { NumberAnimation { duration: 160 } }
                scenarios: hubCtrl.scenarios
                logs: hubCtrl.scenarioLogs
                hotkeyMode: hubCtrl.hotkeyMode
                hyprlandSnippet: hubCtrl.hyprlandSnippet
                onRunRequested: function(id) { hubCtrl.runScenario(id) }
                onToggleRequested: function(id, en) { hubCtrl.toggleScenarioEnabled(id, en) }
                onDeleteRequested: function(id) { hubCtrl.deleteScenario(id) }
                onSaveRequested: function(j) { hubCtrl.saveScenario(j) }
                onCopySnippetRequested: function(txt) { hubCtrl.copyToClipboard(txt) }
            }

            SettingsView {
                id: settingsView
                anchors.fill: parent
                visible: win.activeView === "settings"
                opacity: visible ? 1.0 : 0.0
                Behavior on opacity { NumberAnimation { duration: 160 } }
                configMap: hubCtrl.configMap
                platformInfo: hubCtrl.platformInfo
                nearbyDevices: hubCtrl.nearbyDevices
                scanningNearby: hubCtrl.scanningNearby
                discovering: hubCtrl.discovering
                companionRunning: hubCtrl.companionRunning
                companionUrl: hubCtrl.companionUrl
                onBackRequested: win.activeView = "devices"
                onScanAllRequested: hubCtrl.runDiscovery(false)
                onScanNearbyRequested: hubCtrl.scanNearbyBluetooth()
                onPairDeviceRequested: function(mac) { hubCtrl.pairBluetoothDevice(mac) }
                onConfigChangedReq: function(k, v) { hubCtrl.updateConfig(k, v) }
                onCompanionToggled: function(en) { hubCtrl.toggleCompanionServer(en) }
                onOpenSharedFolderRequested: hubCtrl.openSharedFolder()
                onCopyUrlRequested: function(u) { hubCtrl.copyToClipboard(u) }
                onResetRegistryRequested: hubCtrl.resetRegistry()
            }
        }

        // First-run auto-discovery onboarding overlay
        OnboardingOverlay {
            anchors.fill: parent
            visible: hubCtrl.firstRun
            discovering: hubCtrl.discovering
            progress: hubCtrl.discoveryProgress
            statusText: hubCtrl.discoveryStatus
            devices: hubCtrl.devices
            onFinishRequested: hubCtrl.finishOnboarding()
        }

        // Floating toast feedback
        ToastBanner {
            id: toast
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.bottom: parent.bottom
            anchors.bottomMargin: 16
        }
    }
}
