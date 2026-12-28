import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


@unittest.skipUnless(sys.platform == 'darwin', 'requires macOS AXValue')
class Focus(unittest.TestCase):
    def test_selection_at_delivery(self):
        # Substitute only the external target lookup and AX I/O.
        source = (Path(__file__).resolve().parents[1] / 'packaging/Focus.swift').read_text()
        start = source.index('        guard AXIsProcessTrusted')
        end = source.index('        window = w')
        source = source[:start] + """
        pid = getpid()
        let w = AXUIElementCreateApplication(pid)
        let f = w
""" + source[end:]
        source = source.replace('AXUIElementCopyAttributeValue(', 'readFixture(').replace(
            'AXUIElementSetAttributeValue(', 'writeFixture(')
        source += """
var selection: CFRange?
var fieldText = ""
func readFixture(_ item: AXUIElement, _ name: CFString,
                 _ result: inout CFTypeRef?) -> AXError {
    guard name as String == kAXSelectedTextRangeAttribute,
          var range = selection else { return .noValue }
    result = AXValueCreate(.cfRange, &range)
    return .success
}
func writeFixture(_ item: AXUIElement, _ name: CFString, _ value: CFString) -> AXError {
    let range = selection ?? end
    fieldText = (fieldText as NSString).replacingCharacters(
        in: NSRange(location: range.location, length: range.length), with: value as String)
    return .success
}
let end = CFRange(location: 8, length: 0)
let first = CFRange(location: 0, length: 0)
let word = CFRange(location: 0, length: 4)
func check(_ before: CFRange?, _ after: CFRange?, _ expected: Int32) {
    fieldText = "один два"
    selection = before
    capture()
    selection = after
    let delivered = insert("три")
    print(delivered, fieldText)
    guard delivered == expected else { exit(1) }
    guard fieldText == (expected == 1 ? "один дватри" : "один два") else { exit(2) }
    guard insert("три") == 0 else { exit(3) }
}
check(end, end, 1)
check(end, word, 0)
check(first, word, 0)
check(end, first, 0)
check(nil, end, 0)
check(end, nil, 0)
check(nil, nil, 0)
"""
        with tempfile.TemporaryDirectory() as root:
            script = Path(root) / 'main.swift'
            script.write_text(source)
            subprocess.run(['swift', str(script)], cwd=root, check=True, timeout=60)
