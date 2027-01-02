import SwiftUI
import AVFoundation

@main
struct TechnikApp: App {
    @StateObject private var store = Store()
    @StateObject private var game = GameController()

    init() {
        try? AVAudioSession.sharedInstance().setCategory(.playback)
    }

    var body: some Scene {
        WindowGroup {
            RootView()
                .environmentObject(store)
                .environmentObject(game)
                .preferredColorScheme(.dark)
                .tint(.orange)
        }
    }
}

struct RootView: View {
    @EnvironmentObject var store: Store
    @EnvironmentObject var game: GameController
    @Environment(\.scenePhase) private var phase

    var body: some View {
        ZStack {
            if game.visible {
                Color.black.ignoresSafeArea()
                GameView(webView: game.webView(store: store))
                    .id(game.generation)
                    .ignoresSafeArea()
                    .statusBarHidden()
                    .persistentSystemOverlays(.hidden)
            } else {
                MenuView()
            }
        }
        .onChange(of: phase) { _, newPhase in
            if newPhase == .active { if game.visible { game.resume() } } else { game.pause() }
            store.flush()
        }
        .sheet(item: $game.sharedFile) { ShareSheet(url: $0.url) }
        .alert("Technik v akci", isPresented: Binding(get: { game.errorText != nil }, set: { if !$0 { game.errorText = nil } })) {
            Button("OK") {}
        } message: {
            Text(game.errorText ?? "")
        }
    }
}
