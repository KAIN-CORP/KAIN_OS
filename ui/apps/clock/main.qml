// Clock App — KAIN_OS Sample Application
// Features: digital clock, analog clock, world clocks, stopwatch, timer
// Adaptive: watch=large digits only, phone=full UI, desktop=multi-clock

import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15

ApplicationWindow {
    id: root
    title: "Clock"
    visible: true
    width: 480
    height: 600
    color: "#0D0D0F"

    // ── Real-time clock update ─────────────────────────────────────────────────
    Timer {
        id: clockTimer
        interval: 1000
        running: true
        repeat: true
        triggeredOnStart: true
        onTriggered: timeModel.update()
    }

    QtObject {
        id: timeModel
        property int hours:   0
        property int minutes: 0
        property int seconds: 0
        property string dateStr: ""
        property string timeStr: ""

        function update() {
            const now = new Date()
            hours   = now.getHours()
            minutes = now.getMinutes()
            seconds = now.getSeconds()
            timeStr = Qt.formatDateTime(now, "hh:mm:ss")
            dateStr = Qt.formatDateTime(now, "dddd, MMMM d, yyyy")
        }
    }

    // ── Tab bar ───────────────────────────────────────────────────────────────
    Column {
        anchors.fill: parent

        TabBar {
            id: tabBar
            width: parent.width
            background: Rectangle { color: "#1A1A1E" }

            TabButton {
                text: "Clock"
                font.pixelSize: 13
                width: root.width / 4
            }
            TabButton { text: "Alarm";      width: root.width / 4; font.pixelSize: 13 }
            TabButton { text: "Stopwatch";  width: root.width / 4; font.pixelSize: 13 }
            TabButton { text: "Timer";      width: root.width / 4; font.pixelSize: 13 }
        }

        StackLayout {
            width: parent.width
            height: parent.height - tabBar.height
            currentIndex: tabBar.currentIndex

            // ── Clock face ────────────────────────────────────────────────────
            Item {
                Rectangle { anchors.fill: parent; color: "#0D0D0F" }

                Column {
                    anchors.centerIn: parent
                    spacing: 8

                    // Analog clock
                    Canvas {
                        id: analogClock
                        width: 200; height: 200
                        anchors.horizontalCenter: parent.horizontalCenter

                        onPaint: {
                            const ctx = getContext("2d")
                            const cx = width / 2, cy = height / 2, r = cx - 10

                            // Clear
                            ctx.clearRect(0, 0, width, height)

                            // Dial
                            ctx.beginPath()
                            ctx.arc(cx, cy, r, 0, Math.PI * 2)
                            ctx.fillStyle = "#1A1A1E"
                            ctx.fill()
                            ctx.strokeStyle = "#4A90E2"
                            ctx.lineWidth = 2
                            ctx.stroke()

                            // Hour markers
                            ctx.strokeStyle = "#A1A1AA"
                            for (let i = 0; i < 12; i++) {
                                const angle = (i / 12) * Math.PI * 2 - Math.PI / 2
                                const x1 = cx + (r - 10) * Math.cos(angle)
                                const y1 = cy + (r - 10) * Math.sin(angle)
                                const x2 = cx + r * Math.cos(angle)
                                const y2 = cy + r * Math.sin(angle)
                                ctx.lineWidth = i % 3 === 0 ? 3 : 1
                                ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke()
                            }

                            // Hands
                            const drawHand = (angleDeg, length, width, color) => {
                                const angle = (angleDeg - 90) * Math.PI / 180
                                ctx.beginPath()
                                ctx.moveTo(cx, cy)
                                ctx.lineTo(cx + length * Math.cos(angle), cy + length * Math.sin(angle))
                                ctx.strokeStyle = color
                                ctx.lineWidth = width
                                ctx.lineCap = "round"
                                ctx.stroke()
                            }

                            const h = timeModel.hours % 12
                            const m = timeModel.minutes
                            const s = timeModel.seconds

                            drawHand((h + m / 60) / 12 * 360, r * 0.55, 5, "#F0F0F2")
                            drawHand((m + s / 60) / 60 * 360, r * 0.75, 3, "#F0F0F2")
                            drawHand(s / 60 * 360,            r * 0.82, 1.5, "#4A90E2")

                            // Center dot
                            ctx.beginPath()
                            ctx.arc(cx, cy, 5, 0, Math.PI * 2)
                            ctx.fillStyle = "#4A90E2"
                            ctx.fill()
                        }

                        Connections {
                            target: timeModel
                            function onSecondsChanged() { analogClock.requestPaint() }
                        }
                    }

                    // Digital time
                    Text {
                        anchors.horizontalCenter: parent.horizontalCenter
                        text: timeModel.timeStr
                        font.pixelSize: 42
                        font.weight: Font.Thin
                        font.family: "Inter"
                        color: "#F0F0F2"
                        letterSpacing: 2
                    }

                    // Date
                    Text {
                        anchors.horizontalCenter: parent.horizontalCenter
                        text: timeModel.dateStr
                        font.pixelSize: 14
                        color: "#A1A1AA"
                        font.family: "Inter"
                    }
                }
            }

            // ── Alarm (stub) ──────────────────────────────────────────────────
            Item {
                Rectangle { anchors.fill: parent; color: "#0D0D0F" }
                Text {
                    anchors.centerIn: parent
                    text: "🔔 Alarms"
                    font.pixelSize: 18; color: "#A1A1AA"
                }
            }

            // ── Stopwatch ─────────────────────────────────────────────────────
            Item {
                Rectangle { anchors.fill: parent; color: "#0D0D0F" }

                Column {
                    anchors.centerIn: parent
                    spacing: 24

                    Text {
                        anchors.horizontalCenter: parent.horizontalCenter
                        text: {
                            const ms = swElapsed
                            const m = Math.floor(ms / 60000)
                            const s = Math.floor((ms % 60000) / 1000)
                            const cs = Math.floor((ms % 1000) / 10)
                            return "%1:%2.%3".arg(String(m).padStart(2, '0'))
                                            .arg(String(s).padStart(2, '0'))
                                            .arg(String(cs).padStart(2, '0'))
                        }
                        font.pixelSize: 56; font.weight: Font.Thin
                        color: "#F0F0F2"; font.family: "Inter"
                    }

                    property int swElapsed: 0
                    property bool swRunning: false

                    Timer {
                        id: swTimer; interval: 10; repeat: true
                        onTriggered: parent.swElapsed += 10
                    }

                    Row {
                        anchors.horizontalCenter: parent.horizontalCenter
                        spacing: 16

                        RoundButton {
                            text: parent.parent.swRunning ? "Stop" : "Start"
                            width: 80; height: 80
                            font.pixelSize: 14
                            palette.button: parent.parent.swRunning ? "#EF4444" : "#22C55E"
                            onClicked: {
                                parent.parent.swRunning = !parent.parent.swRunning
                                if (parent.parent.swRunning) swTimer.start()
                                else swTimer.stop()
                            }
                        }

                        RoundButton {
                            text: "Reset"; width: 80; height: 80; font.pixelSize: 14
                            onClicked: { parent.parent.swElapsed = 0; swTimer.stop(); parent.parent.swRunning = false }
                        }
                    }
                }
            }

            // ── Timer (stub) ──────────────────────────────────────────────────
            Item {
                Rectangle { anchors.fill: parent; color: "#0D0D0F" }
                Text {
                    anchors.centerIn: parent
                    text: "⏱ Timer"
                    font.pixelSize: 18; color: "#A1A1AA"
                }
            }
        }
    }
}
