import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Effects
import HypeSettings
import "SearchEngine.js" as Engine

// Результаты выпадают под строкой поиска, как в Chrome OS, а внизу — подсказка
Item {
    id: drop
    property string query
    property SearchCoach coach
    property bool assistantOn: false
    property string assistantName: ""
    signal activated(var result)
    signal searchFor(string text)
    signal ask()
    signal focusSearch()

    readonly property var found: Catalog.search(query)
    readonly property var results: found.results
    readonly property bool searching: query.trim() !== ""
    readonly property bool hint: coach.struggling || (coach.wandering && !searching)

    function move(step) {
        if (results.length > 0)
            list.currentIndex = (list.currentIndex + step + results.length) % results.length
    }

    function activateCurrent() {
        if (results.length > 0)
            activated(results[Math.max(0, list.currentIndex)])
    }

    implicitHeight: body.implicitHeight
    onQueryChanged: list.currentIndex = 0

    Rectangle {
        id: background
        anchors.fill: parent
        radius: 20
        color: Theme.popup
        visible: false
    }
    MultiEffect {
        source: background
        anchors.fill: background
        shadowEnabled: true
        shadowColor: Theme.shadow
        shadowBlur: 0.8
        shadowVerticalOffset: 6
        autoPaddingEnabled: true
    }

    Column {
        id: body
        width: parent.width
        topPadding: 8
        bottomPadding: 8

        Text {
            visible: drop.searching && drop.found.note !== ""
            width: parent.width
            leftPadding: 20
            rightPadding: 20
            topPadding: 6
            bottomPadding: 6
            text: qsTr("Showing results for “%1”").arg(drop.found.shown)
            color: Theme.subtext
            font.pixelSize: 13
            elide: Text.ElideRight
        }

        ListView {
            id: list
            visible: drop.searching && drop.results.length > 0
            width: parent.width
            height: visible ? Math.min(contentHeight, 380) : 0
            clip: true
            model: drop.searching ? drop.results : []
            boundsBehavior: Flickable.StopAtBounds
            QQC2.ScrollBar.vertical: ThinScrollBar {}
            delegate: Rectangle {
                id: result
                required property var modelData
                required property int index
                x: 8
                width: ListView.view.width - 16
                height: Math.max(48, texts.implicitHeight + 16)
                radius: 12
                color: ListView.isCurrentItem ? Theme.hover : "transparent"

                SymbolIcon {
                    source: result.modelData.kind === "tip" ? "hypede-hint-symbolic" : result.modelData.icon
                    tint: result.modelData.kind === "tip" ? Theme.accent : Theme.subtext
                    width: 20; height: 20
                    x: 12
                    anchors.verticalCenter: parent.verticalCenter
                }
                Column {
                    id: texts
                    x: 48
                    width: parent.width - 60
                    anchors.verticalCenter: parent.verticalCenter
                    spacing: 2
                    Text {
                        width: parent.width
                        text: Engine.highlight(result.modelData.title, drop.found.shown)
                        textFormat: Text.StyledText
                        color: Theme.text
                        font.pixelSize: 14
                        elide: Text.ElideRight
                    }
                    Text {
                        width: parent.width
                        visible: text !== ""
                        text: result.modelData.subtitle
                        color: Theme.subtext
                        font.pixelSize: 12
                        wrapMode: Text.Wrap
                        maximumLineCount: result.modelData.kind === "tip" ? 3 : 1
                        elide: Text.ElideRight
                    }
                }
                MouseArea {
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onEntered: list.currentIndex = result.index
                    onClicked: drop.activated(result.modelData)
                }
            }
        }

        // Ничего не нашлось: что ищут чаще всего
        Column {
            visible: drop.searching && drop.results.length === 0
            width: parent.width
            leftPadding: 20
            rightPadding: 20
            topPadding: 8
            bottomPadding: 8
            spacing: 12
            Text {
                width: parent.width - 40
                text: qsTr("No results for “%1”").arg(drop.query.trim())
                color: Theme.text
                font.pixelSize: 14
                elide: Text.ElideRight
            }
            Flow {
                width: parent.width - 40
                spacing: 8
                Repeater {
                    model: [qsTr("Wi‑Fi"), qsTr("Bluetooth"), qsTr("Wallpaper"), qsTr("Sound"), qsTr("Displays")]
                    delegate: ChromeButton {
                        required property string modelData
                        text: modelData
                        onClicked: drop.searchFor(modelData)
                    }
                }
            }
        }

        // Подсказка, когда настройку ищут долго
        Item {
            visible: drop.hint
            width: parent.width
            height: visible ? hintRow.height + 24 : 0

            Rectangle {
                visible: drop.searching
                x: 20
                width: parent.width - 40
                height: 1
                color: Theme.divider
            }
            Row {
                id: hintRow
                x: 20
                y: 14
                width: parent.width - 40
                spacing: 14
                SymbolIcon {
                    source: "hypede-hint-symbolic"
                    tint: Theme.accent
                    width: 20; height: 20
                }
                Column {
                    width: parent.width - 34
                    spacing: 4
                    Text {
                        width: parent.width
                        text: drop.searching ? qsTr("Can’t find it?") : qsTr("Looking for something?")
                        color: Theme.text
                        font.pixelSize: 14
                        font.weight: Font.Medium
                    }
                    Text {
                        width: parent.width
                        text: !drop.searching ? qsTr("Type here: search understands typos and the wrong keyboard layout")
                            : drop.assistantOn ? qsTr("Describe in your own words what you want to do, and %1 will tell you where it is").arg(drop.assistantName)
                            : qsTr("Try one simple word, like “sound” or “wallpaper”. The AI assistant can also tell you where things are")
                        color: Theme.subtext
                        font.pixelSize: 13
                        wrapMode: Text.Wrap
                    }
                    Row {
                        topPadding: 8
                        spacing: 8
                        ChromeButton {
                            text: !drop.searching ? qsTr("Search")
                                : drop.assistantOn ? qsTr("Ask %1").arg(drop.assistantName) : qsTr("Set up the assistant")
                            onClicked: drop.searching ? drop.ask() : drop.focusSearch()
                        }
                        ChromeButton {
                            flat: true
                            text: qsTr("Don’t show again")
                            onClicked: drop.coach.never()
                        }
                    }
                }
            }
        }
    }
}
