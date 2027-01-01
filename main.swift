import Cocoa
import WebKit

final class Helper: NSObject, NSApplicationDelegate, WKScriptMessageHandler {
  var captured = false
  private var mouseMonitor: Any?
  static func navigationButton(_ event: NSEvent) -> String? {
    switch event.buttonNumber {
    case 3: return "back"
    case 4: return "forward"
    default: return nil
    }
  }
  func navigate(_ direction: String) {
    view.callAsyncJavaScript(
      "window.navigateThread?.(direction)", arguments: ["direction": direction], in: nil, in: .page,
      completionHandler: nil)
  }
  @objc func allThreads(_ sender: Any?) { navigate("back") }
  @objc func nextThread(_ sender: Any?) { navigate("forward") }
  var window: NSWindow!
  var view: WKWebView!
  let worker = Process(), input = Pipe(), output = Pipe()
  let queue = DispatchQueue(label: "local.counter")
  func applicationDidFinishLaunching(_ notification: Notification) {
    let root = Bundle.main.resourceURL!
    let menu = NSMenu()
    let app = NSMenu()
    app.addItem(
      withTitle: "Quit Token Tracker", action: #selector(NSApplication.terminate(_:)),
      keyEquivalent: "q")
    let a = NSMenuItem()
    menu.addItem(a)
    a.submenu = app
    let edit = NSMenu(title: "Edit")
    for (name, key) in [("Cut", "x"), ("Copy", "c"), ("Paste", "v"), ("Select All", "a")] {
      edit.addItem(
        withTitle: name, action: Selector(key == "a" ? "selectAll:" : name.lowercased() + ":"),
        keyEquivalent: key)
    }
    let e = NSMenuItem()
    menu.addItem(e)
    e.submenu = edit
    let history = NSMenu(title: "Go")
    history.addItem(withTitle: "All Threads", action: #selector(allThreads(_:)), keyEquivalent: "[")
      .target = self
    history.addItem(
      withTitle: "Reopen Thread", action: #selector(nextThread(_:)), keyEquivalent: "]"
    ).target = self
    let g = NSMenuItem()
    menu.addItem(g)
    g.submenu = history
    NSApp.mainMenu = menu
    let config = WKWebViewConfiguration()
    config.websiteDataStore = .nonPersistent()
    config.userContentController.add(self, name: "counts")
    view = WKWebView(frame: .zero, configuration: config)
    let frame = NSScreen.main?.visibleFrame ?? NSMakeRect(0, 0, 1100, 800)
    window = NSWindow(
      contentRect: NSMakeRect(0, 0, min(1130, frame.width - 32), min(860, frame.height - 54)),
      styleMask: [.titled, .closable, .resizable, .miniaturizable], backing: .buffered, defer: false
    )
    window.title = "Token Tracker"
    window.minSize = NSMakeSize(860, 560)
    window.contentView = view
    window.center()
    window.setFrameAutosaveName("TokenTracker")
    window.makeKeyAndOrderFront(nil)
    mouseMonitor = NSEvent.addLocalMonitorForEvents(matching: [.otherMouseDown, .otherMouseUp]) {
      [weak self] event in
      guard let self = self, event.window === self.window,
        let direction = Helper.navigationButton(event)
      else { return event }
      if event.type == .otherMouseDown { self.navigate(direction) }
      return nil
    }
    worker.executableURL = URL(fileURLWithPath: "/usr/bin/python3")
    let demo = CommandLine.arguments.contains("--demo")
    worker.arguments =
      ["-E", "-s", "-B", root.appendingPathComponent("pulse.py").path] + (demo ? ["--demo"] : [])
    if demo { window.title = "Token Tracker · Demo" }
    worker.standardInput = input
    worker.standardOutput = output
    do {
      try worker.run()
      view.loadFileURL(root.appendingPathComponent("view.html"), allowingReadAccessTo: root)
    } catch {
      NSAlert(error: error).runModal()
      NSApp.terminate(nil)
    }
  }
  func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }
  func applicationWillTerminate(_ notification: Notification) {
    if let monitor = mouseMonitor { NSEvent.removeMonitor(monitor) }
    try? input.fileHandleForWriting.close()
  }
  func userContentController(
    _ controller: WKUserContentController, didReceive message: WKScriptMessage
  ) {
    guard message.frameInfo.isMainFrame, let mode = message.body as? String,
      ["current", "hour", "day", "week", "month", "all"].contains(mode)
        || (mode.hasPrefix("p:") && !mode.contains("\n"))
    else { return }
    queue.async { [self] in
      var result = Data()
      if worker.isRunning {
        try? input.fileHandleForWriting.write(contentsOf: Data((mode + "\n").utf8))
        repeat {
          let chunk = output.fileHandleForReading.availableData
          if chunk.isEmpty { break }
          result.append(chunk)
        } while result.last != 10
      }
      let data = String(data: result, encoding: .utf8) ?? ""
      DispatchQueue.main.async { [self] in
        view.callAsyncJavaScript(
          "window.accept(period, payload)", arguments: ["period": mode, "payload": data], in: nil,
          in: .page
        ) { _ in
          if CommandLine.arguments.contains("--demo"), !self.captured,
            let index = CommandLine.arguments.firstIndex(of: "--snapshot"),
            index + 1 < CommandLine.arguments.count
          {
            self.captured = true
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.5) {
              self.view.takeSnapshot(with: nil) { img, _ in
                if let tiff = img?.tiffRepresentation,
                  let png = NSBitmapImageRep(data: tiff)?.representation(
                    using: .png, properties: [:])
                {
                  try? png.write(to: URL(fileURLWithPath: CommandLine.arguments[index + 1]))
                }
              }
            }
          }
        }
      }
    }
  }
}
let delegate = Helper()
NSApplication.shared.delegate = delegate
NSApp.setActivationPolicy(.regular)
NSApp.run()
