import AppKit
import ApplicationServices

// Keep references only for a single recording. Never post global paste events.
private func element(_ item: AXUIElement, _ name: String) -> AXUIElement? {
    var result: CFTypeRef?
    guard AXUIElementCopyAttributeValue(item, name as CFString, &result) == .success,
          let value = result, CFGetTypeID(value) == AXUIElementGetTypeID() else { return nil }
    return (value as! AXUIElement)
}
private struct Target {
    let pid: pid_t
    let window: AXUIElement
    let field: AXUIElement
    let selection: CFRange
    init?() {
        guard AXIsProcessTrusted(), let process = NSWorkspace.shared.frontmostApplication,
              process.processIdentifier != getpid() else { return nil }
        pid = process.processIdentifier
        let app = AXUIElementCreateApplication(pid)
        AXUIElementSetMessagingTimeout(app, 0.18)
        guard let w = element(app, kAXFocusedWindowAttribute),
              let f = element(app, kAXFocusedUIElementAttribute),
              let owner = element(f, kAXWindowAttribute), CFEqual(w, owner) else { return nil }
        var role: CFTypeRef?, subrole: CFTypeRef?, writable = DarwinBoolean(false)
        let sub = AXUIElementCopyAttributeValue(f, kAXSubroleAttribute as CFString, &subrole)
        guard sub == .attributeUnsupported || sub == .noValue || (sub == .success && subrole as? String == "AXStandardTextField"),
              AXUIElementCopyAttributeValue(f, kAXRoleAttribute as CFString, &role) == .success,
              ["AXTextField", "AXTextArea"].contains(role as? String ?? ""),
              AXUIElementIsAttributeSettable(f, kAXSelectedTextAttribute as CFString, &writable) == .success,
              writable.boolValue else { return nil }
        window = w; field = f
        var raw: CFTypeRef?
        var range = CFRange()
        guard AXUIElementCopyAttributeValue(f, kAXSelectedTextRangeAttribute as CFString, &raw) == .success,
              let value = raw, CFGetTypeID(value) == AXValueGetTypeID(),
              AXValueGetType(value as! AXValue) == .cfRange,
              AXValueGetValue(value as! AXValue, .cfRange, &range),
              range.location >= 0, range.length >= 0 else { return nil }
        selection = range
    }
}
private var held: Target?
@_cdecl("remark_status") public func status(_ key: UInt16) -> Int32 {
    if key == 61 && !NSRunningApplication.runningApplications(withBundleIdentifier: "app.editor.macos").isEmpty { return -1 }
    if !CGPreflightListenEventAccess() { return -2 }
    return CGEventSource.keyState(.combinedSessionState, key: key) ? 1 : 0
}
@_cdecl("remark_capture") public func capture() { held = Target() }
@_cdecl("remark_clear") public func clear() { held = nil }
@_cdecl("remark_insert") public func insert(_ bytes: UnsafePointer<CChar>) -> Int32 {
    defer { held = nil }
    guard let old = held, let now = Target(), old.pid == now.pid,
          CFEqual(old.window, now.window), CFEqual(old.field, now.field),
          old.selection.location == now.selection.location,
          old.selection.length == now.selection.length else { return 0 }
    return AXUIElementSetAttributeValue(old.field, kAXSelectedTextAttribute as CFString,
                                       String(cString: bytes) as CFString) == .success ? 1 : 0
}
