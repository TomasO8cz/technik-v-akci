import SwiftUI
import Charts

private struct Day: Identifiable {
    let id: Date
    let correct: Int
    let wrong: Int
}

struct StatsView: View {
    @EnvironmentObject var store: Store

    var body: some View {
        let answers = store.answers
        let correct = answers.filter(\.correct).count
        ScrollView {
            VStack(alignment: .leading, spacing: 20) {
                LazyVGrid(columns: [GridItem(.adaptive(minimum: 200), spacing: 12)], spacing: 12) {
                    tile("Odehraný čas", time(store.playSeconds))
                    tile("Kapitoly", "\(store.completedChapters) z \(store.chapters.count)")
                    tile("Mise", "\(store.doneMissions) z \(store.missionCount)")
                    tile("Správné odpovědi", answers.isEmpty ? "–" : "\(correct * 100 / answers.count) %")
                    tile("Úspěchy", "\(store.achievementCount)")
                    tile("Peníze", "\(store.money) Kč")
                    tile("Skiny", "\(store.skinCount)")
                    tile("Přečtené karty", "\(store.cardCount)")
                    tile("Odpovědi celkem", "\(answers.count)")
                }
                Text("Podrobné statistiky a přehled úspěchů najdeš ve hře pod tlačítkem ☰.")
                    .font(.footnote)
                    .foregroundStyle(.secondary)
                if !answers.isEmpty {
                    Text("Odpovědi po dnech").font(.title2.bold())
                    Chart(days(answers)) { day in
                        BarMark(x: .value("Den", day.id, unit: .day), y: .value("Správně", day.correct)).foregroundStyle(.green)
                        BarMark(x: .value("Den", day.id, unit: .day), y: .value("Chybně", day.wrong)).foregroundStyle(.red)
                    }
                    .frame(height: 220)
                    Text("Poslední odpovědi").font(.title2.bold())
                    ForEach(answers.suffix(30).reversed()) { answer in
                        HStack {
                            Image(systemName: answer.correct ? "checkmark.circle.fill" : "xmark.circle.fill")
                                .foregroundStyle(answer.correct ? .green : .red)
                            Text(answer.chapter)
                            Spacer()
                            Text(answer.date, format: .dateTime.day().month().hour().minute()).foregroundStyle(.secondary)
                        }
                    }
                }
            }
            .padding()
        }
        .navigationTitle("Statistiky")
    }

    private func tile(_ title: String, _ value: String) -> some View {
        VStack(alignment: .leading, spacing: 4) {
            Text(title).font(.caption).foregroundStyle(.secondary)
            Text(value).font(.title.bold()).monospacedDigit()
        }
        .padding()
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(.white.opacity(0.07), in: RoundedRectangle(cornerRadius: 16))
    }

    private func time(_ seconds: Double) -> String {
        let minutes = Int(seconds) / 60
        return "\(minutes / 60) h \(minutes % 60) min"
    }

    private func days(_ answers: [Answer]) -> [Day] {
        Dictionary(grouping: answers) { Calendar.current.startOfDay(for: $0.date) }
            .map { date, list in
                let correct = list.filter(\.correct).count
                return Day(id: date, correct: correct, wrong: list.count - correct)
            }
            .sorted { $0.id < $1.id }
            .suffix(30)
    }
}
