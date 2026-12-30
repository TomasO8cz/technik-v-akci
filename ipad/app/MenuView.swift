import SwiftUI
import UniformTypeIdentifiers

struct MenuView: View {
    @EnvironmentObject var store: Store
    @EnvironmentObject var game: GameController
    @State private var importing = false

    var body: some View {
        NavigationStack {
            VStack(spacing: 18) {
                Spacer()
                Text("Technik v akci")
                    .font(.system(size: 64, weight: .heavy, design: .rounded))
                    .foregroundStyle(.orange)
                Text("Elektrotechnika v ulicích celého Brna")
                    .font(.title3)
                    .foregroundStyle(.secondary)
                    .padding(.bottom, 20)

                if !store.missingFiles.isEmpty {
                    Text("Soubory hry se do aplikace nedostaly (chybí \(store.missingFiles.joined(separator: ", "))).\nRozbal TechnikVAkci-data.zip a vyber z něj složku „Resources“.")
                        .multilineTextAlignment(.center)
                    Button { importing = true } label: { label("Vybrat složku Resources", "square.and.arrow.down") }
                        .buttonStyle(.borderedProminent)
                } else {
                    Button { game.show() } label: { label(store.hasProgress || game.loaded ? "Pokračovat" : "Hrát", "play.fill") }
                        .buttonStyle(.borderedProminent)
                    NavigationLink { ChaptersView() } label: { label("Kapitoly", "list.number") }
                    NavigationLink { StatsView() } label: { label("Statistiky", "chart.bar.fill") }
                    NavigationLink { SettingsView() } label: { label("Nastavení", "gearshape.fill") }
                    NavigationLink { HelpView() } label: { label("Ovládání", "hand.tap.fill") }
                }
                Spacer()
                Text("Učivo před výukou zkontroluje učitel. Neoficiální vzdělávací hra, nesouvisí s DPMB ani městem Brnem.")
                    .font(.footnote)
                    .foregroundStyle(.secondary)
            }
            .buttonStyle(.bordered)
            .controlSize(.large)
            .padding()
            .frame(maxWidth: .infinity, maxHeight: .infinity)
            .background(LinearGradient(colors: [Color(red: 0.10, green: 0.16, blue: 0.25), Color(red: 0.04, green: 0.06, blue: 0.09)],
                                       startPoint: .top, endPoint: .bottom).ignoresSafeArea())
        }
        .fileImporter(isPresented: $importing, allowedContentTypes: [.folder]) { result in
            do { try store.importData(from: result.get()) } catch { game.errorText = "Tohle není složka „Resources“ se soubory hry." }
        }
    }

    private func label(_ title: String, _ icon: String) -> some View {
        Label(title, systemImage: icon).frame(width: 280)
    }
}

struct ChaptersView: View {
    @EnvironmentObject var store: Store
    @EnvironmentObject var game: GameController

    var body: some View {
        ScrollView {
            LazyVGrid(columns: [GridItem(.adaptive(minimum: 280), spacing: 14)], spacing: 14) {
                ForEach(store.chapters) { chapter in
                    Button { game.show(chapter: chapter, store: store) } label: { card(chapter) }
                        .buttonStyle(.plain)
                }
            }
            .padding()
        }
        .navigationTitle("Kapitoly")
    }

    private func card(_ chapter: Chapter) -> some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack {
                Text("\(chapter.poradi). \(chapter.cast)").font(.caption).foregroundStyle(.orange)
                Spacer()
                if store.isComplete(chapter) { Image(systemName: "checkmark.seal.fill").foregroundStyle(.green) }
            }
            Text(chapter.nazev).font(.headline)
            Text(chapter.tema).font(.subheadline).foregroundStyle(.secondary)
            Spacer(minLength: 0)
            ProgressView(value: Double(store.doneMissions(in: chapter)), total: Double(max(1, chapter.mise.count)))
        }
        .padding()
        .frame(maxWidth: .infinity, minHeight: 130, alignment: .leading)
        .background(.white.opacity(0.07), in: RoundedRectangle(cornerRadius: 16))
        .contentShape(Rectangle())
    }
}

struct HelpView: View {
    var body: some View {
        List {
            row("dpad", "Levý joystick", "chůze a řízení")
            row("hand.draw", "Tažení po obrazovce", "rozhlížení")
            row("arrow.up.left.and.arrow.down.right", "Dva prsty", "přiblížení kamery")
            row("hand.tap", "Tlačítko „použít“", "nastoupit, vystoupit, mluvit")
            row("map", "Malá mapa vlevo", "velká mapa a navigace")
            row("gamecontroller", "Herní ovladač a klávesnice", "fungují také")
        }
        .navigationTitle("Ovládání")
    }

    private func row(_ icon: String, _ title: String, _ detail: String) -> some View {
        Label { VStack(alignment: .leading) { Text(title); Text(detail).font(.caption).foregroundStyle(.secondary) } }
            icon: { Image(systemName: icon) }
    }
}
