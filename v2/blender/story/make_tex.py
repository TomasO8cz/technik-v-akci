"""Textury pro cut scény: obrazovka v NetCore (poplach, log) a odjezdové tabule na nádraží."""
from PIL import Image, ImageDraw, ImageFont
import os
F = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "out", "post", "fonts") + "/"
H = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tex")
def font(n, s): return ImageFont.truetype(F + n, s)
B, R, U = "space-grotesk-700-normal.ttf", "space-grotesk-500-normal.ttf", "unbounded-800-normal.ttf"

im = Image.new("RGB", (1024, 512), (60, 4, 4)); d = ImageDraw.Draw(im)
d.rectangle([12, 12, 1011, 499], outline=(255, 70, 70), width=10)
d.text((512, 120), "POPLACH", font=font(U, 110), fill=(255, 235, 235), anchor="mm")
d.text((512, 260), "NEZNÁMÉ PŘIPOJENÍ V PÁTEŘI", font=font(B, 52), fill=(255, 200, 200), anchor="mm")
d.text((512, 360), "ZDROJE: 3 MÍSTA VE MĚSTĚ", font=font(B, 46), fill=(255, 120, 120), anchor="mm")
d.text((512, 440), "UNIVERZITA · TAXI · NÁDRAŽÍ", font=font(R, 38), fill=(255, 170, 170), anchor="mm")
im.save(H + "/alert.png")

im = Image.new("RGB", (1024, 512), (4, 14, 10)); d = ImageDraw.Draw(im)
rows = ["netcore-log  17:42:08", "> link up   uni-gw      [neznámé]", "> link up   taxi-disp   [neznámé]",
        "> link up   nadrazi-sw  [neznámé]", "> sudo  user: v.zamek", "> podpis:  V.ZAMEK"]
for i, r in enumerate(rows):
    d.text((40, 40 + i * 74), r, font=font(B if i >= 4 else R, 44), fill=(255, 90, 90) if i >= 4 else (120, 255, 160))
im.save(H + "/log.png")

def board(rows, on, name):
    im = Image.new("RGB", (1024, 512), (11, 31, 77) if on else (8, 8, 8)); d = ImageDraw.Draw(im)
    if on:
        d.text((32, 22), "ODJEZDY", font=font(B, 44), fill=(147, 197, 253))
        for i, r in enumerate(rows):
            y = 100 + i * 128
            d.rectangle([16, y, 1008, y + 108], fill=(18, 48, 107) if i % 2 else (15, 42, 94))
            d.text((32, y + 30), r[0], font=font(B, 44), fill=(253, 224, 71))
            d.text((280, y + 30), r[1], font=font(B, 48), fill=(255, 255, 255))
            d.text((760, y + 30), r[2], font=font(B, 48), fill=(253, 224, 71))
            d.text((950, y + 30), r[3], font=font(B, 48), fill=(253, 224, 71))
    else:
        d.text((512, 256), "– – – – – –", font=font(B, 80), fill=(40, 40, 40), anchor="mm")
    im.save(H + f"/{name}.png")
board([["R 812", "Praha hl.n.", "14:05", "3"], ["Ex 571", "Ostrava hl.n.", "14:12", "5"], ["Os 4508", "Lipová", "14:18", "1"]], True, "board0")
board([["Os 4512", "Kamenná Lhota", "14:22", "4"], ["R 916", "Nové Údolí", "14:30", "2"], ["Sp 1844", "Horní Brod", "14:41", "3"]], True, "board1")
board([], False, "board_off")
# nápis na budovu NetCore
im = Image.new("RGB", (1000, 200), (15, 23, 42)); d = ImageDraw.Draw(im)
d.rectangle((8, 8, 991, 191), outline=(56, 189, 248), width=6)
d.text((500, 100), "NETCORE", font=font(U, 120), fill=(240, 249, 255), anchor="mm")
im.save(H + "/netcore.png")
print("ok")
