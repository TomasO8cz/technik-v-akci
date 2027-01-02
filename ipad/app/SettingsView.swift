import SwiftUI

struct SettingsView: View {
    @EnvironmentObject var store: Store
    @EnvironmentObject var game: GameController
    @State private var confirmReset = false

    var body: some View {
        Form {
            Section("Obraz") {
                picker("Grafika", "kvalita", 1, [(0, "úsporná"), (1, "střední"), (2, "vysoká")])
                textPicker("Denní doba", "cas", "skutecny",
                           [("den", "den"), ("vecer", "podvečer"), ("noc", "noc"), ("skutecny", "podle hodin")])
                picker("Sníh", "snih", 1, [(1, "sněží"), (0, "nesněží")])
            }
            Section("Zvuk") {
                HStack {
                    Text("Hlasitost")
                    Slider(value: number("hlasitost", 0.8), in: 0...1)
                }
                picker("Dabing a hlášení", "hlasy", 1, [(1, "zapnuto"), (0, "vypnuto")])
            }
            Section("Město") {
                picker("Lidé na ulicích", "lide", 1, [(0, "málo"), (1, "hodně"), (2, "co nejvíc")])
                picker("Auta v provozu", "doprava", 1, [(0, "žádná"), (1, "běžný provoz"), (2, "hustý provoz")])
            }
            Section {
                Button("Smazat postup a začít znovu", role: .destructive) { confirmReset = true }
            }
        }
        .navigationTitle("Nastavení")
        .confirmationDialog("Opravdu smazat postup, peníze i skiny? Nejde to vrátit.", isPresented: $confirmReset, titleVisibility: .visible) {
            Button("Smazat", role: .destructive) {
                game.discard()
                store.reset()
            }
        }
    }

    private func number(_ key: String, _ fallback: Double) -> Binding<Double> {
        Binding(get: { store.setting(key, fallback) }, set: { store.setSetting(key, $0); game.apply(key, $0) })
    }

    private func picker(_ title: String, _ key: String, _ fallback: Int, _ options: [(Int, String)]) -> some View {
        let binding = Binding<Int>(get: { Int(store.setting(key, Double(fallback))) },
                                   set: { store.setSetting(key, $0); game.apply(key, $0) })
        return Picker(title, selection: binding) {
            ForEach(options, id: \.0) { Text($0.1).tag($0.0) }
        }
    }

    private func textPicker(_ title: String, _ key: String, _ fallback: String, _ options: [(String, String)]) -> some View {
        let binding = Binding<String>(get: { store.textSetting(key, fallback) },
                                      set: { store.setSetting(key, $0); game.apply(key, $0) })
        return Picker(title, selection: binding) {
            ForEach(options, id: \.0) { Text($0.1).tag($0.0) }
        }
    }
}
