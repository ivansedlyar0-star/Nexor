import QtQuick
import QtQuick.Controls.Basic
import ".."

Item {
    id: root
    property int from: 0
    property int to: 100
    property int stepSize: 1
    property int value: 50
    property string suffix: "%"
    property bool editable: false
    property color fillColor: "#E8ECF4"
    property color trackColor: Qt.rgba(1, 1, 1, 0.16)
    signal valueCommitted(int val)
    signal valueLive(int val)

    implicitWidth: 260
    implicitHeight: editable ? 70 : 34

    onValueChanged: {
        if (!slider.pressed && Math.round(slider.value) !== root.value) {
            slider.value = root.value
        }
    }

    Column {
        anchors.verticalCenter: parent.verticalCenter
        width: parent.width
        spacing: root.editable ? 10 : 0

        Slider {
            id: slider
            width: parent.width
            height: 24
            from: root.from
            to: root.to
            stepSize: root.stepSize
            Component.onCompleted: value = root.value

            onMoved: {
                let v = Math.round(value)
                root.valueLive(v)
            }
            onPressedChanged: {
                if (!pressed) {
                    root.valueCommitted(Math.round(value))
                }
            }

            background: Rectangle {
                x: slider.leftPadding
                y: slider.topPadding + slider.availableHeight / 2 - height / 2
                implicitWidth: 200
                implicitHeight: 10
                width: slider.availableWidth
                height: 10
                radius: 5
                color: root.trackColor

                Rectangle {
                    width: slider.visualPosition * parent.width
                    height: parent.height
                    radius: 5
                    color: root.fillColor
                }
            }

            handle: Rectangle {
                x: slider.leftPadding + slider.visualPosition * (slider.availableWidth - width)
                y: slider.topPadding + slider.availableHeight / 2 - height / 2
                implicitWidth: 22
                implicitHeight: 22
                radius: 11
                color: "#FFFFFF"
                border.color: Qt.rgba(0, 0, 0, 0.18)
                border.width: 1
                scale: slider.pressed ? 1.15 : (slider.hovered ? 1.08 : 1.0)
                Behavior on scale { NumberAnimation { duration: 100 } }
            }
        }

        // Optional numeric editable readout (echoing "1400" under DPI slider in screenshot 2)
        Row {
            visible: root.editable
            anchors.horizontalCenter: parent.horizontalCenter
            spacing: 4

            TextInput {
                id: numInput
                text: Math.round(slider.value).toString()
                color: Theme.textPrimary
                font.family: Theme.fontFamily
                font.pixelSize: 16
                font.weight: Font.Bold
                horizontalAlignment: Text.AlignHCenter
                validator: IntValidator { bottom: root.from; top: root.to }
                selectByMouse: true
                width: 72
                onAccepted: {
                    let v = parseInt(text)
                    if (!isNaN(v)) {
                        v = Math.max(root.from, Math.min(root.to, v))
                        slider.value = v
                        root.valueCommitted(v)
                    }
                    focus = false
                }
                Rectangle {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.bottom: parent.bottom
                    anchors.bottomMargin: -2
                    height: 1.5
                    color: numInput.activeFocus ? Theme.accentBlue : Qt.rgba(1, 1, 1, 0.35)
                }
            }
            Text {
                visible: root.suffix !== ""
                text: root.suffix
                color: Theme.textSecondary
                font.family: Theme.fontFamily
                font.pixelSize: 13
                anchors.verticalCenter: parent.verticalCenter
            }
        }
    }
}
