import Foundation

/// Hledá soubory hry. Swift Playgrounds nevytváří `Bundle.module` a přibalené soubory může uložit
/// se složkami i bez nich, proto se prochází hlavní balíček, vnořené balíčky i import ze Souborů.
enum GameFiles {
    static let documents = FileManager.default.urls(for: .documentDirectory, in: .userDomainMask)[0]
    static let imported = documents.appendingPathComponent("Resources")

    /// Bez těchto souborů se hra nespustí.
    static let required = ["index.html", "boot.js", "app.js", "kapitoly.json", "city"]

    static var bundled: [URL] {
        let nested = Bundle.main.urls(forResourcesWithExtension: "bundle", subdirectory: nil) ?? []
        let bundles = [Bundle.main] + nested.compactMap { Bundle(url: $0 as URL) }
        return bundles.compactMap { $0.resourceURL }
    }

    static func find(_ name: String, in roots: [URL]) -> URL? {
        for root in roots {
            for folder in ["", "data", "Resources", "Resources/data"] {
                let file = (folder.isEmpty ? root : root.appendingPathComponent(folder)).appendingPathComponent(name)
                if FileManager.default.fileExists(atPath: file.path) { return file }
            }
        }
        return nil
    }

    static func find(_ name: String) -> URL? { find(name, in: bundled + [imported]) }

    static func missing(in roots: [URL]) -> [String] { required.filter { find($0, in: roots) == nil } }

    static var missing: [String] { missing(in: bundled + [imported]) }

    /// Zkopíruje vybranou složku „Resources“ do aplikace.
    static func importFolder(_ folder: URL) throws {
        let access = folder.startAccessingSecurityScopedResource()
        defer { if access { folder.stopAccessingSecurityScopedResource() } }
        guard missing(in: [folder]).isEmpty else { throw CocoaError(.fileNoSuchFile) }
        try? FileManager.default.removeItem(at: imported)
        try FileManager.default.copyItem(at: folder, to: imported)
    }
}
