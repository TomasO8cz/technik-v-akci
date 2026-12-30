import SwiftUI
import WebKit

struct SharedFile: Identifiable {
    let url: URL
    var id: String { url.path }
}

/// Drží jedno webové zobrazení s hrou, aby se po návratu z nabídky nemusela načítat znovu.
final class GameController: NSObject, ObservableObject {
    @Published var visible = false
    @Published var loaded = false
    @Published var generation = 0
    @Published var sharedFile: SharedFile?
    @Published var errorText: String?

    private var view: WKWebView?
    private weak var store: Store?
    private var timer: Timer?
    private var downloadTarget: URL?

    func webView(store: Store) -> WKWebView {
        if let view { return view }
        self.store = store
        let configuration = WKWebViewConfiguration()
        configuration.setURLSchemeHandler(SchemeHandler(store: store), forURLScheme: "technik")
        configuration.userContentController.add(WeakHandler(self), name: "app")
        configuration.allowsInlineMediaPlayback = true
        configuration.mediaTypesRequiringUserActionForPlayback = []
        let web = WKWebView(frame: .zero, configuration: configuration)
        web.navigationDelegate = self
        web.isOpaque = false
        web.backgroundColor = .black
        web.scrollView.isScrollEnabled = false
        web.scrollView.bounces = false
        web.scrollView.contentInsetAdjustmentBehavior = .never
        web.allowsLinkPreview = false
        #if DEBUG
        web.isInspectable = true
        #endif
        web.load(URLRequest(url: URL(string: "technik://hra/index.html")!))
        view = web
        return web
    }

    func show() {
        visible = true
        UIApplication.shared.isIdleTimerDisabled = true
        resume()
    }

    func show(chapter: Chapter, store: Store) {
        if view != nil && loaded {
            run("""
                G.save.kapitola = chapter; G.presun(x + 4, z, name); G.mise.zacni(false);
                """, ["chapter": chapter.id, "x": chapter.x, "z": chapter.z, "name": chapter.nazev])
        } else {
            discard()
            store.preselect(chapter)
        }
        show()
    }

    func hide() {
        pause()
        visible = false
        UIApplication.shared.isIdleTimerDisabled = false
        store?.flush()
    }

    func pause() {
        timer?.invalidate()
        timer = nil
        run("""
            if (window.G) {
                if (G.hrac && G.hrac.rezim !== 'mhd') G.hrac.uloz();
                G.pauza = true; G.audio?.ctx?.suspend();
            }
            dispatchEvent(new Event('pagehide'));
            """)
    }

    func resume() {
        run("if (window.G) { G.pauza = false; G.audio?.ctx?.resume(); }")
        timer?.invalidate()
        timer = Timer.scheduledTimer(withTimeInterval: 5, repeats: true) { [weak self] _ in
            guard let self, self.visible, self.loaded else { return }
            self.store?.playSeconds += 5
        }
    }

    /// Zahodí načtenou hru; příště se načte znovu z uloženého postupu.
    func discard() {
        view?.stopLoading()
        view?.configuration.userContentController.removeAllScriptMessageHandlers()
        view = nil
        loaded = false
        generation += 1
    }

    func apply(_ key: String, _ value: Any) {
        guard loaded else { return }
        run("""
            G.save.nast[key] = value; G.velikost(); G.audio.hlasitost();
            """, ["key": key, "value": value])
    }

    private func run(_ script: String, _ arguments: [String: Any] = [:]) {
        view?.callAsyncJavaScript(script, arguments: arguments, in: nil, in: .page, completionHandler: nil)
    }
}

extension GameController: WKScriptMessageHandler {
    func userContentController(_ controller: WKUserContentController, didReceive message: WKScriptMessage) {
        guard message.webView === view, let body = message.body as? [String: Any], let type = body["typ"] as? String else { return }
        switch type {
        case "save": store?.setJSON(body["json"] as? String ?? "")
        case "menu": hide()
        case "nacteno": loaded = true
        case "chyba": errorText = body["text"] as? String
        default: print(body)
        }
    }
}

extension GameController: WKNavigationDelegate, WKDownloadDelegate {
    func webViewWebContentProcessDidTerminate(_ webView: WKWebView) {
        discard()
        hide()
        errorText = "iPadu došla paměť a hra se zavřela. Postup je uložený. Zkus v Nastavení úspornou grafiku."
    }

    func webView(_ webView: WKWebView, decidePolicyFor navigationAction: WKNavigationAction,
                 decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        decisionHandler(navigationAction.shouldPerformDownload ? .download : .allow)
    }

    func webView(_ webView: WKWebView, navigationAction: WKNavigationAction, didBecome download: WKDownload) {
        download.delegate = self
    }

    func download(_ download: WKDownload, decideDestinationUsing response: URLResponse, suggestedFilename: String,
                  completionHandler: @escaping (URL?) -> Void) {
        let target = FileManager.default.temporaryDirectory.appendingPathComponent(suggestedFilename)
        try? FileManager.default.removeItem(at: target)
        downloadTarget = target
        completionHandler(target)
    }

    func downloadDidFinish(_ download: WKDownload) {
        if let downloadTarget { sharedFile = SharedFile(url: downloadTarget) }
    }
}

/// WKUserContentController drží handler silně, tohle brání zacyklení v paměti.
final class WeakHandler: NSObject, WKScriptMessageHandler {
    weak var target: WKScriptMessageHandler?
    init(_ target: WKScriptMessageHandler) { self.target = target }
    func userContentController(_ controller: WKUserContentController, didReceive message: WKScriptMessage) {
        target?.userContentController(controller, didReceive: message)
    }
}
