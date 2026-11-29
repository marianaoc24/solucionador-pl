"""Pruebas del simplex revisado: debe dar lo mismo que el tabular, iteración por iteración."""
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.chdir(os.path.join(os.path.dirname(__file__), ".."))

from fractions import Fraction as F  # noqa: E402

from revisado import comparar, inversa, resolver_revisado  # noqa: E402
from simplex import Problema, resolver  # noqa: E402

# 1. Inversa con Gauss-Jordan
M = [[F(1), F(0), F(0)], [F(0), F(2), F(0)], [F(3), F(2), F(1)]]
Mi = inversa(M)
prod = [[sum(M[i][k] * Mi[k][j] for k in range(3)) for j in range(3)] for i in range(3)]
assert prod == [[1, 0, 0], [0, 1, 0], [0, 0, 1]], prod

# 2. Ejemplos de clase y del enunciado
casos = {
    "Wyndor": (Problema("max", [3, 5], [[1, 0], [0, 2], [3, 2]], ["<="] * 3, [4, 12, 18]), "optimo", 36),
    "E1": (Problema("max", [50, 80], [[2, 1], [1, 3], [0, 1]], ["<="] * 3, [100, 90, 40]), "optimo", None),
    "E2": (Problema("min", [4, 1], [[3, 1], [4, 3], [-1, -2]], ["=", ">=", ">="], [3, 6, -4]), "optimo", F(17, 5)),
    "E3": (Problema("max", [3, 2, 5], [[1, 2, 1], [3, 0, 2], [1, 4, 0]], ["<="] * 3, [430, 460, 420]), "optimo", 1350),
    "E4": (Problema("max", [1, 1], [[1, 1], [1, 1]], ["<=", ">="], [2, 5]), "infactible", None),
    "E5": (Problema("max", [1, 1], [[1, -1], [-1, 1]], ["<="] * 2, [1, 2]), "no_acotado", None),
    "E6": (Problema("max", [2, 4], [[1, 2], [1, 1]], ["<="] * 2, [5, 4]), "optimo", 10),
    "E7": (Problema("max", [3, 9], [[1, 4], [1, 2]], ["<="] * 2, [8, 4]), "optimo", 18),
    "Terapia": (Problema("min", [F("0.4"), F("0.5")], [[F("0.3"), F("0.1")], [F("0.5"), F("0.5")],
                [F("0.6"), F("0.4")]], ["<=", "=", ">="], [F("2.7"), 6, 6]), "optimo", F("5.25")),
}
for nombre, (p, estado, z) in casos.items():
    rt, rr = resolver(p), resolver_revisado(p)
    assert rr.estado == estado == rt.estado, (nombre, rr.estado, rt.estado)
    if z is not None:
        assert rr.z == z, (nombre, rr.z)
    filas = comparar(rt, rr)
    assert all(f["coinciden"] for f in filas), (nombre, filas)
    print(f"{nombre:8s} {rr.estado:11s} Z={rr.z}  pivotes={rr.num_iteraciones}  iguales al tabular: sí")

# 3. Problemas aleatorios: mismo estado, mismo Z y el mismo camino que el tabular
random.seed(11)
n_ok = 0
for t in range(300):
    n, m = random.randint(2, 4), random.randint(2, 4)
    p = Problema(random.choice(["max", "min"]),
                 [random.randint(-5, 10) for _ in range(n)],
                 [[random.randint(-3, 8) for _ in range(n)] for _ in range(m)],
                 [random.choice(["<=", "<=", ">=", "="]) for _ in range(m)],
                 [random.randint(-10, 30) for _ in range(m)])
    rt, rr = resolver(p), resolver_revisado(p)
    assert rt.estado == rr.estado, (t, rt.estado, rr.estado, p)
    assert rt.z == rr.z, (t, rt.z, rr.z)
    assert all(f["coinciden"] for f in comparar(rt, rr)), (t, p)
    n_ok += 1
print(f"OK: {len(casos)} ejemplos + {n_ok} problemas aleatorios; el revisado sigue el mismo camino que el tabular")
