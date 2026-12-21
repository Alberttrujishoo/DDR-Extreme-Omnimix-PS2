"""Audio SVAG / PS2 ADPCM (VAG) y utilidades de huella espectral."""
from __future__ import annotations

import struct

import numpy as np

COEF = [(0, 0), (60, 0), (115, -52), (98, -55), (122, -60)]


def parse_svag_header(data: bytes):
    if data[:4] != b"Svag":
        raise ValueError("no es un SVAG")
    total, freq, ch, inter, loop_start, loop_end = struct.unpack_from("<IIIIII", data, 4)
    return dict(total=total, freq=freq, channels=ch, interleave=inter,
                loop_start=loop_start, loop_end=loop_end)


def svag_duration(header: dict) -> float:
    """Duracion en segundos (total incluye los bytes de datos de todos los canales)."""
    return (header["total"] / header["channels"]) / 16 * 28 / header["freq"]


def decode_vag_frames(buf: bytes, channel: int = 0, channels: int = 1, interleave: int = 0):
    """Decodifica un canal de un flujo VAG/SVAG a samples int16."""
    if channels == 1:
        mine = buf
    else:
        blk = interleave or (len(buf) // channels)
        chunks = [buf[i:i + blk] for i in range(0, len(buf), blk)]
        mine = b"".join(c for j, c in enumerate(chunks) if j % channels == channel)
    frames = np.frombuffer(mine[:len(mine) // 16 * 16], np.uint8).reshape(-1, 16).tolist()
    out = np.zeros(len(frames) * 28, np.int16)
    o = 0
    s1 = s2 = 0
    for fr in frames:
        b0 = fr[0]
        pred = b0 >> 4
        shift = b0 & 15
        c1, c2 = COEF[pred] if pred < 5 else (0, 0)
        for k in range(28):
            byte = fr[2 + (k >> 1)]
            nib = (byte >> 4) if (k & 1) else (byte & 15)
            if nib >= 8:
                nib -= 16
            v = ((nib << 12) >> shift) + ((s1 * c1 + s2 * c2) >> 6)
            if v > 32767:
                v = 32767
            elif v < -32768:
                v = -32768
            out[o] = v
            o += 1
            s2, s1 = s1, v
    return out


# --------------------------------------------------------------- huellas

N_FFT = 4096
HOP = 2205          # 50 ms -> 20 fps
BANDS = 32


def _band_matrix(sr=44100):
    freqs = np.fft.rfftfreq(N_FFT, 1 / sr)
    edges = np.geomspace(50, 16000, BANDS + 1)
    mat = np.zeros((BANDS, len(freqs)), np.float32)
    for b in range(BANDS):
        idx = np.nonzero((freqs >= edges[b]) & (freqs < edges[b + 1]))[0]
        if len(idx) == 0:
            idx = np.array([int(np.argmin(np.abs(freqs - (edges[b] + edges[b + 1]) / 2)))])
        mat[b, idx] = 1.0
    return mat


BAND_MAT = _band_matrix()


def spectral_features(samples) -> np.ndarray:
    """log-energia por bandas normalizada por frame; shape (T, BANDS) float32."""
    x = samples.astype(np.float32)
    if len(x) < N_FFT:
        x = np.pad(x, (0, N_FFT - len(x)))
    frames = np.lib.stride_tricks.sliding_window_view(x, N_FFT)[::HOP]
    win = np.hanning(N_FFT).astype(np.float32)
    out = np.empty((len(frames), BANDS), np.float32)
    for i in range(0, len(frames), 256):
        f = frames[i:i + 256] * win
        p = np.abs(np.fft.rfft(f, axis=1)) ** 2
        out[i:i + 256] = np.log1p(p @ BAND_MAT.T)
    out -= out.mean(axis=1, keepdims=True)
    out /= np.sqrt((out ** 2).sum(axis=1, keepdims=True)) + 1e-6
    out -= out.mean(axis=0, keepdims=True)
    return (out / (np.sqrt((out ** 2).sum()) + 1e-6)).astype(np.float32)


def match_score(p: np.ndarray, s: np.ndarray):
    """Mejor similitud de la ventana p dentro de s y frame de inicio."""
    tp, bands = p.shape
    ts, _ = s.shape
    if ts < tp:
        return -1.0, 0
    n = 1
    while n < ts + tp:
        n <<= 1
    corr = np.zeros(ts - tp + 1, np.float64)
    for b in range(bands):
        sf = np.fft.rfft(s[:, b], n)
        pf = np.fft.rfft(p[:, b], n)
        corr += np.fft.irfft(sf * np.conj(pf), n)[:ts - tp + 1]
    cs = np.concatenate([[0.0], np.cumsum((s.astype(np.float64) ** 2).sum(axis=1))])
    en = cs[tp:] - cs[:-tp]
    pe = float((p.astype(np.float64) ** 2).sum())
    nc = corr / np.sqrt(np.maximum(en, 1e-12) * pe)
    i = int(np.argmax(nc))
    return float(nc[i]), i
