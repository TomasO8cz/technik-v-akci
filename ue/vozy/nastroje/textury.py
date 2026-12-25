"""python3 textury.py: dlaždicové textury detailu (látka, podlaha) → ../textury. 1 UV = 1 m, dlaždice má 0,25 m (látka) a 1 m (podlaha)."""
import os, numpy as np
from PIL import Image
from scipy import ndimage

TEX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "textury")
N = 512
rng = np.random.default_rng(7)


def uloz(nm, a):
    Image.fromarray(np.clip(a * 255 + .5, 0, 255).astype(np.uint8)).save(os.path.join(TEX, nm + ".png"))


def normala(h, sila):
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * sila
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * sila
    n = np.dstack([-dx, dy, np.ones_like(h)])                  # konvence DirectX (Unreal)
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    return n * .5 + .5


def main():
    os.makedirs(TEX, exist_ok=True)
    y, x = np.mgrid[0:N, 0:N] / N * 2 * np.pi
    vazba = np.maximum(np.sin(x * 48) * np.sin(y * 4 + 0), np.sin(y * 48) * np.sin(x * 4))
    vazba = vazba * .5 + ndimage.gaussian_filter(rng.random((N, N)), 1, mode="wrap") - .5
    uloz("T_Latka_D", .90 + .14 * np.clip(vazba, -.7, .7))
    uloz("T_Latka_N", normala(vazba, 1.6))
    zrno = ndimage.gaussian_filter(rng.random((N, N)), 1.2, mode="wrap")
    zrno = (zrno - .5) / zrno.std()
    vlocky = ndimage.binary_dilation(rng.random((N, N)) > .996)
    skvrny = ndimage.gaussian_filter(rng.random((N, N)), 24, mode="wrap")
    skvrny = (skvrny - skvrny.mean()) / skvrny.std()
    uloz("T_Podlaha_D", .88 + .025 * zrno + .10 * vlocky + .02 * skvrny)
    uloz("T_Podlaha_N", normala(ndimage.gaussian_filter(vlocky * 1.0, 1, mode="wrap") + .06 * zrno, 1.2))


if __name__ == "__main__":
    main()
