import Foundation
import Combine

struct Chapter: Decodable, Identifiable {
    let id: String
    let poradi: Int
    let nazev: String
    let tema: String
    let cast: String
    let mise: [String]
    let x: Double
    let z: Double
}

struct Answer: Identifiable {
    let id: Int
    let date: Date
    let chapter: String
    let correct: Bool
}

/// Postup hráče (stejný JSON, jaký hra ukládá) a data pro nativní obrazovky.
final class Store: ObservableObject {
    static let documents = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
    static let webRoot = Bundle.module.url(forResource: "Web", withExtension: nil)!

    @Published private(set) var save: [String: Any] = [:]
    @Published private(set) var dataFolder: URL?

    let chapters: [Chapter]
    private let saveFile = Store.documents.appendingPathComponent("postup.json")
    private(set) var json = ""

    init() {
        let list = Store.webRoot.appendingPathComponent("kapitoly.json")
        chapters = (try? JSONDecoder().decode([Chapter].self, from: Data(contentsOf: list))) ?? []
        if let text = try? String(contentsOf: saveFile, encoding: .utf8) { setJSON(text, write: false) }
        findData()
    }

    // MARK: data hry (přibalená, nebo naimportovaná ze Souborů)
    private func findData() {
        let candidates = [Store.webRoot.appendingPathComponent("data"), Store.documents.appendingPathComponent("data")]
        dataFolder = candidates.first { FileManager.default.fileExists(atPath: $0.appendingPathComponent("city").path) }
    }

    func importData(from folder: URL) throws {
        let access = folder.startAccessingSecurityScopedResource()
        defer { if access { folder.stopAccessingSecurityScopedResource() } }
        guard FileManager.default.fileExists(atPath: folder.appendingPathComponent("city").path) else {
            throw CocoaError(.fileNoSuchFile)
        }
        let target = Store.documents.appendingPathComponent("data")
        try? FileManager.default.removeItem(at: target)
        try FileManager.default.copyItem(at: folder, to: target)
        findData()
    }

    // MARK: postup
    func setJSON(_ text: String, write: Bool = true) {
        json = text
        save = (try? JSONSerialization.jsonObject(with: Data(text.utf8))) as? [String: Any] ?? [:]
        if write { flush() }
    }

    func flush() {
        try? Data(json.utf8).write(to: saveFile, options: .atomic)
    }

    private func update(_ change: (inout [String: Any]) -> Void) {
        var copy = save
        change(&copy)
        guard let data = try? JSONSerialization.data(withJSONObject: copy), let text = String(data: data, encoding: .utf8) else { return }
        setJSON(text)
    }

    func reset() {
        setJSON("")
    }

    func setting(_ key: String, _ fallback: Double) -> Double {
        let settings = save["nast"] as? [String: Any]
        return (settings?[key] as? NSNumber)?.doubleValue ?? fallback
    }

    func textSetting(_ key: String, _ fallback: String) -> String {
        (save["nast"] as? [String: Any])?[key] as? String ?? fallback
    }

    func setSetting(_ key: String, _ value: Any) {
        update { s in
            var settings = s["nast"] as? [String: Any] ?? [:]
            settings[key] = value
            s["nast"] = settings
        }
    }

    /// Vybere kapitolu ještě před spuštěním hry: hráč se objeví kousek od první zakázky.
    func preselect(_ chapter: Chapter) {
        update { s in
            s["kapitola"] = chapter.id
            s["poloha"] = [chapter.x + 4, chapter.z, 0]
        }
    }

    // MARK: statistiky
    /// Odehraný čas měří sama hra (statistiky a úspěchy), tady se jen sčítá.
    var playSeconds: Double {
        let stat = save["stat"] as? [String: Any]
        let times = stat?["cas"] as? [String: Any] ?? [:]
        return times.values.reduce(0) { $0 + (($1 as? NSNumber)?.doubleValue ?? 0) }
    }
    var achievementCount: Int { (save["uspechy"] as? [String: Any])?.count ?? 0 }
    var hasProgress: Bool { save["poloha"] is [Any] }
    var money: Int { (save["penize"] as? NSNumber)?.intValue ?? 0 }
    var skinCount: Int { (save["skiny"] as? [Any])?.count ?? 2 }
    var cardCount: Int { (save["karty"] as? [String: Any])?.count ?? 0 }
    private var done: [String: Any] { save["hotovo"] as? [String: Any] ?? [:] }
    var missionCount: Int { chapters.reduce(0) { $0 + $1.mise.count } }
    var doneMissions: Int { chapters.reduce(0) { $0 + doneMissions(in: $1) } }
    func doneMissions(in chapter: Chapter) -> Int { chapter.mise.filter { done[$0] != nil }.count }

    func examScore(_ chapter: Chapter) -> Int? {
        let chapters = save["kapitoly"] as? [String: Any]
        let state = chapters?[chapter.id] as? [String: Any]
        return (state?["zkouska"] as? NSNumber)?.intValue
    }

    func isComplete(_ chapter: Chapter) -> Bool {
        doneMissions(in: chapter) == chapter.mise.count && (examScore(chapter) ?? 0) > 0
    }

    var completedChapters: Int { chapters.filter(isComplete).count }

    var answers: [Answer] {
        let raw = save["odpovedi"] as? [[Any]] ?? []
        let names = Dictionary(uniqueKeysWithValues: chapters.map { ($0.id, "\($0.poradi). \($0.nazev)") })
        return raw.enumerated().compactMap { index, row in
            guard row.count >= 4, let time = row[0] as? NSNumber, let ok = row[3] as? NSNumber else { return nil }
            let chapter = row[1] as? String ?? ""
            return Answer(id: index, date: Date(timeIntervalSince1970: time.doubleValue / 1000),
                          chapter: names[chapter] ?? chapter, correct: ok.intValue != 0)
        }
    }
}
