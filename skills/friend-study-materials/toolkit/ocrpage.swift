// ocrpage.swift — 离线 OCR 单页 + 左侧像素颜色统计（答案圆标识别）
// 编译: swiftc -O -module-cache-path /tmp/swift-cache ocrpage.swift -o bin/ocrpage
// 用法: ocrpage <file.pdf|file.png> [pageIndex=1] [--json] [--selftest]
import Foundation
import PDFKit
import Vision
import AppKit

let args = CommandLine.arguments

func fail(_ msg: String, _ code: Int32) -> Never {
    FileHandle.standardError.write((msg + "\n").data(using: .utf8)!)
    exit(code)
}

guard args.count >= 2 else { fail("usage: ocrpage <pdf|png> [page] [--json] [--selftest]", 64) }
let path = args[1]
var pageIndex = 1
var dumpJSON = false
var selfTest = false
var savePath: String? = nil
for a in args.dropFirst(2) {
    if a == "--json" { dumpJSON = true }
    else if a == "--selftest" { selfTest = true }
    else if a.hasSuffix(".png") { savePath = a }
    else if let n = Int(a) { pageIndex = n }
}

// ---------- 1. 载入页面为 CGImage ----------
func renderPDFPage(_ p: String, _ idx: Int) -> CGImage? {
    guard let doc = PDFDocument(url: URL(fileURLWithPath: p)) else { return nil }
    guard idx >= 1, idx <= doc.pageCount, let page = doc.page(at: idx - 1) else { return nil }
    let rect = page.bounds(for: .mediaBox)
    let scale: CGFloat = 2.0
    let w = max(1, Int(rect.width * scale)), h = max(1, Int(rect.height * scale))
    let cs = CGColorSpaceCreateDeviceRGB()
    guard let ctx = CGContext(data: nil, width: w, height: h, bitsPerComponent: 8,
                              bytesPerRow: w * 4, space: cs,
                              bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue) else { return nil }
    ctx.setFillColor(CGColor(red: 1, green: 1, blue: 1, alpha: 1))
    ctx.fill(CGRect(x: 0, y: 0, width: CGFloat(w), height: CGFloat(h)))
    ctx.scaleBy(x: scale, y: scale)
    ctx.translateBy(x: -rect.origin.x, y: -rect.origin.y)
    page.draw(with: .mediaBox, to: ctx)
    return ctx.makeImage()
}

func loadImage() -> CGImage? {
    if path.lowercased().hasSuffix(".pdf") { return renderPDFPage(path, pageIndex) }
    guard let img = NSImage(contentsOfFile: path) else { return nil }
    var rect = CGRect(origin: .zero, size: img.size)
    return img.cgImage(forProposedRect: &rect, context: nil, hints: nil)
}

guard let cg = loadImage() else { fail("cannot load image/page: \(path) p\(pageIndex)", 65) }
let W = cg.width, H = cg.height

// ---------- 2. 取像素缓冲 ----------
var pixels = [UInt8](repeating: 255, count: W * H * 4)
let cs = CGColorSpaceCreateDeviceRGB()
pixels.withUnsafeMutableBytes { buf in
    if let ctx = CGContext(data: buf.baseAddress, width: W, height: H, bitsPerComponent: 8,
                           bytesPerRow: W * 4, space: cs,
                           bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue) {
        ctx.draw(cg, in: CGRect(x: 0, y: 0, width: CGFloat(W), height: CGFloat(H)))
    }
}

// CGContext 位图内存首行对应图像顶部（已在 selftest 中验证）
@inline(__always) func rgb(_ nx: Double, _ ny: Double) -> (Int, Int, Int) {
    let x = min(W - 1, max(0, Int(nx * Double(W))))
    let y = min(H - 1, max(0, Int(ny * Double(H))))
    let i = (y * W + x) * 4
    return (Int(pixels[i]), Int(pixels[i + 1]), Int(pixels[i + 2]))
}

