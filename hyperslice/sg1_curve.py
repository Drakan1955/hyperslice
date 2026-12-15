# Hyperslice - (c) 2026 Drakan. SPDX-License-Identifier: GPL-3.0-or-later; see LICENSE.txt.
"""
sg1_curve.py - deformazione della scultura lungo una curva (solo numpy, nessuna dipendenza da Blender).

La scultura dritta ha l'asse lungo z (da z0 a z1). Ogni vertice (x, y, z) va in
    C(s) + x * N1(s) + y * N2(s)
dove C e' la curva guida parametrizzata per lunghezza d'arco s e (N1, N2, T) e' un riferimento
a torsione minima (rotation-minimizing frame, "parallel transport"), calcolato con il metodo della
doppia riflessione (Wang, Juttler, Zheng, Liu 2008). Niente Frenet: non e' definito sui tratti
dritti e si ribalta nei punti di flesso.

Curve chiuse: dopo un giro il riferimento torna ruotato di un angolo (olonomia); l'angolo viene
distribuito in modo lineare lungo la curva, cosi' il riferimento finale coincide con quello iniziale.

Mappatura delle lunghezze:
  "FIT"  - la scultura occupa tutta la curva (obbligatorio per le curve chiuse);
  "KEEP" - la scultura mantiene la sua lunghezza a partire dall'inizio della curva; oltre la fine
           prosegue dritta lungo la tangente finale.
"""
import numpy as np

MIN_SAMPLES = 512
MAX_SAMPLES = 8192
SUB_PER_SEGMENT = 8


class GuideError(ValueError):
    """La curva non e' utilizzabile (vuota o di lunghezza nulla)."""


def _unit(A):
    n = np.linalg.norm(A, axis=-1, keepdims=True)
    return A / np.where(n < 1e-300, 1.0, n)


def _clean(points, cyclic):
    """Toglie i punti doppi consecutivi (e il punto di chiusura ripetuto)."""
    P = np.asarray(points, float).reshape(-1, 3)
    if len(P) == 0:
        raise GuideError("empty")
    ext = float(np.ptp(P, axis=0).max()) if len(P) > 1 else 0.0
    tol = max(ext, 1e-12) * 1e-9
    keep = [0]
    for i in range(1, len(P)):
        if np.linalg.norm(P[i] - P[keep[-1]]) > tol:
            keep.append(i)
    P = P[keep]
    if cyclic and len(P) > 2 and np.linalg.norm(P[-1] - P[0]) <= tol:
        P = P[:-1]
    if len(P) < 2 or (cyclic and len(P) < 3):
        raise GuideError("too few points")
    return P


def _catmull_rom(P, cyclic, sub):
    """Catmull-Rom centripeta (alfa = 0.5) che passa per tutti i punti: curva liscia, senza anelli."""
    n = len(P)
    if cyclic:
        idx = np.arange(n)
        p0, p1, p2, p3 = P[(idx - 1) % n], P[idx], P[(idx + 1) % n], P[(idx + 2) % n]
    else:
        ext = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]])
        p0, p1, p2, p3 = ext[:-3], ext[1:-2], ext[2:-1], ext[3:]
    nseg = len(p1)

    def knot(a, b):
        return np.maximum(np.linalg.norm(b - a, axis=1) ** 0.5, 1e-12)[:, None]

    t0 = np.zeros((nseg, 1))
    t1 = t0 + knot(p0, p1)
    t2 = t1 + knot(p1, p2)
    t3 = t2 + knot(p2, p3)
    u = np.arange(sub) / float(sub)                               # [0, 1) per segmento
    t = (t1 + (t2 - t1) * u[None, :])[..., None]                   # (nseg, sub, 1)
    T0, T1, T2, T3 = (x[:, None, :] for x in (t0, t1, t2, t3))
    A1 = ((T1 - t) * p0[:, None] + (t - T0) * p1[:, None]) / (T1 - T0)
    A2 = ((T2 - t) * p1[:, None] + (t - T1) * p2[:, None]) / (T2 - T1)
    A3 = ((T3 - t) * p2[:, None] + (t - T2) * p3[:, None]) / (T3 - T2)
    B1 = ((T2 - t) * A1 + (t - T0) * A2) / (T2 - T0)
    B2 = ((T3 - t) * A2 + (t - T1) * A3) / (T3 - T1)
    C = ((T2 - t) * B1 + (t - T1) * B2) / (T2 - T1)
    C = C.reshape(-1, 3)
    if not cyclic:
        C = np.vstack([C, P[-1]])
    return C


def _resample(C, cyclic, m):
    """m punti equidistanti (per lunghezza d'arco) lungo la poligonale densa C."""
    Q = np.vstack([C, C[:1]]) if cyclic else C
    seg = np.linalg.norm(np.diff(Q, axis=0), axis=1)
    s = np.concatenate([[0.0], np.cumsum(seg)])
    L = float(s[-1])
    if L <= 1e-12:
        raise GuideError("zero length")
    st = np.arange(m) * (L / m) if cyclic else np.linspace(0.0, L, m)
    out = np.empty((m, 3))
    for k in range(3):
        out[:, k] = np.interp(st, s, Q[:, k])
    return out, st, L


def _reflect(v, x):
    c = float(v @ v)
    return x if c < 1e-30 else x - (2.0 * float(v @ x) / c) * v


