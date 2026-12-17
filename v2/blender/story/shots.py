"""Časování cut scén – sdílí render_story.py (Blender) i post_story.py (střih, dabing, titulky)."""
FPS = 24
# ---------------------------------------------------------------- záběry (délka v s)
# say = (postava, klíč dabingu, posun hlasu v s) – stejné texty jako ve hře (story.js / v1)
SHOTS = {
    "alarm": [
        dict(dur=4.0, title=("POPLACH", "NETCORE · O PĚT MINUT POZDĚJI")),
        dict(dur=4.7, say=("petr", "alarm-1")),
        dict(dur=5.0, say=("petr", "alarm-2")),
        dict(dur=3.4, say=("ty", "alarm-3")),
        dict(dur=6.6, say=("petr", "alarm-4")),
        dict(dur=7.2, say=("petr", "alarm-5")),
        dict(dur=3.0, say=("ty", "alarm-6")),
        dict(dur=3.2, title=("O DVA ROKY DŘÍV…", ""), fb=True),
        dict(dur=8.5, say=("petr", "alarm-8"), fb=True),
        dict(dur=8.5, say=("petr", "alarm-9"), fb=True),
        dict(dur=7.0, say=("petr", "alarm-10"), fb=True),
        dict(dur=7.3, say=("petr", "alarm-11")),
        dict(dur=7.8, say=("sefova", "alarm-12")),
        dict(dur=3.8, title=("BONUSOVÉ MISE ODEMČENY", "NAJDI VIKTORA ZÁMKA")),
    ],
    "finale": [
        dict(dur=5.0, say=("plechacek", "finale-0")),
        dict(dur=5.2, say=("viktor", "finale-1", 1.2)),
        dict(dur=5.4, say=("ty", "finale-2")),
        dict(dur=7.4, say=("viktor", "finale-3")),
        dict(dur=8.1, say=("ty", "finale-4")),
        dict(dur=6.7, say=("plechacek", "finale-5")),
        dict(dur=7.8, say=("marta", "finale-6", 3.0)),
        dict(dur=5.8, say=("marta", "finale-7")),
        dict(dur=5.9, say=("viktor", "finale-8")),
        dict(dur=6.0, say=("plechacek", "finale-9", 0.6), title=("SÍŤ MĚSTA JE ZASE V POŘÁDKU", "")),
    ],
}


def frames(name):
    """[(první, poslední snímek)] pro každý záběr."""
    out, f = [], 1
    for s in SHOTS[name]:
        n = round(s["dur"] * FPS)
        out.append((f, f + n - 1)); f += n
    return out

# texty replik (titulky) – stejné jako ve hře
TEXT = {
    'alarm-1': 'Co to…? Celá páteř hlásí <b>neznámé připojení</b>!',
    'alarm-2': 'Někdo se nám dostal do sítě. Ze <b>tří míst ve městě</b> najednou!',
    'alarm-3': 'Ze tří míst? Odkud?',
    'alarm-4': 'Univerzita… taxi dispečink… a hlavní nádraží.',
    'alarm-5': 'A ten podpis v logu… <b>v.zamek</b>. To snad ne. <b>Viktor Zámek</b>!',
    'alarm-6': 'Kdo je Viktor Zámek?',
    'alarm-8': 'Viktor u nás dělal technika. Šikovnej, ale tvrdohlavej. Všechno zapojoval <b>sběrnicí</b>, prý je to <b>levný</b>.',
    'alarm-9': 'Jednou se ten koax přerušil a padlo <b>celé datacentrum</b>. U sběrnice stačí <b>jeden vadný kabel</b>…',
    'alarm-10': 'Vyhodili ho. Na odchodu řekl: „Ještě uvidíte, jak <b>křehká</b> ta vaše síť je.“',
    'alarm-11': 'Jestli je to on, shodí půl města. Jeho starý profesor z <b>univerzity</b> by mohl vědět, kde je.',
    'alarm-12': 'Slyšela jsem to. S tímhle nikdo nepočítal, ber to jako <b>bonusové zakázky</b>. Zaplatím ti je navíc!',
    'finale-0': 'Svítí! Dvacet let svítily a zase <b>svítí</b>!',
    'finale-1': 'Tak ty jsi ten technik, co mi celý den kazí plán.',
    'finale-2': 'Viktore? Proč tohle děláš? Odpojil jsi půl města!',
    'finale-3': 'Chtěl jsem, aby viděli, že stačí <b>jeden bod selhání</b> a všechno padne. Mně nikdo nevěřil.',
    'finale-4': 'Proto se dnes staví <b>hvězda</b> a v páteři <b>mesh</b>, aby vždycky existovala <b>alternativní cesta</b>. Ne sběrnice.',
    'finale-5': 'Kluku, já taky dělal na poště chyby. Ale tabule jsem nikdy nevypínal.',
    'finale-6': 'Viktore. Kdo umí síť takhle rozbít, umí ji i <b>opravit</b>.',
    'finale-7': 'Chceš u nás dělat? Pod dohledem. A hlavně <b>žádné sběrnice</b>.',
    'finale-8': '…Vážně? Tak jo. Slibuju: jen hvězda a mesh.',
    'finale-9': 'A já jdu sbírat plechovky.'}

# jména a barvy mluvčích (jako SPEAKERS ve hře)
SPEAKERS = {
    "ty": ("Ty (technik)", "#f97316"), "petr": ("Admin Petr", "#0ea5e9"),
    "sefova": ("Šéfová Marta (telefon)", "#a78bfa"), "marta": ("Šéfová Marta", "#a78bfa"),
    "viktor": ("Viktor Zámek", "#ef4444"), "plechacek": ("Pan Plecháček", "#2dd4bf"),
}
