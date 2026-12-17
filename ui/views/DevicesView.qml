import QtQuick
import ".."
import "../components"

Item {
    id: root
    property var allDevices: []
    property string layoutMode: "flat"   // "flat" | "revolver_h" | "revolver_v"
    property real scrollSensitivity: 1.0
    property int focusedIndex: 0
    signal deviceSelected(var device)
    signal pinRequested(string deviceId)
    signal openSettingsRequested()

    // Continuous floating-point carousel state for free Rhythia-style glide
    property real scrollPos: 0.0
    property real targetPos: 0.0
    property real bounceOffset: 0
    readonly property bool isRevolver: root.layoutMode === "revolver_h" || root.layoutMode === "revolver_v"

    onLayoutModeChanged: {
        let n = allDevices.length
        let clamped = n > 0 ? Math.max(0, Math.min(n - 1, focusedIndex)) : 0
        scrollPos = clamped
        targetPos = clamped
        bounceOffset = 0
        snapTimer.stop()
    }

    onAllDevicesChanged: {
        let maxIdx = Math.max(0, allDevices.length - 1)
        if (focusedIndex > maxIdx) focusedIndex = maxIdx
        if (targetPos > maxIdx) targetPos = maxIdx
        if (scrollPos > maxIdx) scrollPos = maxIdx
    }

    function triggerBounce(dir) {
        bounceAnim.stop()
        bounceAnim.targetOffset = dir * 24
        bounceAnim.start()
    }

    function moveFocus(delta) {
        let n = allDevices.length
        if (n === 0) return
        if (root.isRevolver) {
            let maxIdx = n - 1
            let base = Math.round(root.targetPos)
            let target = base + delta
            if (target < 0) {
                root.targetPos = -0.28
                snapTimer.restart()
                return
            }
            if (target > maxIdx) {
                root.targetPos = maxIdx + 0.28
                snapTimer.restart()
                return
            }
            snapTimer.stop()
            root.targetPos = target
            root.focusedIndex = target
            return
        }
        let target = focusedIndex + delta
        if (target < 0) {
            triggerBounce(1)
            return
        }
        if (target >= n) {
            triggerBounce(-1)
            return
        }
        focusedIndex = target
        if (root.layoutMode === "flat") {
            flatList.positionViewAtIndex(focusedIndex, ListView.Contain)
        }
    }

    function openFocused() {
        if (allDevices.length > 0 && focusedIndex >= 0 && focusedIndex < allDevices.length) {
            deviceSelected(allDevices[focusedIndex])
        }
    }

    function handleWheelDelta(angleY, angleX, pixelY, pixelX) {
        let n = allDevices.length
        if (n <= 1) return

        let deltaPos = 0
        if (Math.abs(pixelY) > 0 || Math.abs(pixelX) > 0) {
            let step = Math.abs(pixelY) >= Math.abs(pixelX) ? pixelY : pixelX
            deltaPos = -step / 82.0
        } else {
            let step = Math.abs(angleY) >= Math.abs(angleX) ? angleY : angleX
            deltaPos = -step / 104.0
        }

        if (root.isRevolver) {
            let sens = Math.max(0.4, Math.min(3.0, root.scrollSensitivity))
            let scaled = deltaPos * sens
            let maxIdx = n - 1
            let next = root.targetPos + scaled
            // Soft elastic overscroll at both boundaries (never hard-locks mid-scroll)
            if (next < 0) {
                next = Math.max(-0.40, root.targetPos + scaled * (root.targetPos < 0 ? 0.35 : 0.7))
            } else if (next > maxIdx) {
                next = Math.min(maxIdx + 0.40, root.targetPos + scaled * (root.targetPos > maxIdx ? 0.35 : 0.7))
            }
            root.targetPos = next
            snapTimer.restart()
            return
        }

        // Flat row keeps crisp discrete stepping
        if (Math.abs(deltaPos) >= 0.4) {
            moveFocus(deltaPos > 0 ? 1 : -1)
        }
    }

    // Frame-rate-independent exponential glide (stops automatically at 0% idle CPU)
    FrameAnimation {
        running: root.visible && root.isRevolver && Math.abs(root.targetPos - root.scrollPos) > 0.0008
        onTriggered: {
            let dt = Math.min(Math.max(frameTime, 0.001), 0.05)
            let diff = root.targetPos - root.scrollPos
            if (Math.abs(diff) <= 0.001) {
                root.scrollPos = root.targetPos
            } else {
                let alpha = 1.0 - Math.exp(-15.5 * dt)
                root.scrollPos += diff * alpha
            }
            let n = root.allDevices.length
            if (n > 0) {
                let idx = Math.max(0, Math.min(n - 1, Math.round(root.scrollPos)))
                if (idx !== root.focusedIndex) root.focusedIndex = idx
            }
        }
    }

    // Gentle settle onto nearest card only after user pauses scrolling
    Timer {
        id: snapTimer
        interval: 120
        onTriggered: {
            let maxIdx = Math.max(0, root.allDevices.length - 1)
            let snapped = Math.max(0, Math.min(maxIdx, Math.round(root.targetPos)))
            root.targetPos = snapped
            root.focusedIndex = snapped
        }
    }

    SequentialAnimation {
        id: bounceAnim
        property real targetOffset: 0
        NumberAnimation {
            target: root
            property: "bounceOffset"
            to: bounceAnim.targetOffset
            duration: 95
            easing.type: Easing.OutQuad
        }
        NumberAnimation {
            target: root
            property: "bounceOffset"
            to: 0
            duration: 320
            easing.type: Easing.OutBack
            easing.overshoot: 1.4
        }
    }

    // Bulletproof mouse-wheel listener covering the entire card deck
    WheelHandler {
        target: null
        acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad
        onWheel: function(event) {
            root.handleWheelDelta(
                event.angleDelta.y,
                event.angleDelta.x,
                event.pixelDelta.y,
                event.pixelDelta.x
            )
            event.accepted = true
        }
    }

    // ── MODE 1: FLAT CLEAN ROW (bounded, default) ─────────────────────
    Item {
        anchors.fill: parent
        visible: root.layoutMode === "flat" && root.allDevices.length > 0

        ListView {
            id: flatList
            anchors.centerIn: parent
            anchors.horizontalCenterOffset: root.bounceOffset * 0.5
            width: Math.min(parent.width, contentWidth)
            height: 328
            orientation: ListView.Horizontal
            spacing: 22
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            model: root.allDevices

            delegate: Item {
                width: 216
                height: 328
                GlassCard {
                    anchors.centerIn: parent
                    category: modelData.category || "other"
                    title: modelData.name || "Устройство"
                    subtitle: modelData.subtitle || ""
                    batteryPercent: modelData.batteryPercent !== undefined ? modelData.batteryPercent : -1
                    batteryCharging: !!modelData.batteryCharging
                    connected: !!modelData.connected
                    pinned: !!modelData.pinned
                    focused: index === root.focusedIndex
                    scale: index === root.focusedIndex ? 1.03 : 0.99
                    Behavior on scale { SpringAnimation { spring: 4.0; damping: 0.36; mass: 0.45 } }
                    onHovered: {
                        root.focusedIndex = index
                    }
                    onClicked: {
                        root.focusedIndex = index
                        root.deviceSelected(modelData)
                    }
                    onPinToggled: root.pinRequested(modelData.id)
                }
            }
        }
    }

    // ── MODE 2: FREE HORIZONTAL REVOLVER (Rhythia-style continuous glide) ───
    Item {
        id: revH
        anchors.fill: parent
        visible: root.layoutMode === "revolver_h" && root.allDevices.length > 0
        clip: true

        Repeater {
            model: root.allDevices
            delegate: GlassCard {
                readonly property real d: index - root.scrollPos
                readonly property real absD: Math.abs(d)
                readonly property real signD: d < 0 ? -1 : (d > 0 ? 1 : 0)
                visible: absD <= 2.6
                z: 100 - Math.round(absD * 20)

                // Exact continuous zero-overlap spacing (width=210):
                // d=0: scale 0.96, d=±1: scale 0.76 @ ±197 (gap 16px), d=±2: scale 0.56 @ ±350 (gap 14px)
                x: revH.width / 2 - width / 2 + (absD <= 1 ? d * 197 : signD * (197 + (absD - 1) * 153))
                y: revH.height / 2 - height / 2 + absD * absD * 10 - 8
                scale: absD <= 1 ? (0.96 - 0.20 * absD) : Math.max(0.42, 0.76 - 0.20 * (absD - 1))
                opacity: absD <= 1 ? (1.0 - 0.20 * absD)
                                   : (absD <= 2 ? (0.80 - 0.32 * (absD - 1))
                                                : Math.max(0.0, 0.48 * (1.0 - (absD - 2) / 0.55)))

                category: modelData.category || "other"
                title: modelData.name || "Устройство"
                subtitle: modelData.subtitle || ""
                batteryPercent: modelData.batteryPercent !== undefined ? modelData.batteryPercent : -1
                batteryCharging: !!modelData.batteryCharging
                connected: !!modelData.connected
                pinned: !!modelData.pinned
                focused: index === root.focusedIndex

                onClicked: {
                    if (index === root.focusedIndex && Math.abs(index - root.scrollPos) < 0.45) {
                        root.deviceSelected(modelData)
                    } else {
                        snapTimer.stop()
                        root.targetPos = index
                    }
                }
                onPinToggled: root.pinRequested(modelData.id)
            }
        }
    }

    // ── MODE 3: FREE VERTICAL REVOLVER (Rhythia-style continuous glide) ─────
    Item {
        id: revV
        anchors.fill: parent
        visible: root.layoutMode === "revolver_v" && root.allDevices.length > 0
        clip: true

        Repeater {
            model: root.allDevices
            delegate: GlassCard {
                readonly property real d: index - root.scrollPos
                readonly property real absD: Math.abs(d)
                readonly property real signD: d < 0 ? -1 : (d > 0 ? 1 : 0)
                horizontal: true
                visible: absD <= 2.6
                z: 100 - Math.round(absD * 20)

                // Exact continuous zero-overlap spacing (height=120):
                // d=0: scale 0.96, d=±1: scale 0.76 @ ±116 (gap 13px), d=±2: scale 0.56 @ ±206 (gap 11px)
                x: revV.width / 2 - width / 2
                y: revV.height / 2 - height / 2 + (absD <= 1 ? d * 116 : signD * (116 + (absD - 1) * 90)) - 6
                scale: absD <= 1 ? (0.96 - 0.20 * absD) : Math.max(0.42, 0.76 - 0.20 * (absD - 1))
                opacity: absD <= 1 ? (1.0 - 0.24 * absD)
                                   : (absD <= 2 ? (0.76 - 0.32 * (absD - 1))
                                                : Math.max(0.0, 0.44 * (1.0 - (absD - 2) / 0.55)))

                category: modelData.category || "other"
                title: modelData.name || "Устройство"
                subtitle: modelData.subtitle || ""
                batteryPercent: modelData.batteryPercent !== undefined ? modelData.batteryPercent : -1
                batteryCharging: !!modelData.batteryCharging
                connected: !!modelData.connected
                pinned: !!modelData.pinned
                focused: index === root.focusedIndex

                onClicked: {
                    if (index === root.focusedIndex && Math.abs(index - root.scrollPos) < 0.45) {
                        root.deviceSelected(modelData)
                    } else {
                        snapTimer.stop()
                        root.targetPos = index
                    }
                }
                onPinToggled: root.pinRequested(modelData.id)
            }
        }
    }

    // ── MINIMALIST BOUNDARY PROGRESS DOTS ─────────────────────────────
    Row {
        visible: root.allDevices.length > 1 && root.layoutMode !== "revolver_v"
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        anchors.bottomMargin: 8
        spacing: 7

        Repeater {
            model: root.allDevices.length
            Rectangle {
                readonly property bool active: index === root.focusedIndex
                width: active ? 22 : 7
                height: 7
                radius: 3.5
                color: active ? Theme.accentBlue : Qt.rgba(1, 1, 1, 0.24)
                Behavior on width { SpringAnimation { spring: 4.4; damping: 0.36; mass: 0.38 } }
                Behavior on color { ColorAnimation { duration: 180 } }

                MouseArea {
                    anchors.fill: parent
                    anchors.margins: -4
                    cursorShape: Qt.PointingHandCursor
                    onClicked: root.moveFocus(index - root.focusedIndex)
                }
            }
        }
    }

    Column {
        visible: root.allDevices.length > 1 && root.layoutMode === "revolver_v"
        anchors.right: parent.right
        anchors.rightMargin: 12
        anchors.verticalCenter: parent.verticalCenter
        spacing: 7

        Repeater {
            model: root.allDevices.length
            Rectangle {
                readonly property bool active: index === root.focusedIndex
                width: 7
                height: active ? 22 : 7
                radius: 3.5
                color: active ? Theme.accentBlue : Qt.rgba(1, 1, 1, 0.24)
                Behavior on height { SpringAnimation { spring: 4.4; damping: 0.36; mass: 0.38 } }
                Behavior on color { ColorAnimation { duration: 180 } }

                MouseArea {
                    anchors.fill: parent
                    anchors.margins: -4
                    cursorShape: Qt.PointingHandCursor
                    onClicked: root.moveFocus(index - root.focusedIndex)
                }
            }
        }
    }

    // ── EMPTY STATE ───────────────────────────────────────────────────
    Column {
        anchors.centerIn: parent
        visible: root.allDevices.length === 0
        spacing: 14

        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            text: "Устройства не найдены"
            font.family: Theme.fontFamily
            font.pixelSize: 18
            font.weight: Font.DemiBold
            color: Theme.textPrimary
        }
        Rectangle {
            anchors.horizontalCenter: parent.horizontalCenter
            width: 240; height: 40; radius: 20
            color: addMa.containsMouse ? "#FFFFFF" : Theme.pillActive
            Text {
                anchors.centerIn: parent
                text: "Подключить новое устройство"
                font.family: Theme.fontFamily; font.pixelSize: 13; font.weight: Font.DemiBold
                color: Theme.textInverse
            }
            MouseArea {
                id: addMa; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                onClicked: root.openSettingsRequested()
            }
        }
    }
}
