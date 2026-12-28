# Záběr měření zblízka

Ohmův zákon, napětí 9 V na rezistoru 470 Ω. Multimetr paralelně, volič V⎓, černá v COM, červená ve VΩ, červený hrot na plusu.

| Soubor | Co to je |
|---|---|
| `ohm-napeti-3d.jpg` (1600×900) | čistý render z `mereni.py`, stejné 3D ruce jako v `modely/` |
| `ohm-napeti.jpg` | starší varianta překreslená AI (Higgsfield, Nano Banana Pro); patří k ní titulek, že ji vytvořila AI |
| `modely/SM_RukaPrava.fbx`, `SM_RukaLeva.fbx` | ruce v rukavicích s hrotem (asi 26 tis. trojúhelníků každá), počátek na špičce hrotu |
| `modely/T_Ruka*_{barva,normal,drsnost}.png` | zapečené textury (normála už v konvenci Unrealu) |
| `modely/rukavice.json` | materiály hrotů a poloha svorek a kamery v záběru |

**Zapojení do hry (UE, nevyzkoušené):** v editoru `py ue/mereni/import_rukavice.py` (vytvoří `/Game/Mereni`). Ruka se staví tak, že špička hrotu leží na měřené svorce; obě ruce mají natočení jako ve scéně (Z nahoru, kamera z +Y, v UE se osa Y zrcadlí). Kabely v modelech končí kousek za hrotem, zbytek vede hra nebo statická křivka.

**Přestavba:** `python3 mereni.py out.png [vzorky šířka]` a `python3 export_rukavice.py` (Blender jako modul `bpy`). Úchop je v `rukavice.py`: kostra prstů v souřadnicích hrotu, látka, našité díly, prošití, manžeta a rukáv.
