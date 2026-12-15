# Hyperslice - (c) 2026 Drakan. SPDX-License-Identifier: GPL-3.0-or-later; see LICENSE.txt.
"""
curve_guide.py - lettura della curva guida da Blender (la matematica e' in sg1_curve.py).

Si usa la curva valutata (animazione, hook e modificatori compresi): Object.to_mesh() di una curva
senza Bevel/Extrude/riempimento da' la sua linea centrale come vertici collegati da spigoli.
Si usa solo la prima spline. Le coordinate sono quelle locali della curva, moltiplicate per la scala
dell'oggetto curva: posizione e rotazione dell'oggetto curva non contano (le copia "Align to curve").
"""
import numpy as np

# stati della curva guida (mostrati nel pannello)
OK, NO_CURVE, EMPTY, SURFACE = "OK", "NO_CURVE", "EMPTY", "SURFACE"


def is_curve(obj):
    return obj is not None and obj.type == "CURVE"


def first_spline_cyclic(obj):
    """Lettura veloce (per il pannello): la prima spline e' chiusa?"""
    try:
        sp = obj.data.splines
        return bool(len(sp) and sp[0].use_cyclic_u)
    except AttributeError:
        return False


def spline_count(obj):
    try:
        return len(obj.data.splines)
    except AttributeError:
        return 0


def _walk_first_component(co, edges):
    """Vertici della prima spline (componente che contiene il vertice 0) nell'ordine della linea."""
    n = len(co)
    adj = [[] for _ in range(n)]
    for a, b in edges:
        if a != b:
            adj[a].append(b)
            adj[b].append(a)
    # componente del vertice 0
    comp, stack, seen = [], [0], {0}
    while stack:
        v = stack.pop()
        comp.append(v)
        for w in adj[v]:
            if w not in seen:
                seen.add(w)
                stack.append(w)
    ends = [v for v in comp if len(adj[v]) == 1]
    cyclic = not ends and len(comp) > 2 and all(len(adj[v]) == 2 for v in comp)
    start = min(ends) if ends else 0
    order, prev, cur = [start], -1, start
    while True:
        nxt = [w for w in adj[cur] if w != prev]
        if not nxt:
            break
        w = min(nxt) if prev == -1 else nxt[0]
        if w == start:
            break
        if len(order) > len(comp):          # rami (non dovrebbero esserci): si ferma
            break
        order.append(w)
        prev, cur = cur, w
    return co[np.array(order)], cyclic


def sample(curve_obj, depsgraph):
    """Ritorna (punti (n, 3), chiusa, stato). Con stato != OK i punti sono None."""
    if not is_curve(curve_obj):
        return None, False, NO_CURVE
    ev = curve_obj.evaluated_get(depsgraph)
    me = ev.to_mesh()
    try:
        if me is None or len(me.vertices) < 2:
            return None, False, EMPTY
        if len(me.polygons):
            return None, False, SURFACE
        nv, ne = len(me.vertices), len(me.edges)
        co = np.empty(nv * 3)
        me.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        ed = np.empty(ne * 2, dtype=np.int64)
        me.edges.foreach_get("vertices", ed)
        if ne == 0:
            return None, False, EMPTY
        pts, cyclic = _walk_first_component(co, ed.reshape(-1, 2).tolist())
    finally:
        ev.to_mesh_clear()
    if len(pts) < 2:
        return None, False, EMPTY
    scale = np.array(curve_obj.matrix_world.to_scale(), float)
    return pts * scale[None, :], cyclic, OK
