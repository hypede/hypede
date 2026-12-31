import QtQuick
import HypeSettings

// Замечает, что настройку ищут долго, и решает, когда подсказать
QtObject {
    id: coach
    property string query
    property int found: 0

    readonly property var settings: GSettingsHub.schema("dev.hypede.settings")
    readonly property bool enabled: settings.revision >= 0 && settings.valid && settings.hasKey("search-hints")
                                    && settings.value("search-hints") === true
    readonly property bool searching: query.trim() !== ""

    property int attempts: 0
    property int failed: 0
    property bool slow: false
    property var last: null
    property bool searched: false
    property var visits: []
    property bool wandering: false
    property bool nudged: false

    // Несколько разных запросов, два пустых подряд или полминуты без выбора
    readonly property bool struggling: enabled && searching && (failed >= 2 || attempts >= 3 || slow)

    function reset() {
        attempts = 0
        failed = 0
        slow = false
        last = null
        visits = []
        slowTimer.stop()
    }

    // Пятый раздел за минуту, и ничего не поменяли
    function visited() {
        const now = Date.now()
        visits = visits.filter(t => now - t < 60000).concat([now])
        if (enabled && !searched && !nudged && visits.length >= 5) {
            nudged = true
            wandering = true
        }
    }

    function never() {
        wandering = false
        settings.setValue("search-hints", false)
    }

    function settled() {
        const q = query.trim().toLocaleLowerCase()
        if (q === last || !q)
            return
        if (last === null || !q.startsWith(last))
            attempts++
        if (found === 0)
            failed++
        last = q
    }

    onQueryChanged: {
        if (!query.trim()) {
            settleTimer.stop()
            return
        }
        searched = true
        wandering = false
        settleTimer.restart()
        if (!slowTimer.running && !slow)
            slowTimer.start()
    }

    property Timer settleTimer: Timer { interval: 1200; onTriggered: coach.settled() }
    property Timer slowTimer: Timer { interval: 30000; onTriggered: coach.slow = coach.searching }
    property Connections writes: Connections {
        target: GSettingsHub
        function onWritten() {
            coach.reset()
        }
    }
}
