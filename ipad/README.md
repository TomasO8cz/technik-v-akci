# Technik v akci pro iPad

SwiftUI aplikace pro iPad (zkoušeno na A16 zatím ne, viz níže). Nabídka, kapitoly, statistiky a nastavení jsou nativní,
3D hra z `web3d/` běží uvnitř ve `WKWebView`. Data hry (asi 150 MB) jsou v aplikaci jako soubory, hra funguje bez internetu.

## Sestavení balíčku
```
cd web3d && npm ci && cd ..
node ipad/tools/build.mjs cesta/k/technik-v-akci-3d.html
```
Vznikne `ipad/dist/TechnikVAkci.swiftpm`. Kód hry se bere ze zdrojů `web3d/src`, data ze sestaveného HTML
(obojí musí být ze stejné verze). `web/data.js` nahrazuje `web3d/src/core/data.js`; když se tam změní rozhraní, upravit i tady.

## Otevření na iPadu
1. Z App Storu nainstaluj Swift Playgrounds (zdarma, od Applu).
2. Stáhni `TechnikVAkci-iPad.zip` do iPadu a v aplikaci Soubory na něj klepni (rozbalí se).
3. Klepni na `TechnikVAkci` (projekt `.swiftpm`), otevře se ve Swift Playgrounds.
4. Klepni na ▶. Placený účet vývojáře není potřeba.

Kdyby aplikace po spuštění hlásila, že soubory hry chybí: rozbal `TechnikVAkci-data.zip` v Souborech,
v aplikaci klepni na „Vybrat složku Resources“ a vyber ji.

Swift Playgrounds nemá `Bundle.module`; soubory hledá `app/GameFiles.swift`.
