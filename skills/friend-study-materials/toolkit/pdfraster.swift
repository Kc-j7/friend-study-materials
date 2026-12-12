import Foundation
import PDFKit
import AppKit

// usage: pdfraster <in.pdf> <out-prefix> [pages 1,2,5] [scale]
let args = CommandLine.arguments
guard args.count >= 3 else { FileHandle.standardError.write("usage: pdfraster in.pdf outprefix [pages] [scale]\n".data(using:.utf8)!); exit(2) }
let doc = PDFDocument(url: URL(fileURLWithPath: args[1]))!
let prefix = args[2]
let pagesArg = args.count > 3 ? args[3] : "1"
let scale = args.count > 4 ? Double(args[4]) ?? 2.0 : 2.0
var want: [Int] = []
for part in pagesArg.split(separator: ",") {
    if let n = Int(part) { want.append(n) } else if part.contains("-") {
        let ab = part.split(separator: "-"); if ab.count == 2, let a = Int(ab[0]), let b = Int(ab[1]) { want += Array(a...b) }
    }
}
if want.isEmpty { want = Array(1...min(doc.pageCount, 3)) }
print("pages=\(doc.pageCount)")
for p in want {
    guard let page = doc.page(at: p-1) else { continue }
    let box = page.bounds(for: .mediaBox)
    let w = Int(box.width * scale), h = Int(box.height * scale)
    // 白底 + 尽量高的清晰度（PDF 本身矢量，缩放绘制即锐利）
    let img = NSImage(size: NSSize(width: w, height: h))
    img.lockFocus()
    NSColor.white.setFill(); NSRect(x: 0, y: 0, width: w, height: h).fill()
    let ctx = NSGraphicsContext.current!.cgContext
    ctx.saveGState()
    ctx.scaleBy(x: CGFloat(scale), y: CGFloat(scale))
    page.draw(with: .mediaBox, to: ctx)
    ctx.restoreGState()
    img.unlockFocus()
    let tiff = img.tiffRepresentation!
    let rep = NSBitmapImageRep(data: tiff)!
    let png = rep.representation(using: .png, properties: [:])!
    let out = "\(prefix)-\(p).png"
    try! png.write(to: URL(fileURLWithPath: out))
    print("wrote \(out) \(w)x\(h)")
}
