pragma ComponentBehavior: Bound
import QtQuick
import "theme.js" as Theme
import Quickshell
import Quickshell.Wayland
import Quickshell.Io

ShellRoot {
    id: root
    property string preview: ""
    property string phase: "idle"
    property real level: 0
    property var samples: []
    property bool sawShape: false
    property int tick: 0
    readonly property real voiceLevel: level <= 0.006 ? 0 : Math.min(1, Math.pow((level - 0.006) / 0.75, 0.56))
    property bool sawSpeech: false
    property bool sawSilence: false
    property bool sawQuietAfterSpeech: false
    readonly property bool showing: phase !== "idle"
    property string targetIcon: ""
    function resolveIcon(id) {
        if (!id) return ""
        const entry = DesktopEntries.byId(id) ?? DesktopEntries.heuristicLookup(id)
        const name = entry?.icon || id.toLowerCase()
        const themed = name.startsWith("/") ? "file://" + name : Quickshell.iconPath(name, true)
        if (themed) return themed
        if (id === "zen") return "file:///usr/share/icons/hicolor/64x64/apps/zen-browser.png"
        if (id === "todoist") return "file:///usr/share/icons/Papirus/64x64/apps/todoist.svg"
        return ""
    }
    onPhaseChanged: {
        if (phase === "recording") {
            targetIcon = ""
            focusedApp.running = true
        }
    }
    Process {
        id: focusedApp
        command: ["/usr/bin/cat", Quickshell.env("XDG_RUNTIME_DIR") + "/hyprwhspr/remark-target.json"]
        stdout: StdioCollector {
            onStreamFinished: {
                try {
                    const win = JSON.parse(text)
                    root.targetIcon = root.resolveIcon(win.class) || root.resolveIcon(win.initialClass)
                    if (root.simulated) console.info("active-icon", root.targetIcon)
                } catch (e) { root.targetIcon = "" }
            }
        }
    }

    readonly property bool simulated: Quickshell.env("REMARK_SIMULATE") === "1"

    Process {
        command: ["/usr/bin/python3", "-I", "-B", String(Qt.resolvedUrl("status_feed.py")).replace(/^file:\/\//, "")].concat(root.simulated ? ["--simulate"] : [])
        running: true
        stdout: SplitParser {
            onRead: line => {
                try {
                    const frame = JSON.parse(line);
                    root.preview = frame.preview ?? "";
                    root.phase = frame.phase;
                    root.level = frame.level;
                    root.samples = frame.bars ?? [];
                    if (root.simulated && root.samples.length === 13 && Math.max(...root.samples) - Math.min(...root.samples) > 0.1) root.sawShape = true;
                    if (root.simulated && root.phase === "recording") {
                        if (root.voiceLevel > 0.75) root.sawSpeech = true;
                        if (root.voiceLevel === 0) {
                            root.sawSilence = true;
                            if (root.sawSpeech) root.sawQuietAfterSpeech = true;
                        }
                    }
                } catch (err) {
                    root.phase = "idle";
                    root.level = 0;
                }
            }
        }
        onExited: code => {
            root.phase = "idle";
            root.level = 0;
            if (root.simulated) {
                console.info("remark-status: hidden=" + !panel.visible);
                const meterOk = root.sawSilence && root.sawSpeech && root.sawQuietAfterSpeech && root.sawShape;
                console.info("remark-status: meter=" + meterOk);
                Qt.exit(code === 0 && !panel.visible && meterOk ? 0 : 1);
            }
        }
    }

    Timer { interval: 68; running: root.showing; repeat: true; onTriggered: root.tick++ }

    PanelWindow {
        visible: root.phase === "recording" && root.preview.length > 0
        screen: panel.screen
        anchors.bottom: true
        margins.bottom: 144
        implicitWidth: 420
        implicitHeight: 40
        color: "transparent"
        exclusionMode: ExclusionMode.Ignore
        WlrLayershell.layer: WlrLayer.Overlay
        WlrLayershell.keyboardFocus: WlrKeyboardFocus.None
        mask: Region {}
        Rectangle {
            anchors.fill: parent
            radius: 14
            color: "#ed323235"
            Text {
                anchors.fill: parent
                anchors.margins: 10
                verticalAlignment: Text.AlignVCenter
                textFormat: Text.PlainText
                text: root.preview
                color: "white"
                elide: Text.ElideLeft
            }
        }
    }

    PanelWindow {
        id: panel
        visible: root.showing || capsule.opacity > 0
        screen: Quickshell.screens[0] ?? null
        anchors.bottom: true
        margins.bottom: 92
        implicitWidth: 216
        implicitHeight: 44
        color: "transparent"
        exclusionMode: ExclusionMode.Ignore
        WlrLayershell.layer: WlrLayer.Overlay
        WlrLayershell.keyboardFocus: WlrKeyboardFocus.None
        WlrLayershell.namespace: "voice-input-remark"
        mask: Region {}

        Rectangle {
            id: capsule
            anchors.fill: parent
            radius: 16
            color: Theme.custom ? "transparent" : "#323235"
            border.color: Theme.custom ? "transparent" : "#49494b"
            Image {
                anchors.fill: parent
                source: Theme.custom ? "background.png" : ""
                smooth: true
            }
            readonly property int n: Theme.profiles.length
            readonly property int cycle: n > 1 ? root.tick % (2 * n - 2) : 0
            readonly property var profile: n > 1 ? Theme.profiles[cycle < n ? cycle : 2 * n - 2 - cycle] : null
            readonly property real peak: profile ? Math.max(...profile) - 6 : 1
            Image {
                visible: root.phase !== 'mic_error'
                x: 13; y: 12
                width: 20; height: 20
                sourceSize: Qt.size(48, 48)
                fillMode: Image.PreserveAspectFit
                source: root.targetIcon
                mipmap: true
            }
            opacity: root.showing ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: 170; easing.type: Easing.InOutSine } }
            transform: Translate {
                y: root.showing ? 0 : 7
                Behavior on y { NumberAnimation { duration: 170; easing.type: Easing.OutCubic } }
            }
            readonly property bool processing: root.phase === 'processing'
            property real strength: processing ? 1 : Math.min(1, root.voiceLevel * 5)
            Behavior on strength { NumberAnimation { duration: 95 } }
            Text {
                visible: root.phase === 'mic_error'
                anchors.centerIn: parent
                text: 'Нет сигнала микрофона'
                color: '#ffb8ae'
                font.pixelSize: 13
            }
            Repeater {
                model: root.phase === 'mic_error' ? 0 : 26
                delegate: Rectangle {
                    required property int index
                    x: 50 + index * 5.7
                    y: 22 - height / 2
                    width: 3.2
                    radius: width / 2
                    antialiasing: true
                    opacity: (capsule.profile ? capsule.strength : 0.65 + 0.35 * capsule.strength) * ((index === 0 || index === 25) ? 0.62 : 1)
                    readonly property real u: index - 1.6 * Math.sin(root.tick * 0.055)
                    color: capsule.strength < 0.01 ? "#c6c6c6" : Qt.rgba((183 + 2.45 * Math.max(0, u-16))/255, (184 + 2.5 * Math.max(0, 16-u))/255, 0.93, 1)
                    readonly property real localLevel: root.samples[Math.floor(index / 2)] ?? root.level
                    readonly property real amplitude: root.voiceLevel === 0 ? 0 : Math.min(1, root.voiceLevel * 0.65 + Math.sqrt(localLevel) * 0.6)
                    readonly property real shape: capsule.profile ? Math.max(0, (capsule.profile[index] - 6) / capsule.peak) : 0.3 + 0.7 * Math.pow(Math.sin(index * 0.39 - root.tick * 0.21), 2)
                    height: 3 + (capsule.processing ? (capsule.profile ? capsule.peak / 2 : 10) * shape : 15 * amplitude * shape)
                    Behavior on height { NumberAnimation { duration: 70; easing.type: Easing.OutQuad } }
                }
            }
        }
    }
}
