import AppKit

struct Transcript: Decodable {
    let request: String?
    let final: Bool
}

let app = NSApplication.shared
app.setActivationPolicy(.accessory)
let panel = NSPanel(
    contentRect: .zero,
    styleMask: [.borderless, .nonactivatingPanel],
    backing: .buffered,
    defer: false
)
panel.isOpaque = false
panel.backgroundColor = .clear
panel.level = .floating
panel.collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary]
panel.ignoresMouseEvents = true
panel.hidesOnDeactivate = false

let view = NSView()
view.wantsLayer = true
view.layer?.cornerRadius = 14
view.layer?.backgroundColor = NSColor(white: 0.12, alpha: 0.96).cgColor
view.layer?.borderWidth = 1
view.layer?.borderColor = NSColor(white: 1, alpha: 0.20).cgColor

let title = NSTextField(labelWithString: "Hey Computer")
title.font = .systemFont(ofSize: 14, weight: .semibold)
title.textColor = .white
title.alignment = .center
view.addSubview(title)

let request = NSTextField(wrappingLabelWithString: "")
request.font = .systemFont(ofSize: 15)
request.textColor = NSColor(white: 0.89, alpha: 1)
request.alignment = .center
request.maximumNumberOfLines = 3
request.lineBreakMode = .byTruncatingTail
view.addSubview(request)
panel.contentView = view

var dismiss: Timer?
func show(_ transcript: Transcript) {
    dismiss?.invalidate()
    guard let text = transcript.request else {
        panel.orderOut(nil)
        return
    }
    let pointer = NSEvent.mouseLocation
    guard let screen = NSScreen.screens.first(where: { $0.frame.contains(pointer) })
        ?? NSScreen.main else { return }
    let area = screen.visibleFrame
    let hasRequest = !text.isEmpty
    let width: CGFloat = hasRequest ? min(420, area.width - 32) : 236
    let inset: CGFloat = 18
    request.stringValue = text
    let requestWidth = width - 2 * inset
    let measured = request.attributedStringValue.boundingRect(
        with: NSSize(width: requestWidth, height: 100),
        options: [.usesLineFragmentOrigin, .usesFontLeading]
    ).height
    let requestHeight = min(60, ceil(measured) + 4)
    let height: CGFloat = hasRequest ? 53 + requestHeight : 48
    panel.setFrame(NSRect(x: area.midX - width / 2, y: area.minY + 32,
                          width: width, height: height), display: false)
    title.frame = NSRect(x: inset, y: height - (hasRequest ? 32 : 34), width: requestWidth, height: 20)
    request.isHidden = !hasRequest
    request.frame = NSRect(x: inset, y: 12, width: requestWidth, height: requestHeight)
    panel.orderFrontRegardless()
    dismiss = Timer.scheduledTimer(withTimeInterval: transcript.final ? 2.4 : 4,
                                   repeats: false) { _ in
        panel.orderOut(nil)
    }
}

// EOF follows the listener exiting, including when launchd restarts it.
DispatchQueue.global(qos: .userInitiated).async {
    let decoder = JSONDecoder()
    while let line = readLine() {
        if let transcript = try? decoder.decode(Transcript.self, from: Data(line.utf8)) {
            DispatchQueue.main.async { show(transcript) }
        }
    }
    DispatchQueue.main.async { app.terminate(nil) }
}
app.run()
