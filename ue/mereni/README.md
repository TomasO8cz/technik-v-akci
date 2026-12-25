# Záběr měření zblízka

`ohm-napeti.jpg` (1600×900): Ohmův zákon, napětí 9 V na rezistoru 470 Ω. Multimetr paralelně, volič V⎓, černá v COM, červená ve VΩ, červený hrot na plusu.

**Jak vznikl:** render z `mereni.py` (rozvržení a zapojení) překreslený AI (Higgsfield, Nano Banana Pro, 3 překreslení po 2 kreditech) do vzhledu úvodního filmu; popisky 10A a V⎓/V~ na multimetru jsou opravené ručně. Po každém novém překreslení zkontrolovat zapojení, barvy vodičů a displej. Do titulků patří, že obrázek vytvořila AI. `mereni.py` sám dá jen jednodušší podklad, ne tento vzhled.

**Zapojení do hry:** obrázek zobrazit v okně otázky nebo mise, která se týká měření napětí. Na výkonu nic nestojí, nejde o 3D scénu.

**Přestavba:** `python3 mereni.py out.png [vzorky šířka]` (Blender jako modul `bpy`, na 4 jádrech 64 vzorků a 1600 px asi 2 min). Ruce jsou z `postavy/postavy/SK_Energetik.fbx`, pózu skládá `postavy/zdroj/klip.py`, přístroj a obvod vznikají ve skriptu. Další měření (proud, odpor) = jiné zapojení, volič a údaj na displeji.
