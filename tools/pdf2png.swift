// Usage: pdf2png <input.pdf> <output-prefix> [width-px]
// Writes <prefix>-1.png, <prefix>-2.png ... one PNG per PDF page, for visual checks.
import AppKit
import PDFKit

let a = CommandLine.arguments
guard a.count >= 3, let doc = PDFDocument(url: URL(fileURLWithPath: a[1])) else { print("usage: pdf2png in.pdf prefix [width]"); exit(2) }
let width = a.count > 3 ? CGFloat(Double(a[3]) ?? 1000) : 1000
for i in 0..<doc.pageCount {
    guard let page = doc.page(at: i) else { continue }
    let box = page.bounds(for: .mediaBox)
    let size = CGSize(width: width, height: width * box.height / box.width)
    let img = page.thumbnail(of: size, for: .mediaBox)
    guard let tiff = img.tiffRepresentation, let rep = NSBitmapImageRep(data: tiff),
          let png = rep.representation(using: .png, properties: [:]) else { continue }
    try? png.write(to: URL(fileURLWithPath: "\(a[2])-\(i + 1).png"))
}
print("wrote \(doc.pageCount) png(s)")
