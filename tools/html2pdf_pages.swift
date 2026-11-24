// Usage: html2pdf_pages <input.html> <output.pdf>
// Renders every <div class="page"> (fixed A4 height) from a local HTML file with WebKit and merges the pages
// into one multi-page vector PDF. Prints, per page, whether the content overflows its page.
import AppKit
import WebKit
import PDFKit

let args = CommandLine.arguments
guard args.count == 3 else { print("usage: html2pdf_pages in.html out.pdf"); exit(2) }
let input = URL(fileURLWithPath: args[1])
let output = URL(fileURLWithPath: args[2])

let zoom: CGFloat = 595.276 / 793.7      // CSS px -> PDF points (A4 width is 793.7 CSS px)
let pw: CGFloat = 595.276, ph: CGFloat = 841.89

final class Renderer: NSObject, WKNavigationDelegate {
    let web: WKWebView
    let merged = PDFDocument()
    var pages = 0
    init(frame: NSRect) {
        web = WKWebView(frame: frame, configuration: WKWebViewConfiguration())
        super.init()
        web.navigationDelegate = self
        web.pageZoom = zoom
    }
    func webView(_ w: WKWebView, didFinish navigation: WKNavigation!) {
        DispatchQueue.main.asyncAfter(deadline: .now() + 1.0) {
            // Where does each page's real content end (ignoring the absolutely positioned footer)?
            let js = "JSON.stringify([...document.querySelectorAll('.page')].map(p => { const top = p.getBoundingClientRect().top; let b = 0; for (const c of p.children) { if (c.classList.contains('foot')) continue; b = Math.max(b, c.getBoundingClientRect().bottom - top); } return [p.id, Math.round(b), Math.round(p.clientHeight - 60.5)]; }))"
            w.evaluateJavaScript(js) { res, _ in
                guard let s = res as? String, let data = s.data(using: .utf8),
                      let arr = try? JSONSerialization.jsonObject(with: data) as? [[Any]], !arr.isEmpty else {
                    print("no .page elements found"); exit(1)
                }
                self.pages = arr.count
                var overflow = false
                for a in arr {
                    let id = a[0] as? String ?? "?"
                    let sh = (a[1] as? NSNumber)?.intValue ?? 0, ch = (a[2] as? NSNumber)?.intValue ?? 0
                    if sh > ch { overflow = true }
                    print("\(id): content ends at \(sh)px, limit \(ch)px -> " + (sh > ch ? "OVERFLOW by \(sh - ch)px" : "ok, \(ch - sh)px free"))
                }
                if overflow { print("WARNING: at least one page overflows (its tail is clipped)") }
                self.capture(0)
            }
        }
    }
    func capture(_ i: Int) {
        if i >= pages {
            if merged.write(to: output) { print("ok pages=\(merged.pageCount)"); exit(0) }
            print("write failed"); exit(1)
        }
        let cfg = WKPDFConfiguration()
        cfg.rect = CGRect(x: 0, y: CGFloat(i) * ph, width: pw, height: ph)
        web.createPDF(configuration: cfg) { r in
            switch r {
            case .success(let d):
                if let doc = PDFDocument(data: d), let pg = doc.page(at: 0) { self.merged.insert(pg, at: self.merged.pageCount) }
                self.capture(i + 1)
            case .failure(let e):
                print("pdf failed on page \(i + 1): \(e)"); exit(1)
            }
        }
    }
    func webView(_ w: WKWebView, didFail n: WKNavigation!, withError e: Error) { print("load failed: \(e)"); exit(1) }
    func webView(_ w: WKWebView, didFailProvisionalNavigation n: WKNavigation!, withError e: Error) { print("load failed: \(e)"); exit(1) }
}

let app = NSApplication.shared
app.setActivationPolicy(.prohibited)
let frame = NSRect(x: 0, y: 0, width: pw, height: ph)
let window = NSWindow(contentRect: frame, styleMask: [.borderless], backing: .buffered, defer: false)
let r = Renderer(frame: frame)
window.contentView!.addSubview(r.web)
r.web.loadFileURL(input, allowingReadAccessTo: input.deletingLastPathComponent())
DispatchQueue.main.asyncAfter(deadline: .now() + 60) { print("timeout"); exit(3) }
app.run()
