import QtQuick
import QtQuick.Controls as QQC2

// Страница раздела
Flickable {
    id: view
    property var page
    signal openKcm(string kcm)
    property var target: null

    // Прокрутить к найденной строке и мигнуть ею
    function reveal(place) {
        target = place
        revealTimer.restart()
    }

    contentHeight: column.implicitHeight + 40
    clip: true
    boundsBehavior: Flickable.StopAtBounds
    QQC2.ScrollBar.vertical: ThinScrollBar {}

    onPageChanged: {
        contentY = 0
        fadeIn.restart()
    }

    NumberAnimation {
        id: fadeIn
        target: column
        property: "opacity"
        from: 0
        to: 1
        duration: Theme.normal
        easing.type: Easing.OutCubic
    }

    Timer {
        id: revealTimer
        interval: 80
        onTriggered: {
            const card = view.page && view.page.id === view.target.page ? sections.itemAt(view.target.section) : null
            const item = card ? card.rowItem(view.target.row) : null
            if (!item || !item.visible)
                return
            const at = item.mapToItem(view.contentItem, 0, 0)
            flash.x = at.x + 4
            flash.y = at.y + 2
            flash.width = item.width - 8
            flash.height = item.height - 4
            view.contentY = Math.max(0, Math.min(view.contentHeight - view.height, at.y - (view.height - item.height) / 2))
            flashAnimation.restart()
        }
    }

    Rectangle {
        id: flash
        z: 1
        radius: 12
        color: Theme.accent
        opacity: 0
        SequentialAnimation on opacity {
            id: flashAnimation
            running: false
            loops: 2
            NumberAnimation { to: 0.16; duration: 250; easing.type: Easing.OutCubic }
            NumberAnimation { to: 0; duration: 450; easing.type: Easing.InOutCubic }
        }
    }

    // Пустой экран
    Column {
        visible: !!view.page && !!view.page.emptyTitle && column.implicitHeight <= pageTitle.height
        width: Math.min(320, view.width - 48)
        x: Math.round((view.width - width) / 2)
        y: Math.max(80, Math.round((view.height - height) / 2) - 32)
        spacing: 8
        opacity: column.opacity

        Rectangle {
            anchors.horizontalCenter: parent.horizontalCenter
            width: 96; height: 96; radius: 48
            color: Theme.tonal
            SymbolIcon {
                anchors.centerIn: parent
                width: 48; height: 48
                source: view.page ? view.page.icon : ""
                tint: Theme.tonalText
            }
        }
        Text {
            width: parent.width
            topPadding: 16
            text: view.page && view.page.emptyTitle || ""
            color: Theme.text
            font.pixelSize: 22
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.Wrap
        }
        Text {
            width: parent.width
            text: view.page && view.page.emptyText || ""
            color: Theme.subtext
            font.pixelSize: 14
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.Wrap
        }
    }

    Column {
        id: column
        width: Math.min(Theme.contentWidth, view.width - 48)
        x: Math.round((view.width - width) / 2)
        y: 8
        spacing: 16

        Text {
            id: pageTitle
            text: view.page ? view.page.title : ""
            color: Theme.text
            font.pixelSize: 22
            topPadding: 8
            leftPadding: 20
        }

        Repeater {
            id: sections
            model: view.page && view.page.sections ? view.page.sections : []
            delegate: Card {
                id: section
                required property var modelData
                function rowItem(i) { return rows.itemAt(i) }
                width: column.width
                title: modelData.title || ""
                Repeater {
                    id: rows
                    model: section.modelData.rows
                    delegate: RowDelegate {
                        required property var modelData
                        required property int index
                        row: modelData
                        first: index === 0
                        onOpenKcm: kcm => view.openKcm(kcm)
                    }
                }
            }
        }
    }
}
