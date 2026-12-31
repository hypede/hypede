import QtQuick

// Строка карточки
Item {
    id: row
    property string title
    property string subtitle
    property string iconName
    property bool clickable: false
    property bool chevron: clickable
    property bool external: false
    property bool showDivider: true
    default property alias trailing: trailingRow.data
    signal clicked()

    // Широкий элемент справа уходит под текст, чтобы не сжимать его
    readonly property real textLeft: icon.visible ? 60 : 20
    readonly property real trailingRight: arrow.visible ? width - 46 : width - 20
    readonly property bool stacked: trailingRow.width > 0 && trailingRight - trailingRow.width - 16 - textLeft < Math.min(titleText.implicitWidth, 160)

    implicitHeight: stacked ? texts.implicitHeight + trailingRow.height + 38
                            : Math.max(Theme.rowHeight, texts.implicitHeight + 28, trailingRow.height + 20)
    width: parent ? parent.width : implicitWidth
    activeFocusOnTab: clickable

    Rectangle {
        anchors.fill: parent
        color: row.clickable ? (mouse.pressed ? Theme.pressed : (mouse.containsMouse ? Theme.hover : "transparent"))
                             : "transparent"
        Behavior on color { ColorAnimation { duration: Theme.fast } }
    }
    Rectangle {
        visible: row.showDivider
        anchors.top: parent.top
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.leftMargin: icon.visible ? 60 : 20
        anchors.rightMargin: 20
        height: 1
        color: Theme.divider
    }
    Rectangle {
        anchors.fill: parent
        anchors.margins: 3
        radius: 12
        color: "transparent"
        border.width: row.activeFocus ? 2 : 0
        border.color: Theme.accent
    }

    // Значок — только у строк-ссылок
    SymbolIcon {
        id: icon
        visible: row.iconName !== "" && row.chevron
        source: row.iconName
        width: 20; height: 20
        x: 20
        y: row.stacked ? texts.y : Math.round((row.height - height) / 2)
    }

    Column {
        id: texts
        x: row.textLeft
        y: row.stacked ? 14 : Math.round((row.height - height) / 2)
        width: (row.stacked ? row.trailingRight : trailingRow.x - 16) - x
        spacing: 2
        Text {
            id: titleText
            width: parent.width
            text: row.title
            color: Theme.text
            font.pixelSize: 14
            wrapMode: Text.Wrap
            maximumLineCount: 2
            elide: Text.ElideRight
        }
        Text {
            width: parent.width
            visible: text !== ""
            text: row.subtitle
            color: Theme.subtext
            font.pixelSize: 13
            lineHeight: 1.1
            wrapMode: Text.Wrap
            maximumLineCount: 3
            elide: Text.ElideRight
        }
    }

    Row {
        id: trailingRow
        x: Math.max(row.textLeft, Math.floor(row.trailingRight - width))
        y: row.stacked ? texts.y + texts.height + 10 : Math.round((row.height - height) / 2)
        spacing: 12
    }
    SymbolIcon {
        id: arrow
        visible: row.chevron
        source: row.external ? "adw-external-link-symbolic" : "go-next-symbolic"
        width: 20; height: 20
        anchors.right: parent.right
        anchors.rightMargin: 18
        anchors.verticalCenter: parent.verticalCenter
    }

    MouseArea {
        id: mouse
        anchors.fill: parent
        enabled: row.clickable
        hoverEnabled: true
        cursorShape: row.clickable ? Qt.PointingHandCursor : Qt.ArrowCursor
        onClicked: row.clicked()
        z: -1
    }
    Keys.onReturnPressed: if (clickable) row.clicked()
    Keys.onSpacePressed: if (clickable) row.clicked()
}
