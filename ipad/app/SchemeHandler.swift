import WebKit

/// Podává hru z balíčku aplikace na adrese technik://hra/ (stránka, kód, data a uložený postup).
final class SchemeHandler: NSObject, WKURLSchemeHandler {
    private let store: Store
    init(store: Store) { self.store = store }

    func webView(_ webView: WKWebView, start task: WKURLSchemeTask) {
        guard let url = task.request.url else { return }
        let path = String(url.path.drop(while: { $0 == "/" }))
        var body: Data?
        if path == "save.json" {
            body = Data(store.json.utf8)
        } else if path.hasPrefix("data/"), let folder = store.dataFolder {
            body = try? Data(contentsOf: folder.appendingPathComponent(url.lastPathComponent), options: .mappedIfSafe)
        } else if ["index.html", "boot.js", "app.js"].contains(path) {
            body = try? Data(contentsOf: Store.webRoot.appendingPathComponent(path))
        }
        let type = path.hasSuffix(".html") ? "text/html; charset=utf-8"
            : path.hasSuffix(".js") ? "text/javascript; charset=utf-8" : "application/octet-stream"
        let response = HTTPURLResponse(url: url, statusCode: body == nil ? 404 : 200, httpVersion: "HTTP/1.1",
                                       headerFields: ["Content-Type": type, "Content-Length": "\(body?.count ?? 0)",
                                                      "Cache-Control": "no-store"])!
        task.didReceive(response)
        task.didReceive(body ?? Data())
        task.didFinish()
    }

    func webView(_ webView: WKWebView, stop task: WKURLSchemeTask) {}
}
