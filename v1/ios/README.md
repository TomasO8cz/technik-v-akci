# Technik v akci – aplikace pro iPhone a iPad

Nativní iOS aplikace hry „Technik v akci“ (vzdělávací 3D hra o síťových topologiích).
Hra běží uvnitř aplikace přes Capacitor (WKWebView), funguje **offline** a má dotykové ovládání.

## Co potřebuješ

- **Mac** s **Xcode 16 nebo novějším** (zdarma v App Storu). Bez Macu iOS aplikaci sestavit nejde, to je omezení Applu.
- **Apple ID**. Stačí běžné, zdarma.
- **iPhone nebo iPad** s iOS 15+ a kabel k Macu (nebo stačí simulátor v Xcode).

## Spuštění na iPhonu / iPadu (krok za krokem)

1. Rozbal ZIP a dvakrát klikni na **`ios/App/App.xcodeproj`**. Otevře se Xcode.
2. Počkej, až Xcode stáhne knihovnu Capacitor (dole „Fetching / Resolving packages“). Napoprvé to trvá asi minutu.
3. Vlevo klikni na modrou ikonu **App**, pak na target **App** a záložku **Signing & Capabilities**:
   - **Team:** vyber svoje Apple ID (*Add an Account…*, pak *Personal Team*).
   - **Bundle Identifier:** změň na něco unikátního, např. `cz.tvojejmeno.technikvakci`.
4. Připoj iPhone kabelem, nahoře v Xcode ho vyber jako cíl a klikni na **▶ (Run)**.
5. Při prvním spuštění na iPhonu:
   - **Nastavení → Soukromí a zabezpečení → Režim vývojáře** zapnout (iOS 16+), iPhone se restartuje.
   - **Nastavení → Obecné → Správa VPN a zařízení →** tvoje Apple ID **→ Důvěřovat**.
6. Hotovo, ikona **Technik v akci** je na ploše.

> Se zdarma Apple ID aplikace na zařízení vydrží **7 dní**, pak ji stačí znovu nahrát z Xcode (krok 4).
> Pro trvalou instalaci, TestFlight nebo App Store je potřeba placený Apple Developer Program (99 USD/rok).

**Bez iPhonu:** v kroku 4 vyber nahoře simulátor (např. *iPhone 16* nebo *iPad Pro*) a klikni ▶.

## Ovládání na dotykové obrazovce

| Ovládání | Co dělá |
|---|---|
| Levý palec (kdekoli v levé dolní části) | joystick: chůze, v autě plyn/couvání a zatáčení; na doraz = sprint |
| Tah prstem kdekoli jinde | rozhled kamerou |
| ⤒ Skok | skok, v autě **brzda** |
| 💬 / 🚗 / 🚪 (žluté tlačítko) | promluvit se zákazníkem / nastoupit / vystoupit |
| 📯 | klakson (v autě) |
| 📒 ⏸ 🔊 | zápisník, pauza, zvuk |
| Rozhovor | ťuknutím pokračuješ |
| Oprava | ťukni na odpověď |

Hra je zamčená **na šířku**. Pokud nejde zvuk, vypni **tichý režim** (přepínač na boku iPhonu).

## Úpravy hry

Soubory hry jsou ve složce **`www/`** (`questions.js` = otázky, `story.js` = rozhovory).
Po úpravě je zkopíruj do iOS projektu (na Macu je potřeba [Node.js](https://nodejs.org)):

```bash
npm install
npx cap copy ios
```

Pak v Xcode znovu ▶ Run.

## Co je v projektu

- `www/`: samotná hra (HTML, CSS, JS, three.js je přibalená, takže funguje offline)
- `ios/`: Xcode projekt vygenerovaný Capacitorem 8.6.2. Upravené je jen tohle:
  - pouze orientace na šířku, skrytý stavový řádek, na iPadu celá obrazovka,
  - vlastní ikona (hvězdicová topologie) a úvodní obrazovka,
  - jazyk aplikace čeština.
- `capacitor.config.json`, `package.json`: nastavení Capacitoru
