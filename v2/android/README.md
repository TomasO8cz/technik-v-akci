# Technik v akci – aplikace pro Android

Hra běží uvnitř aplikace přes Capacitor (WebView), funguje **offline**, přes celou obrazovku a na šířku.

## Co potřebuješ
- Počítač s Windows, macOS nebo Linuxem a **Android Studio** (zdarma: developer.android.com/studio).
- Telefon nebo tablet s Androidem 7.0+ (nebo emulátor v Android Studiu).

## Sestavení a instalace (krok za krokem)
1. Rozbal ZIP. V Android Studiu dej **File → Open** a vyber složku **`android`**.
2. Počkej, až Android Studio dokončí „Gradle sync“ (napoprvé pár minut; případně potvrď stažení SDK a licence).
3. Na telefonu zapni **Režim vývojáře**: Nastavení → O telefonu → 7× ťukni na **Číslo sestavení**.
   Pak v Nastavení → Možnosti pro vývojáře zapni **Ladění USB**.
4. Připoj telefon kabelem, nahoře ho vyber a klikni na zelené **▶ Run**. Hra se nainstaluje a spustí.

**APK soubor pro kamarády:** Build → Build App Bundle(s) / APK(s) → **Build APK(s)**.
Soubor najdeš v `android/app/build/outputs/apk/debug/app-debug.apk`. Pošli ho do telefonu a otevři
(Android se zeptá na povolení instalace z neznámých zdrojů).

**Google Play:** potřebuješ vývojářský účet (jednorázově 25 USD) a podepsaný balíček (Build → Generate Signed Bundle).

## Bez instalace
Hra funguje i v prohlížeči Chrome na Androidu. Po otevření webové verze dej v menu ⋮ **Přidat na plochu / Instalovat aplikaci**
– pak se spouští z ikony přes celou obrazovku, i bez internetu.

## Ovládání
Levý palec = joystick (v autě plyn a zatáčení), tah prstem = rozhled, žluté tlačítko = mluvit / nastoupit / vystoupit,
⤒ = skok (v autě brzda), 📯 = klakson. **Tlačítko Zpět** hru pozastaví (nezavře).

## Úpravy hry
Soubory hry jsou ve složce `www/`. Po úpravě (je potřeba Node.js): `npm install` a `npx cap copy android`, pak znovu ▶ Run.

## Co je upravené oproti výchozímu projektu
- jen na šířku, skrytý stavový a navigační řádek, displej během hry nezhasíná,
- ikona (hvězdicová topologie) a úvodní obrazovka.
