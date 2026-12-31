import QtQuick

// Пункт левого меню
Item {
    id: item
    property string title
    property string subtitle
    property string iconName
    property bool selected: false
    signal clicked()

    implicitHeight: Math.max(subtitle ? 56 : 48, labels.implicitHeight + 16)
    activeFocusOnTab: true

    Rectangle {
        anchors.fill: parent
        anchors.leftMargin: 16
        anchors.rightMargin: 12
        radius: 16
        color: !item.selected && mouse.containsMouse ? Theme.hover : "transparent"
        Behavior on color { ColorAnimation { duration: Theme.fast } }
        border.width: item.activeFocus ? 2 : 0
        border.color: Theme.accent
    }
    SymbolIcon {
        id: icon
        source: item.iconName
        tint: item.selected ? Theme.accentText : Theme.accent
        width: 20; height: 20
        anchors.left: parent.left
        anchors.leftMargin: 32
        anchors.verticalCenter: parent.verticalCenter
    }
    Column {
        id: labels
        anchors.left: icon.right
        anchors.leftMargin: 16
        anchors.right: parent.right
        anchors.rightMargin: 20
        anchors.verticalCenter: parent.verticalCenter
        spacing: 1
        Text {
            width: parent.width
            text: item.title
            color: item.selected ? Theme.accentText : Theme.text
            font.pixelSize: 14
            font.weight: Font.Medium
            wrapMode: Text.Wrap
            maximumLineCount: 2
            elide: Text.ElideRight
        }
        Text {
            width: parent.width
            visible: text !== ""
            text: item.subtitle
            color: item.selected ? Theme.accentText : Theme.subtext
            font.pixelSize: 13
            elide: Text.ElideRight
        }
    }
    MouseArea {
        id: mouse
        anchors.fill: parent
        anchors.rightMargin: 12
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: item.clicked()
    }
    Keys.onReturnPressed: item.clicked()
    Keys.onSpacePressed: item.clicked()
}
