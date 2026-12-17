import QtQuick
import QtQuick.Controls.Basic
import ".."
import "../components"

Item {
    id: root
    property var streams: []
    property var outputs: []
    property int masterVolume: 75
    property bool masterMuted: false
    property bool micMuted: false

    signal masterVolumeChangedReq(int volume)
    signal masterMuteToggled(bool muted)
    signal micMuteToggled()
    signal streamVolumeChangedReq(var streamIds, int volume)
    signal streamMuteToggled(var streamIds, bool muted)
    signal defaultSinkRequested(string sinkId)
    signal refreshRequested()

    readonly property var badgeColors: ["#8AB4F8", "#6BD99A", "#C58AF9", "#F5C46B", "#F27979", "#78DCE8"]

    Column {
        anchors.fill: parent
        spacing: 14

        // Master bar + Mic mute pill
        Rectangle {
            width: parent.width
            height: 82
            radius: Theme.radiusModule
            color: Theme.moduleBg
            border.color: Theme.hairline
            border.width: 1

            Row {
                anchors.fill: parent
                anchors.leftMargin: 18
                anchors.rightMargin: 18
                spacing: 16

                // Master mute button (monochrome minimal speaker)
                Rectangle {
                    width: 42
                    height: 42
                    radius: 14
                    anchors.verticalCenter: parent.verticalCenter
                    color: root.masterMuted ? Qt.rgba(0.95, 0.47, 0.47, 0.25) : Qt.rgba(1, 1, 1, 0.12)
                    border.color: root.masterMuted ? Theme.statusRed : Theme.hairline
                    border.width: 1
                    Icon {
                        anchors.centerIn: parent
                        name: root.masterMuted ? "volume-x" : "volume-2"
                        width: 20; height: 20
                        color: root.masterMuted ? Theme.statusRed : Theme.textPrimary
                    }
                    MouseArea {
                        anchors.fill: parent
                        cursorShape: Qt.PointingHandCursor
                        onClicked: root.masterMuteToggled(!root.masterMuted)
                    }
                }

                Column {
                    width: parent.width - 210
                    anchors.verticalCenter: parent.verticalCenter
                    spacing: 4

                    Item {
                        width: parent.width
                        height: 20
                        Text {
                            anchors.left: parent.left
                            anchors.verticalCenter: parent.verticalCenter
                            text: "Общая громкость"
                            font.family: Theme.fontFamily
                            font.pixelSize: 14
                            font.weight: Font.DemiBold
                            color: Theme.textPrimary
                        }
                        Text {
                            anchors.right: parent.right
                            anchors.verticalCenter: parent.verticalCenter
                            text: root.masterVolume + "%"
                            font.family: Theme.fontFamily
                            font.pixelSize: 13
                            font.weight: Font.Bold
                            color: Theme.textSecondary
                        }
                    }

                    SleekSlider {
                        width: parent.width
                        from: 0
                        to: 100
                        value: root.masterVolume
                        onValueCommitted: function(v) { root.masterVolumeChangedReq(v) }
                    }
                }

                // Quick mic mute pill
                Rectangle {
                    width: 120
                    height: 40
                    radius: 20
                    anchors.verticalCenter: parent.verticalCenter
                    color: root.micMuted ? Qt.rgba(0.95, 0.47, 0.47, 0.26) : Qt.rgba(1, 1, 1, 0.12)
                    border.color: root.micMuted ? Theme.statusRed : Theme.hairline
                    border.width: 1
                    Text {
                        anchors.centerIn: parent
                        text: root.micMuted ? "Мик. выкл" : "Мик. вкл"
                        font.family: Theme.fontFamily
                        font.pixelSize: 12
                        font.weight: Font.DemiBold
                        color: root.micMuted ? Theme.statusRed : Theme.textPrimary
                    }
                    MouseArea {
                        anchors.fill: parent
                        cursorShape: Qt.PointingHandCursor
                        onClicked: root.micMuteToggled()
                    }
                }
            }
        }

        // Quick output sink switcher
        Flow {
            visible: root.outputs.length > 1
            width: parent.width
            spacing: 8

            Repeater {
                model: root.outputs
                Rectangle {
                    height: 30
                    width: Math.min(280, sinkLbl.implicitWidth + 24)
                    radius: 15
                    color: modelData.is_default ? Theme.pillActive : Theme.moduleBg
                    border.color: modelData.is_default ? "transparent" : Theme.hairline
                    border.width: 1
                    Text {
                        id: sinkLbl
                        anchors.centerIn: parent
                        text: modelData.description || modelData.name
                        elide: Text.ElideRight
                        width: Math.min(implicitWidth, 250)
                        font.family: Theme.fontFamily
                        font.pixelSize: 12
                        font.weight: modelData.is_default ? Font.DemiBold : Font.Medium
                        color: modelData.is_default ? Theme.textInverse : Theme.textSecondary
                    }
                    MouseArea {
                        anchors.fill: parent
                        cursorShape: Qt.PointingHandCursor
                        onClicked: root.defaultSinkRequested(modelData.id)
                    }
                }
            }
        }

        // Section header
        Row {
            width: parent.width
            Text {
                text: "Приложения"
                font.family: Theme.fontFamily
                font.pixelSize: 13
                font.weight: Font.DemiBold
                color: Theme.textSecondary
                width: parent.width - 76
            }
            Text {
                text: "Обновить"
                font.family: Theme.fontFamily
                font.pixelSize: 12
                font.weight: Font.Medium
                color: Theme.accentBlue
                MouseArea {
                    anchors.fill: parent
                    cursorShape: Qt.PointingHandCursor
                    onClicked: root.refreshRequested()
                }
            }
        }

        // Per-app streams
        Flickable {
            width: parent.width
            height: parent.height - (root.outputs.length > 1 ? 174 : 132)
            contentHeight: streamsCol.implicitHeight + 10
            clip: true
            boundsBehavior: Flickable.StopAtBounds

            Column {
                id: streamsCol
                width: parent.width
                spacing: 9

                Repeater {
                    model: root.streams
                    delegate: Rectangle {
                        width: streamsCol.width
                        height: 62
                        radius: 18
                        color: Theme.moduleBg
                        border.color: Theme.hairline
                        border.width: 1
                        opacity: modelData.muted ? 0.62 : 1.0

                        Row {
                            anchors.fill: parent
                            anchors.leftMargin: 14
                            anchors.rightMargin: 16
                            spacing: 14

                            // App initial avatar
                            Rectangle {
                                width: 36
                                height: 36
                                radius: 12
                                anchors.verticalCenter: parent.verticalCenter
                                color: Qt.rgba(root.badgeColors[index % root.badgeColors.length].r,
                                               root.badgeColors[index % root.badgeColors.length].g,
                                               root.badgeColors[index % root.badgeColors.length].b, 0.22)
                                Text {
                                    anchors.centerIn: parent
                                    text: (modelData.app_name || "?").substring(0, 1).toUpperCase()
                                    font.family: Theme.fontFamily
                                    font.pixelSize: 15
                                    font.weight: Font.Bold
                                    color: root.badgeColors[index % root.badgeColors.length]
                                }
                            }

                            Column {
                                width: 170
                                anchors.verticalCenter: parent.verticalCenter
                                spacing: 1
                                Text {
                                    width: parent.width
                                    elide: Text.ElideRight
                                    text: modelData.app_name || "Приложение"
                                    font.family: Theme.fontFamily
                                    font.pixelSize: 13
                                    font.weight: Font.DemiBold
                                    color: Theme.textPrimary
                                }
                                Text {
                                    width: parent.width
                                    elide: Text.ElideRight
                                    text: modelData.binary || modelData.media_name || "Аудиопоток"
                                    font.family: Theme.fontFamily
                                    font.pixelSize: 11
                                    color: Theme.textMuted
                                }
                            }

                            SleekSlider {
                                width: parent.width - 332
                                anchors.verticalCenter: parent.verticalCenter
                                from: 0
                                to: 150
                                value: modelData.volume !== undefined ? modelData.volume : 100
                                onValueCommitted: function(v) {
                                    root.streamVolumeChangedReq(modelData.stream_ids, v)
                                }
                            }

                            Text {
                                width: 42
                                horizontalAlignment: Text.AlignRight
                                anchors.verticalCenter: parent.verticalCenter
                                text: (modelData.volume !== undefined ? modelData.volume : 100) + "%"
                                font.family: Theme.fontFamily
                                font.pixelSize: 12
                                font.weight: Font.Bold
                                color: Theme.textSecondary
                            }

                            Rectangle {
                                width: 32
                                height: 32
                                radius: 10
                                anchors.verticalCenter: parent.verticalCenter
                                color: modelData.muted ? Qt.rgba(0.95, 0.47, 0.47, 0.28) : Qt.rgba(1, 1, 1, 0.08)
                                Text {
                                    anchors.centerIn: parent
                                    text: modelData.muted ? "×" : "♪"
                                    font.family: Theme.fontFamily
                                    font.pixelSize: modelData.muted ? 17 : 14
                                    font.weight: Font.Bold
                                    color: modelData.muted ? Theme.statusRed : Theme.textSecondary
                                }
                                MouseArea {
                                    anchors.fill: parent
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: root.streamMuteToggled(modelData.stream_ids, !modelData.muted)
                                }
                            }
                        }
                    }
                }

                Rectangle {
                    visible: root.streams.length === 0
                    width: streamsCol.width
                    height: 92
                    radius: 18
                    color: Qt.rgba(0, 0, 0, 0.14)
                    border.color: Theme.hairline
                    border.width: 1
                    Text {
                        anchors.centerIn: parent
                        text: "Сейчас нет активных аудиопотоков (запустите игру, Discord или музыку)"
                        font.family: Theme.fontFamily
                        font.pixelSize: 13
                        color: Theme.textMuted
                    }
                }
            }
        }
    }
}
