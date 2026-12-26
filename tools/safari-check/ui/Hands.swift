import XCTest

/// Not a test: hands for layout.mjs. simctl can't turn the phone or press its buttons, XCUITest can. Orders and
/// answers are files on the Mac (the simulator shares its file system): order-1, order-2 ... and done-1, done-2 ...
final class Hands: XCTestCase {
    private let dir = "/tmp/mfh-hands"
    private let safari = XCUIApplication(bundleIdentifier: "com.apple.mobilesafari")
    private let springboard = XCUIApplication(bundleIdentifier: "com.apple.springboard")

    func testObey() throws {
        continueAfterFailure = true
        try "ready".write(toFile: "\(dir)/ready", atomically: true, encoding: .utf8)
        var n = 1
        let end = Date().addingTimeInterval(16 * 60)
        while Date() < end {
            guard let order = try? String(contentsOfFile: "\(dir)/order-\(n)", encoding: .utf8) else {
                Thread.sleep(forTimeInterval: 0.02)
                continue
            }
            if order == "stop" { return }
            let answer = obey(order.split(separator: " ").map(String.init))
            try? answer.write(toFile: "\(dir)/done-\(n)", atomically: true, encoding: .utf8)
            n += 1
        }
    }

    private func obey(_ words: [String]) -> String {
        switch words[0] {
        case "turn":
            let to: [String: UIDeviceOrientation] = ["portrait": .portrait, "left": .landscapeLeft, "right": .landscapeRight]
            XCUIDevice.shared.orientation = to[words[1]]!
            return "ok"
        case "home":
            XCUIDevice.shared.press(.home)
            return "ok"
        case "back":
            safari.activate()
            return "ok"
        case "tree":
            let app = words[1] == "safari" ? safari : springboard
            do { try app.debugDescription.write(toFile: words[2], atomically: true, encoding: .utf8) } catch { return "\(error)" }
            return "ok"
        case "tap":
            return tap(words[1] == "safari" ? safari : springboard, words[2])
        case "tapat":
            safari.coordinate(withNormalizedOffset: .zero).withOffset(CGVector(dx: Double(words[1])!, dy: Double(words[2])!)).tap()
            return "ok"
        case "swipeup":
            safari.swipeUp()
            return "ok"
        default:
            return "unknown order"
        }
    }

    /// Safari's own parts have different names from one iOS to the next: the first that exists is tapped.
    private let names: [String: [String]] = [
        "address": ["TabBarItemTitle", "UnifiedTabBarItemView", "URL", "Address", "Address and search bar", "localhost"],
        "pagemenu": ["MoreMenuButton", "Page Menu", "PageFormatMenuButton"],
        "hidetoolbar": ["Hide Toolbar", "HideToolbar", "Hide Toolbars"],
        "share": ["ShareButton", "Share"],
        "addtohome": ["Add to Home Screen"],
        "add": ["Add"],
        "app": ["Maps From Hell"],
    ]

    private func tap(_ app: XCUIApplication, _ what: String) -> String {
        for name in names[what] ?? [what] {
            let match = app.descendants(matching: .any).matching(NSPredicate(format: "identifier == %@ OR label == %@", name, name))
            for i in 0..<min(match.count, 6) {
                let element = match.element(boundBy: i)
                guard element.exists, element.frame.width > 0 else { continue }
                // Safari's glass buttons say they can't be hit; a touch in their middle works.
                element.isHittable ? element.tap() : element.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.5)).tap()
                return "tapped \(name) \(element.frame)"
            }
        }
        return "nothing to tap"
    }
}