class Guide:
    """Curva guida campionata: punti P, tangenti T, riferimento N1/N2, ascisse s (passo costante ds)."""

    def __init__(self, points, cyclic=False, up=(0.0, 0.0, 1.0), samples=None):
        P0 = _clean(points, cyclic)
        self.cyclic = bool(cyclic)
        C = _catmull_rom(P0, self.cyclic, SUB_PER_SEGMENT)
        m = samples or int(np.clip(len(P0) * SUB_PER_SEGMENT, MIN_SAMPLES, MAX_SAMPLES))
        P, s, L = _resample(C, self.cyclic, m)
        self.P, self.s, self.length = P, s, L
        self.ds = L / m if self.cyclic else L / (m - 1)

        # tangenti: differenze centrali
        if self.cyclic:
            T = np.roll(P, -1, axis=0) - np.roll(P, 1, axis=0)
        else:
            T = np.empty_like(P)
            T[1:-1] = P[2:] - P[:-2]
            T[0] = P[1] - P[0]
            T[-1] = P[-1] - P[-2]
        T = _unit(T)
        self.T = T

        # riferimento iniziale: "up" (z locale della curva) proiettato; se la curva parte lungo z, usa x
        up = np.asarray(up, float)
        if abs(float(T[0] @ _unit(up))) > 0.99:
            up = np.array([1.0, 0.0, 0.0])
        r = up - float(up @ T[0]) * T[0]
        r = r / np.linalg.norm(r)

        # trasporto a torsione minima (doppia riflessione)
        R = np.empty_like(P)
        R[0] = r
        for i in range(m - 1):
            R[i + 1] = self._step(P[i], P[i + 1], T[i], T[i + 1], R[i])
        if self.cyclic:
            r_end = self._step(P[-1], P[0], T[-1], T[0], R[-1])
            r_end = _unit(r_end - float(r_end @ T[0]) * T[0])
            # angolo con segno da r_end a R[0] attorno a T[0]
            phi = float(np.arctan2(np.cross(r_end, R[0]) @ T[0], r_end @ R[0]))
            self.holonomy = phi
            a = phi * s / L                      # rotazione 0 all'inizio, phi dopo un giro completo
            R = R * np.cos(a)[:, None] + np.cross(T, R) * np.sin(a)[:, None]
        else:
            self.holonomy = 0.0
        R = _unit(R - np.einsum("ij,ij->i", R, T)[:, None] * T)
        self.N1 = R
        self.N2 = np.cross(T, R)

    @staticmethod
    def _step(x0, x1, t0, t1, r0):
        v1 = x1 - x0
        rL = _reflect(v1, r0)
        tL = _reflect(v1, t0)
        return _reflect(t1 - tL, rL)

    # ------------------------------------------------------------------
    def frame_at(self, s):
        """Punto, tangente, N1, N2 alle ascisse s (array). Fuori da [0, L] (curve aperte) prosegue dritto."""
        s = np.asarray(s, float)
        m = len(self.P)
        if self.cyclic:
            u = np.mod(s, self.length) / self.ds
            i0 = np.floor(u).astype(np.int64) % m
            f = (u - np.floor(u))[:, None]
            i1 = (i0 + 1) % m
            extra = np.zeros_like(s)
        else:
            sc = np.clip(s, 0.0, self.length)
            u = sc / self.ds
            i0 = np.clip(np.floor(u).astype(np.int64), 0, m - 2)
            f = np.clip(u - i0, 0.0, 1.0)[:, None]
            i1 = i0 + 1
            extra = s - sc                                   # < 0 prima dell'inizio, > 0 dopo la fine
        P = self.P[i0] * (1 - f) + self.P[i1] * f
        T = _unit(self.T[i0] * (1 - f) + self.T[i1] * f)
        N1 = self.N1[i0] * (1 - f) + self.N1[i1] * f
        N1 = _unit(N1 - np.einsum("ij,ij->i", N1, T)[:, None] * T)
        N2 = np.cross(T, N1)
        P = P + extra[:, None] * T
        return P, T, N1, N2

    def min_radius(self, s0=0.0, s1=None):
        """Raggio di curvatura minimo nel tratto [s0, s1] (inf per un tratto dritto)."""
        if self.cyclic:
            dT = np.roll(self.T, -1, axis=0) - np.roll(self.T, 1, axis=0)
            k = np.linalg.norm(dT, axis=1) / (2.0 * self.ds)
            mask = np.ones(len(k), bool)
        else:
            k = np.zeros(len(self.T))
            k[1:-1] = np.linalg.norm(self.T[2:] - self.T[:-2], axis=1) / (2.0 * self.ds)
            s1 = self.length if s1 is None else s1
            mask = (self.s >= s0 - self.ds) & (self.s <= s1 + self.ds)
        kmax = float(k[mask].max()) if mask.any() else 0.0
        return np.inf if kmax < 1e-12 else 1.0 / kmax


def deform(verts, guide, z0, z1, mode="FIT"):
    """Porta i vertici della scultura dritta (asse z da z0 a z1) lungo la curva guida.
    Ritorna (nuovi vertici, ascissa usata alla fine della scultura)."""
    V = np.asarray(verts, float)
    if guide.cyclic or mode == "FIT":
        span = (z1 - z0) or 1.0
        s = (V[:, 2] - z0) * (guide.length / span)
        s_end = guide.length
    else:
        s = V[:, 2] - z0
        s_end = z1 - z0
    P, T, N1, N2 = guide.frame_at(s)
    out = P + V[:, 0:1] * N1 + V[:, 1:2] * N2
    return out, s_end


def section_radius(verts):
    """Distanza massima dei vertici dall'asse z (mezza larghezza della sezione)."""
    V = np.asarray(verts, float)
    return float(np.sqrt(V[:, 0] ** 2 + V[:, 1] ** 2).max()) if len(V) else 0.0
