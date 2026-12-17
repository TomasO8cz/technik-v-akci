# Technik v akci

Vzdělávací 3D hra o **topologiích počítačových sítí** (hvězda, sběrnice, kruh, strom, mesh).
Hraješ za IT technika: jezdíš po městě, posloucháš zákazníky a při opravě PC odpovídáš na otázky.

**Hrát online:** https://tomaso8cz.github.io/technik-v-akci/

Ovládání: WASD + myš, E = akce, mezerník = skok / brzda, N = zápisník. Na mobilu dotykový joystick.

Postaveno v HTML, CSS a JavaScriptu s knihovnou [three.js](https://threejs.org) (MIT).

## Struktura projektu

| Složka | Co v ní je |
|---|---|
| kořen | verze 1 (web, hraje se na GitHub Pages) |
| `v1/android`, `v1/ios` | Capacitor projekty pro APK a iOS verze 1 |
| `v1/tts` | skripty dabingu verze 1 (Piper) |
| `v2/` | verze 2 na mapě Brna-Slatiny: hra, Blender, cut scény, nástroje, Android – viz [`v2/README.md`](v2/README.md) |

Jen lokálně (do gitu nejdou): `pratele/` (samostatné soukromé repo s písničkami), `v1/hra-s-hudbou/`,
`vystupy/` (hotová APK, HTML a zip), `archiv/` (staré kopie), `v2/blender/out` a `venv`.
