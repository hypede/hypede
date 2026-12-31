import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Dialogs
import QtQuick.Effects
import HypeSettings

// Фото и имя
Item {
    id: block
    readonly property bool available: Account.available
    readonly property var pictures: Account.builtins()

    width: parent ? parent.width : 0
    implicitHeight: column.implicitHeight + 32
    height: implicitHeight

    // Круглая картинка
    component Avatar: Item {
        id: avatar
        property string source: ""
        property bool cached: true
        Rectangle {
            id: mask
            anchors.fill: parent
            radius: width / 2
            visible: false
            layer.enabled: true
        }
        Rectangle {
            anchors.fill: parent
            radius: width / 2
            color: Theme.tonal
            visible: image.status !== Image.Ready
            SymbolIcon {
                anchors.centerIn: parent
                width: parent.width * 0.5
                height: width
                source: "avatar-default-symbolic"
                tint: Theme.tonalText
            }
        }
        Image {
            id: image
            anchors.fill: parent
            source: avatar.source
            sourceSize.width: avatar.width * 2
            sourceSize.height: avatar.height * 2
            fillMode: Image.PreserveAspectCrop
            asynchronous: true
            cache: avatar.cached
            visible: status === Image.Ready
            layer.enabled: true
            layer.effect: MultiEffect {
                maskEnabled: true
                maskSource: mask
            }
        }
    }

    Column {
        id: column
        x: 16
        y: 16
        width: parent.width - 32
        spacing: 20

        Row {
            spacing: 20
            Avatar {
                width: 96
                height: 96
                source: Account.picture
                cached: false
            }
            Column {
                anchors.verticalCenter: parent.verticalCenter
                spacing: 6
                QQC2.TextField {
                    id: nameField
                    width: Math.min(300, column.width - 116)
                    height: 40
                    text: Account.realName
                    placeholderText: Account.login
                    placeholderTextColor: Theme.subtext
                    color: Theme.text
                    font.pixelSize: 18
                    leftPadding: 14
                    rightPadding: 14
                    selectByMouse: true
                    Accessible.name: qsTr("Your name")
                    background: Rectangle {
                        radius: 20
                        color: nameField.activeFocus ? Theme.field
                             : nameField.hovered ? Theme.fieldHover : "transparent"
                        border.width: nameField.activeFocus ? 2 : 0
                        border.color: Theme.accent
                    }
                    onEditingFinished: Account.setRealName(text)
                }
                // Логин — под именем
                Text {
                    visible: Account.realName !== "" && Account.realName !== Account.login
                    leftPadding: 14
                    text: Account.login
                    color: Theme.subtext
                    font.pixelSize: 13
                }
            }
        }

        // Ряды одной длины
        Grid {
            id: grid
            readonly property int count: block.pictures.length + 1
            width: parent.width
            columns: Math.ceil(count / Math.ceil(count / Math.max(1, Math.floor((width + 6) / 66))))
            columnSpacing: (width - columns * 60) / Math.max(1, columns - 1)
            rowSpacing: 12

            // «Своё фото…»
            Item {
                width: 60
                height: 60
                Rectangle {
                    anchors.fill: parent
                    radius: width / 2
                    color: addMouse.containsMouse || drop.containsDrag ? Theme.hover : "transparent"
                    border.width: 2
                    border.color: drop.containsDrag ? Theme.accent : Theme.divider
                    Behavior on color { ColorAnimation { duration: Theme.fast } }
                }
                SymbolIcon {
                    anchors.centerIn: parent
                    source: "list-add-symbolic"
                    tint: Theme.text
                }
                MouseArea {
                    id: addMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    Accessible.role: Accessible.Button
                    Accessible.name: qsTr("Choose your own picture")
                    onClicked: fileDialog.open()
                }
                QQC2.ToolTip.visible: addMouse.containsMouse
                QQC2.ToolTip.delay: 500
                QQC2.ToolTip.text: qsTr("Your picture…")
            }

            Repeater {
                model: block.pictures
                delegate: Item {
                    id: tile
                    required property string modelData
                    readonly property bool selected: Account.choice === modelData
                    width: 60
                    height: 60
                    Avatar {
                        anchors.fill: parent
                        anchors.margins: tile.selected ? 5 : 0
                        source: "file://" + tile.modelData
                        Behavior on anchors.margins { NumberAnimation { duration: Theme.fast } }
                    }
                    Rectangle {
                        anchors.fill: parent
                        radius: width / 2
                        color: "transparent"
                        border.width: tile.selected ? 3 : (tileMouse.containsMouse ? 2 : 0)
                        border.color: tile.selected ? Theme.accent : Theme.divider
                    }
                    MouseArea {
                        id: tileMouse
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        Accessible.role: Accessible.Button
                        Accessible.name: qsTr("Use this picture")
                        onClicked: Account.setPicture("file://" + tile.modelData)
                    }
                }
            }
        }

        Text {
            visible: Account.error !== ""
            width: parent.width
            text: Account.error
            color: Theme.danger
            font.pixelSize: 13
            wrapMode: Text.Wrap
        }
    }

    DropArea {
        id: drop
        anchors.fill: parent
        keys: ["text/uri-list"]
        onDropped: event => {
            if (event.hasUrls && event.urls.length) {
                Account.setPicture(event.urls[0])
                event.acceptProposedAction()
            }
        }
    }

    FileDialog {
        id: fileDialog
        title: qsTr("Your picture")
        nameFilters: [qsTr("Pictures (*.png *.jpg *.jpeg *.webp *.svg)")]
        onAccepted: Account.setPicture(selectedFile)
    }
}
