import AppKit

let folder = URL(fileURLWithPath: "Tracker.iconset")
try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
func color(_ n: Int) -> NSColor {
  NSColor(
    srgbRed: CGFloat(n >> 16) / 255, green: CGFloat((n >> 8) & 255) / 255,
    blue: CGFloat(n & 255) / 255, alpha: 1)
}
for base in [16, 32, 128, 256, 512] {
  for factor in [1, 2] {
    let n = base * factor
    let bmp = NSBitmapImageRep(
      bitmapDataPlanes: nil, pixelsWide: n, pixelsHigh: n, bitsPerSample: 8, samplesPerPixel: 4,
      hasAlpha: true, isPlanar: false, colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
    NSGraphicsContext.saveGraphicsState()
    let ctx = NSGraphicsContext(bitmapImageRep: bmp)!
    NSGraphicsContext.current = ctx
    ctx.cgContext.scaleBy(x: CGFloat(n) / 1024, y: CGFloat(n) / 1024)
    let tile = NSBezierPath(roundedRect: NSMakeRect(100, 100, 824, 824), xRadius: 192, yRadius: 192)
    NSGraphicsContext.saveGraphicsState()
    let shadow = NSShadow()
    shadow.shadowOffset = NSMakeSize(0, -17)
    shadow.shadowBlurRadius = CGFloat(n) * 0.031
    shadow.shadowColor = NSColor.black.withAlphaComponent(0.32)
    shadow.set()
    color(0x102438).setFill()
    tile.fill()
    NSGraphicsContext.restoreGraphicsState()
    NSGradient(starting: color(0x235771), ending: color(0x07192f))!.draw(in: tile, angle: -83)
    tile.lineWidth = 7
    color(0x44778b).setStroke()
    tile.stroke()
    let ring = NSBezierPath(ovalIn: NSMakeRect(224, 224, 576, 576))
    ring.lineWidth = base <= 32 ? 65 : 48
    color(0x2ec2b7).setStroke()
    ring.stroke()
    let pulse = NSBezierPath()
    pulse.move(to: NSPoint(x: 185, y: 496))
    for (x, y) in [(357, 496), (429, 681), (544, 353), (630, 588), (680, 496), (839, 496)] {
      pulse.line(to: NSPoint(x: x, y: y))
    }
    pulse.lineCapStyle = .round
    pulse.lineJoinStyle = .round
    pulse.lineWidth = base <= 32 ? 133 : 118
    color(0x13354b).setStroke()
    pulse.stroke()
    pulse.lineWidth = base <= 32 ? 79 : 65
    color(0xadffea).setStroke()
    pulse.stroke()
    NSGraphicsContext.restoreGraphicsState()
    let name = "icon_\(base)x\(base)" + (factor == 2 ? "@2x" : "") + ".png"
    try bmp.representation(using: .png, properties: [:])!.write(
      to: folder.appendingPathComponent(name))
  }
}
