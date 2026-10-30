// GestureLayer.qml — KAIN_OS Gesture Recognizer
// Detects: swipe (4 directions), pinch, long press, double tap
// Physics: velocity-based, configurable thresholds
// Used over the entire shell for navigation

import QtQuick 2.15

Item {
    id: root

    // ── Signals ───────────────────────────────────────────────────────────────
    signal swipeUp(real velocity)
    signal swipeDown(real velocity)
    signal swipeLeft(real velocity)
    signal swipeRight(real velocity)
    signal pinch(real scale, real rotation)
    signal longPressed(real x, real y)
    signal doubleTapped(real x, real y)

    // ── Config ────────────────────────────────────────────────────────────────
    property real swipeThreshold:    40    // px — minimum distance to count as swipe
    property real velocityThreshold: 0.3  // px/ms — minimum velocity
    property real longPressMs:       500  // ms
    property real doubleTapMs:       300  // ms

    // ── Internal state ────────────────────────────────────────────────────────
    QtObject {
        id: priv
        property real startX: 0
        property real startY: 0
        property real startTime: 0
        property real lastTapTime: 0
        property bool longPressActive: false
    }

    Timer {
        id: longPressTimer
        interval: root.longPressMs
        onTriggered: {
            priv.longPressActive = true
            root.longPressed(priv.startX, priv.startY)
        }
    }

    MultiPointTouchArea {
        anchors.fill: parent
        minimumTouchPoints: 1
        maximumTouchPoints: 5

        touchPoints: [
            TouchPoint { id: t0 },
            TouchPoint { id: t1 }
        ]

        onPressed: (touchPoints) => {
            const tp = touchPoints[0]
            priv.startX = tp.x
            priv.startY = tp.y
            priv.startTime = Date.now()
            priv.longPressActive = false
            longPressTimer.restart()
        }

        onReleased: (touchPoints) => {
            longPressTimer.stop()
            if (priv.longPressActive) return

            const tp = touchPoints[0]
            const dx = tp.x - priv.startX
            const dy = tp.y - priv.startY
            const dt = Math.max(1, Date.now() - priv.startTime)
            const dist = Math.sqrt(dx * dx + dy * dy)
            const velX = dx / dt
            const velY = dy / dt

            // Double tap detection
            const now = Date.now()
            if (dist < 10 && (now - priv.lastTapTime) < root.doubleTapMs) {
                root.doubleTapped(tp.x, tp.y)
                priv.lastTapTime = 0
                return
            }
            if (dist < 10) {
                priv.lastTapTime = now
                return
            }

            priv.lastTapTime = 0

            // Require minimum swipe distance
            if (dist < root.swipeThreshold) return

            // Determine primary direction
            if (Math.abs(dy) > Math.abs(dx)) {
                // Vertical swipe
                if (dy < 0 && Math.abs(velY) > root.velocityThreshold) {
                    root.swipeUp(Math.abs(velY))
                } else if (dy > 0 && Math.abs(velY) > root.velocityThreshold) {
                    root.swipeDown(Math.abs(velY))
                }
            } else {
                // Horizontal swipe
                if (dx < 0 && Math.abs(velX) > root.velocityThreshold) {
                    root.swipeLeft(Math.abs(velX))
                } else if (dx > 0 && Math.abs(velX) > root.velocityThreshold) {
                    root.swipeRight(Math.abs(velX))
                }
            }
        }
    }
}
