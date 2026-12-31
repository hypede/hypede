import QtQuick

// Карточка раздела: заголовок над ней, как в Chrome OS
Item {
    id: card
    property string title: ""
    default property alias content: column.data
    property alias spacing: column.spacing
    // Без единой видимой строки карточки нет
    readonly property bool empty: column.implicitHeight === 0
    implicitHeight: empty ? 0 : body.y + column.implicitHeight

    Text {
        id: header
        visible: card.title !== "" && !card.empty
        width: parent.width
        text: card.title
        color: Theme.accent
        font.pixelSize: 13
        font.weight: Font.Medium
        leftPadding: 20
        rightPadding: 20
        elide: Text.ElideRight
    }

    Rectangle {
        id: body
        y: header.visible ? header.height + 8 : 0
        width: parent.width
        height: parent.height - y
        color: Theme.surface
        radius: Theme.radius
        clip: true

        Column {
            id: column
            width: parent.width
        }
    }
}
