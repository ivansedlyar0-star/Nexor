import QtQuick
import ".."

Item {
    id: root
    property string colorHex: "#8AB4F8"
    property int wheelSize: 132
    signal colorPicked(string hex)
    signal colorLive(string hex)

    implicitWidth: wheelSize + 190
    implicitHeight: wheelSize + 10

    property real hue: 0.58       // 0..1
    property real sat: 0.45       // 0..1
    property real val: 0.97       // 0..1
    property bool _internalSync: false

    Component.onCompleted: syncFromHex(colorHex)
    onColorHexChanged: {
        if (!_internalSync) syncFromHex(colorHex)
    }

    function syncFromHex(hexStr) {
        if (!hexStr) return
        let c = Qt.color(hexStr)
        let r = c.r, g = c.g, b = c.b
        let max = Math.max(r, g, b), min = Math.min(r, g, b)
        let d = max - min
        let h = 0
        if (d !== 0) {
            if (max === r) h = ((g - b) / d + (g < b ? 6 : 0)) / 6
            else if (max === g) h = ((b - r) / d + 2) / 6
            else h = ((r - g) / d + 4) / 6
        }
        let s = max === 0 ? 0 : d / max
        hue = h
        sat = s
        val = max
    }

    function currentColorHex() {
        let c = Qt.hsva(hue, sat, val, 1.0)
        function ch(x) {
            let s = Math.max(0, Math.min(255, Math.round(x * 255))).toString(16).toUpperCase()
            return s.length < 2 ? "0" + s : s
        }
        return "#" + ch(c.r) + ch(c.g) + ch(c.b)
    }

    function updateFromPoint(px, py, commit) {
        let cx = root.wheelSize / 2
        let cy = root.wheelSize / 2
        let maxR = cx - 4
        let dx = px - cx
        let dy = py - cy
        let dist = Math.sqrt(dx * dx + dy * dy)
        let angle = Math.atan2(dy, dx)
        if (angle < 0) angle += Math.PI * 2
        root.hue = angle / (Math.PI * 2)
        root.sat = Math.min(1.0, dist / maxR)
        let hx = currentColorHex()
        _internalSync = true
        root.colorHex = hx
        _internalSync = false
        root.colorLive(hx)
        if (commit) root.colorPicked(hx)
    }

    Row {
        anchors.verticalCenter: parent.verticalCenter
        spacing: 18

        // Interactive HSV Color Wheel
        Item {
            width: root.wheelSize
            height: root.wheelSize

            Image {
                anchors.fill: parent
                source: "image://colorwheel/" + Math.max(10, Math.round(root.val * 100))
                sourceSize.width: Math.max(160, root.wheelSize * 2)
                sourceSize.height: Math.max(160, root.wheelSize * 2)
                smooth: true
                cache: true
            }

            // Crisp outer glass ring
            Rectangle {
                anchors.centerIn: parent
                width: root.wheelSize - 6
                height: width
                radius: width / 2
                color: "transparent"
                border.color: Qt.rgba(1, 1, 1, 0.25)
                border.width: 1
            }

            // Picker indicator thumb
            Rectangle {
                readonly property real maxR: root.wheelSize / 2 - 4
                readonly property real angle: root.hue * Math.PI * 2
                x: root.wheelSize / 2 + Math.cos(angle) * root.sat * maxR - width / 2
                y: root.wheelSize / 2 + Math.sin(angle) * root.sat * maxR - height / 2
                width: 16
                height: 16
                radius: 8
                color: root.currentColorHex()
                border.color: "#FFFFFF"
                border.width: 2.5
            }

            MouseArea {
                anchors.fill: parent
                cursorShape: Qt.CrossCursor
                onPressed: function(mouse) { root.updateFromPoint(mouse.x, mouse.y, false) }
                onPositionChanged: function(mouse) {
                    if (pressed) root.updateFromPoint(mouse.x, mouse.y, false)
                }
                onReleased: function(mouse) { root.updateFromPoint(mouse.x, mouse.y, true) }
            }
        }

        // Right column: preview pill + hex input + brightness slider
        Column {
            width: 168
            anchors.verticalCenter: parent.verticalCenter
            spacing: 12

            Row {
                spacing: 10
                Rectangle {
                    width: 34
                    height: 34
                    radius: 11
                    color: root.currentColorHex()
                    border.color: Qt.rgba(1, 1, 1, 0.45)
                    border.width: 1
                }
                Rectangle {
                    width: 124
                    height: 34
                    radius: 11
                    color: Qt.rgba(0, 0, 0, 0.28)
                    border.color: Theme.hairline
                    border.width: 1
                    TextInput {
                        anchors.fill: parent
                        anchors.leftMargin: 10
                        anchors.rightMargin: 10
                        verticalAlignment: TextInput.AlignVCenter
                        color: Theme.textPrimary
                        font.family: Theme.monoFamily
                        font.pixelSize: 12
                        maximumLength: 7
                        selectByMouse: true
                        text: root.colorHex
                        onAccepted: {
                            let v = text.trim()
                            if (v && v[0] !== "#") v = "#" + v
                            if (/^#[0-9a-fA-F]{6}$/.test(v)) {
                                v = v.toUpperCase()
                                root.syncFromHex(v)
                                _internalSync = true
                                root.colorHex = v
                                _internalSync = false
                                root.colorPicked(v)
                            }
                            focus = false
                        }
                    }
                }
            }

            Column {
                width: parent.width
                spacing: 4
                Item {
                    width: parent.width
                    height: 16
                    Text {
                        anchors.left: parent.left
                        text: "Яркость"
                        font.family: Theme.fontFamily
                        font.pixelSize: 12
                        color: Theme.textSecondary
                    }
                    Text {
                        anchors.right: parent.right
                        text: Math.round(root.val * 100) + "%"
                        font.family: Theme.fontFamily
                        font.pixelSize: 12
                        font.weight: Font.DemiBold
                        color: Theme.textPrimary
                    }
                }
                SleekSlider {
                    width: parent.width
                    from: 10
                    to: 100
                    value: Math.round(root.val * 100)
                    onValueLive: function(v) {
                        root.val = v / 100.0
                        let hx = root.currentColorHex()
                        _internalSync = true
                        root.colorHex = hx
                        _internalSync = false
                        root.colorLive(hx)
                    }
                    onValueCommitted: function(v) {
                        root.val = v / 100.0
                        let hx = root.currentColorHex()
                        _internalSync = true
                        root.colorHex = hx
                        _internalSync = false
                        root.colorPicked(hx)
                    }
                }
            }
        }
    }
}
