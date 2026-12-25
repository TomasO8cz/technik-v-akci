"""Společné funkce pro výrobu zvuků: ukládání, ořez, hlasitost, bezešvé smyčky."""
import wave
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfilt, sosfiltfilt

SR = 22050


def uloz(cesta: Path, x: np.ndarray, sr: int = SR):
    """Zapíše 16bit WAV (mono nebo stereo [n, 2])."""
    cesta.parent.mkdir(parents=True, exist_ok=True)
    data = (np.clip(x, -1, 1) * 32767).round().astype("<i2")
    with wave.open(str(cesta), "wb") as w:
        w.setnchannels(1 if x.ndim == 1 else x.shape[1])
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(data.tobytes())


def orez(x: np.ndarray, prah_db: float = -45, pred: float = 0.01, po: float = 0.05, sr: int = SR) -> np.ndarray:
    """Ořízne ticho na začátku a konci a přidá krátké náběhy, aby nelupalo."""
    a = np.abs(x if x.ndim == 1 else x.max(axis=1))
    nad = np.nonzero(a > 10 ** (prah_db / 20) * max(a.max(), 1e-9))[0]
    if len(nad):
        x = x[max(0, nad[0] - int(pred * sr)): nad[-1] + int(po * sr) + 1]
    return dozvuk(x, 0.005, 0.02, sr)


def dozvuk(x: np.ndarray, nabeh: float, dobeh: float, sr: int = SR) -> np.ndarray:
    x = x.copy()
    for n, od_konce in ((int(nabeh * sr), False), (int(dobeh * sr), True)):
        n = min(n, len(x))
        if n < 2:
            continue
        r = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, n))
        if od_konce:
            r = r[::-1]
        if x.ndim == 2:
            r = r[:, None]
        if od_konce:
            x[-n:] *= r
        else:
            x[:n] *= r
    return x


def rms_db(x: np.ndarray, sr: int = SR) -> float:
    """Hlasitost hlasitých úseků (RMS po 100 ms, tiché úseky se nepočítají), lehce vážená proti hloubkám."""
    m = x if x.ndim == 1 else x.mean(axis=1)
    m = sosfilt(butter(2, 90, "highpass", fs=sr, output="sos"), m)
    n = max(1, int(0.1 * sr))
    bloky = np.array([np.mean(m[i:i + n] ** 2) for i in range(0, max(1, len(m) - n + 1), n)])
    bloky = bloky[bloky > max(bloky.max() * 0.05, 1e-12)]
    return 10 * np.log10(bloky.mean() + 1e-12)


def hlasitost(x: np.ndarray, cil_db: float, spicka_db: float = -1.0, sr: int = SR) -> np.ndarray:
    """Srovná hlasitost na cílovou hodnotu; špičky nad stropem měkce omezí."""
    x = x * 10 ** ((cil_db - rms_db(x, sr)) / 20)
    strop = 10 ** (spicka_db / 20)
    koleno = strop * 0.7
    a = np.abs(x)
    nad = a > koleno
    x = np.where(nad, np.sign(x) * (koleno + (strop - koleno) * np.tanh((a - koleno) / (strop - koleno))), x)
    return x


def smycka(x: np.ndarray, prolnuti: float = 0.25, sr: int = SR, stejny_vykon: bool = True) -> np.ndarray:
    """Z nahrávky udělá bezešvou smyčku: konec se prolne do začátku."""
    n = int(prolnuti * sr)
    n = min(n, len(x) // 3)
    t = np.linspace(0, 1, n)
    a, b = (np.sin(t * np.pi / 2), np.cos(t * np.pi / 2)) if stejny_vykon else (t, 1 - t)
    if x.ndim == 2:
        a, b = a[:, None], b[:, None]
    hlava = x[:n] * a + x[-n:] * b
    return np.concatenate([hlava, x[n:-n]])


def filtr(x, typ, f, rad=2, sr=SR, nulova_faze=False):
    sos = butter(rad, f, typ, fs=sr, output="sos")
    return (sosfiltfilt if nulova_faze else sosfilt)(sos, x, axis=0)
