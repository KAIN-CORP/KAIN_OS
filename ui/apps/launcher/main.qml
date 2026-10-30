// kain-shell — Main shell application for KAIN_OS
// This is the Wayland client that provides: launcher, taskbar, notifications
// Built with Qt Quick (QML) and Qt Wayland integration
// Supports adaptive layout: watch(240px) → phone(360-430px) → tablet(600-900px) → desktop(900px+)

import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15
import QtQuick.Window 2.15
import "components"
import "themes"

ApplicationWindow {
    id: root
    visible: true
    title: "KAIN_OS Shell"

    // ── Adaptive profile detection ──────────────────────────────────────────
    readonly property int screenW: Screen.width
    readonly property int screenH: Screen.height

    // Profile thresholds (logical pixels)
    readonly property bool isWatch:   screenW <= 280
    readonly property bool isPhone:   screenW > 280  && screenW <= 500
    readonly property bool isTablet:  screenW > 500  && screenW <= 900
    readonly property bool isDesktop: screenW > 900

    readonly property string profile: {
        if (isWatch)   return "watch"
        if (isPhone)   return "phone"
        if (isTablet)  return "tablet"
        return "desktop"
    }

    // ── Theme ────────────────────────────────────────────────────────────────
    KainTheme { id: theme }

    background: Rectangle {
        color: theme.backgroundPrimary
    }

    // ── Root stack: HomeScreen / LockScreen / AppGrid ───────────────────────
    StackView {
        id: shellStack
        anchors.fill: parent

        initialItem: homeScreen

        pushEnter: Transition {
            NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 200; easing.type: Easing.OutCubic }
            NumberAnimation { property: "y"; from: shellStack.height * 0.05; to: 0; duration: 200; easing.type: Easing.OutCubic }
        }
        pushExit: Transition {
            NumberAnimation { property: "opacity"; from: 1; to: 0; duration: 150 }
        }
        popEnter: Transition {
            NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 200 }
        }
        popExit: Transition {
            NumberAnimation { property: "opacity"; from: 1; to: 0; duration: 150 }
            NumberAnimation { property: "y"; from: 0; to: shellStack.height * 0.05; duration: 200 }
        }
    }

    // ── Home Screen ──────────────────────────────────────────────────────────
    Component {
        id: homeScreen
        HomeScreen {
            profile: root.profile
            theme: theme
            onAppLaunchRequested: (appId) => {
                shellStack.push(appLauncher, { targetApp: appId })
            }
        }
    }

    // ── App Launcher ─────────────────────────────────────────────────────────
    Component {
        id: appLauncher
        AppLauncher {
            profile: root.profile
            theme: theme
            onClosed: shellStack.pop()
        }
    }

    // ── System Status Bar (desktop/tablet only) ───────────────────────────────
    Loader {
        id: statusBarLoader
        active: root.isDesktop || root.isTablet
        anchors {
            top: parent.top
            left: parent.left
            right: parent.right
        }
        height: 32

        sourceComponent: StatusBar {
            theme: theme
            profile: root.profile
        }
    }

    // ── Dock / Navigation Bar ─────────────────────────────────────────────────
    Loader {
        id: dockLoader
        active: !root.isWatch

        anchors {
            bottom: parent.bottom
            left: root.isDesktop ? undefined : parent.left
            right: root.isDesktop ? undefined : parent.right
            right: root.isDesktop ? parent.right : undefined
            top: root.isDesktop ? parent.top : undefined
        }
        width: root.isDesktop ? 72 : parent.width
        height: root.isDesktop ? parent.height : 72

        sourceComponent: DockBar {
            profile: root.profile
            theme: theme
            orientation: root.isDesktop ? Qt.Vertical : Qt.Horizontal
        }
    }

    // ── Notification overlay ──────────────────────────────────────────────────
    NotificationOverlay {
        id: notifications
        anchors {
            top: statusBarLoader.active ? statusBarLoader.bottom : parent.top
            right: parent.right
            topMargin: 8
            rightMargin: 8
        }
        theme: theme
        maxWidth: root.isPhone ? root.width - 16 : 360
    }

    // ── Gesture area (swipe up for launcher, swipe down for notifications) ──
    GestureLayer {
        anchors.fill: parent
        z: -1

        onSwipeUp: shellStack.push(appLauncher, {})
        onSwipeDown: notifications.toggle()
        onSwipeLeft: {}
        onSwipeRight: {}
    }
}