if let sp = savePath {
    let rep = NSBitmapImageRep(cgImage: cg)
    if let png = rep.representation(using: .png, properties: [:]) {
        try? png.write(to: URL(fileURLWithPath: sp)); print("saved \(sp) \(W)x\(H)")
    } else { print("save failed") }
    exit(0)
}

if selfTest {
    print("size=\(W)x\(H) tl=\(rgb(0.05, 0.05)) bl=\(rgb(0.05, 0.95)) tr=\(rgb(0.95, 0.05)) br=\(rgb(0.95, 0.95))")
    exit(0)
}

// ---------- 3. Vision OCR ----------
let req = VNRecognizeTextRequest()
req.recognitionLevel = .accurate
req.recognitionLanguages = ["zh-Hans", "en-US"]
req.usesLanguageCorrection = true
let handler = VNImageRequestHandler(cgImage: cg, options: [:])
do { try handler.perform([req]) } catch {
    fail("vision failed: \(error) (若为 -6662，需在沙盒外运行该二进制)", 66)
}
let obs = req.results ?? []

struct Line { var text: String; var x: Double; var top: Double; var w: Double; var h: Double }
var lines: [Line] = []
for o in obs {
    guard let c = o.topCandidates(1).first else { continue }
    let bb = o.boundingBox
    lines.append(Line(text: c.string, x: Double(bb.minX), top: 1.0 - Double(bb.maxY),
                      w: Double(bb.width), h: Double(bb.height)))
}
lines.sort { ($0.top, $0.x) < ($1.top, $1.x) }

// ---------- 4. 每行左侧颜色统计 ----------
func isBlue(_ r: Int, _ g: Int, _ b: Int) -> Bool { b >= 180 && (b - r) >= 55 && g >= 90 && r <= 145 }
func isGreen(_ r: Int, _ g: Int, _ b: Int) -> Bool { g >= 150 && (g - r) >= 35 && (g - b) >= 35 }
func isRed(_ r: Int, _ g: Int, _ b: Int) -> Bool { r >= 180 && (r - g) >= 60 && (r - b) >= 60 }

var out: [[String: Any]] = []
for ln in lines {
    let x0 = max(0.0, ln.x - 0.085), x1 = min(1.0, ln.x + 0.008)
    let y0 = max(0.0, ln.top), y1 = min(1.0, ln.top + ln.h)
    var cb = 0, cgN = 0, cr = 0, n = 0
    var sr = 0, sg = 0, sb = 0
    var yy = y0
    while yy < y1 {
        var xx = x0
        while xx < x1 {
            let (r, g, b) = rgb(xx, yy)
            n += 1; sr += r; sg += g; sb += b
            if isBlue(r, g, b) { cb += 1 }
            if isGreen(r, g, b) { cgN += 1 }
            if isRed(r, g, b) { cr += 1 }
            xx += 1.0 / Double(W)
        }
        yy += 1.0 / Double(H)
    }
    let blue = n > 0 && Double(cb) / Double(n) > 0.05
    let green = n > 0 && Double(cgN) / Double(n) > 0.05
    let red = n > 0 && Double(cr) / Double(n) > 0.05
    out.append(["text": ln.text, "x": ln.x, "top": ln.top, "w": ln.w, "h": ln.h,
                "blue": blue, "green": green, "red": red,
                "n": n, "mean": n > 0 ? [sr / n, sg / n, sb / n] : [0, 0, 0]])
}

if dumpJSON {
    let d = try! JSONSerialization.data(withJSONObject: ["page": pageIndex, "w": W, "h": H, "lines": out], options: [])
    print(String(data: d, encoding: .utf8)!)
} else {
    print("page \(pageIndex): \(W)x\(H), \(out.count) lines")
    for o in out {
        let mark = (o["blue"] as! Bool) ? "B" : ((o["green"] as! Bool) ? "G" : ((o["red"] as! Bool) ? "R" : "."))
        print("[\(mark)] \(String(format: "%.3f", o["top"] as! Double))  \(o["text"]!)")
    }
}
