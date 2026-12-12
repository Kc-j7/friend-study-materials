// pdfprobe.swift — 只读探测 PDF：页数、文字层、逐页字符数、首页样本
// 编译: swiftc -O -module-cache-path /tmp/swift-cache pdfprobe.swift -o bin/pdfprobe
import Foundation
import PDFKit

let args = CommandLine.arguments
guard args.count >= 2 else {
    FileHandle.standardError.write("usage: pdfprobe <file.pdf>\n".data(using: .utf8)!)
    exit(64)
}
let path = args[1]
guard let doc = PDFDocument(url: URL(fileURLWithPath: path)) else {
    FileHandle.standardError.write("cannot open pdf\n".data(using: .utf8)!)
    exit(65)
}

var perPage: [[String: Any]] = []
var total = 0
var textPages = 0
for i in 0..<doc.pageCount {
    let s = doc.page(at: i)?.string ?? ""
    let n = s.count
    total += n
    if n >= 20 { textPages += 1 }
    if i < 2000 { perPage.append(["page": i + 1, "chars": n]) }
}
var sample = ""
if let p0 = doc.page(at: 0)?.string {
    sample = String(p0.prefix(400))
}
let box = doc.page(at: 0)?.bounds(for: .mediaBox) ?? .zero
let out: [String: Any] = [
    "pages": doc.pageCount,
    "total_chars": total,
    "text_pages": textPages,
    "sample": sample,
    "isEncrypted": doc.isEncrypted,
    "isLocked": doc.isLocked,
    "page_size_pt": [Int(box.width), Int(box.height)],
    "per_page": perPage
]
let data = try! JSONSerialization.data(withJSONObject: out, options: [])
print(String(data: data, encoding: .utf8)!)
