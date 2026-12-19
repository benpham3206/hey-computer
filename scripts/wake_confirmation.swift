import AppKit

let app = NSApplication.shared
app.setActivationPolicy(.accessory)

guard let screen = NSScreen.screens.first(where: { NSMouseInRect(NSEvent.mouseLocation, $0.frame, false) })
    ?? NSScreen.main else { exit(1) }

let frame = screen.visibleFrame
let size = NSSize(width: 236, height: 48)
let panel = NSPanel(
    contentRect: NSRect(x: frame.midX - size.width / 2, y: frame.minY + 32,
                        width: size.width, height: size.height),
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

let view = NSView(frame: NSRect(origin: .zero, size: size))
view.wantsLayer = true
view.layer?.cornerRadius = 14
view.layer?.backgroundColor = NSColor(white: 0.12, alpha: 0.96).cgColor
view.layer?.borderWidth = 1
view.layer?.borderColor = NSColor(white: 1, alpha: 0.20).cgColor
let label = NSTextField(labelWithString: "Hey Computer heard")
label.font = .systemFont(ofSize: 14, weight: .semibold)
label.textColor = .white
label.alignment = .center
label.sizeToFit()
label.frame = NSRect(x: 0, y: (size.height - label.frame.height) / 2,
                     width: size.width, height: label.frame.height)
view.addSubview(label)
panel.contentView = view
panel.orderFrontRegardless()
RunLoop.main.run(until: Date(timeIntervalSinceNow: 1.6))
panel.orderOut(nil)
