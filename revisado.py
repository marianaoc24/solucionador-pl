"""
Método Simplex revisado (forma matricial), con Gran M.

Hace lo mismo que el simplex tabular de simplex.py, pero sin cargar todo el
tablero. En cada iteración solo trabaja con la matriz base B y su inversa B⁻¹,
como en la clase del 22 de octubre:

    B      = columnas de A de las variables básicas
    x_B    = B⁻¹ · b                  (valores de las variables básicas)
    c_B    = costos de las variables básicas
    y      = c_B · B⁻¹                (precios simplex)
    Z      = c_B · x_B                (valor de la función objetivo)
    d_j    = y · A_j − c_j            (costo reducido = coeficiente del renglón 0)
    α      = B⁻¹ · A_e                (columna de la variable que entra)

Reglas (las mismas del tabular):
  - Si todos los d_j son >= 0, la solución es óptima.
  - Entra la variable con el d_j más negativo.
  - Sale la de menor razón x_B[i] / α[i], solo con α[i] > 0.
  - Si ningún α[i] es positivo, el problema es no acotado.
  - Si al final queda una artificial con valor positivo, es infactible.

La preparación (holguras, excesos, artificiales y la M) es la misma del tabular.
B⁻¹ se calcula con eliminación de Gauss-Jordan programada aquí, con fracciones
exactas; no se usa ninguna librería para resolver.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from fractions import Fraction

from simplex import MNum, Problema, fmt


@dataclass
class IteracionRevisada:
    numero: int
    basicas: list          # nombres de las variables básicas (en orden de renglón)
    B: list                # matriz base (m x m)
    B_inv: list            # su inversa
    x_B: list              # B⁻¹ · b
    c_B: list              # costos de las básicas (MNum)
    y: list                # precios simplex c_B · B⁻¹ (MNum)
    z: MNum                # c_B · x_B
    costos_reducidos: dict  # d_j de cada variable NO básica (MNum)
    entra: str | None = None
    alfa: list = field(default_factory=list)       # B⁻¹ · A_e
    cocientes: list = field(default_factory=list)  # (renglón, texto)
    sale: str | None = None
    nota: str = ""


@dataclass
class ResultadoRevisado:
    estado: str             # "optimo", "no_acotado", "infactible"
    iteraciones: list
    columnas: list
    tipos: dict
    valores: dict
    z: Fraction | None
    mensaje: str = ""
    sentido: str = "max"

    @property
    def num_iteraciones(self) -> int:
        """Número de cambios de base (pivotes)."""
        return sum(1 for it in self.iteraciones if it.sale is not None)


# --------------------------------------------------------------------------
# Álgebra con fracciones (sin librerías)
# --------------------------------------------------------------------------
def inversa(M: list) -> list:
    """Inversa de una matriz cuadrada por Gauss-Jordan: [M | I] -> [I | M⁻¹]."""
    n = len(M)
    aum = [list(map(Fraction, fila)) + [Fraction(int(i == j)) for j in range(n)] for i, fila in enumerate(M)]
    for col in range(n):
        piv = next((f for f in range(col, n) if aum[f][col] != 0), None)
        if piv is None:
            raise ValueError("La matriz base no es invertible.")
        aum[col], aum[piv] = aum[piv], aum[col]
        p = aum[col][col]
        aum[col] = [v / p for v in aum[col]]
        for f in range(n):
            if f != col and aum[f][col] != 0:
                k = aum[f][col]
                aum[f] = [a - k * c for a, c in zip(aum[f], aum[col])]
    return [fila[n:] for fila in aum]


def mat_vec(M: list, v: list) -> list:
    return [sum((a * b for a, b in zip(fila, v)), Fraction(0)) for fila in M]


def fila_por_mat(v: list, M: list) -> list:
    """Vector fila (MNum) por matriz (Fraction)."""
    n = len(M[0])
    return [sum((v[i] * M[i][j] for i in range(len(v))), MNum(0)) for j in range(n)]


# --------------------------------------------------------------------------
# Preparación: igual que en el tabular
# --------------------------------------------------------------------------
def preparar(p: Problema):
    """Devuelve columnas, tipos, A aumentada (por columnas), b, costos (MNum) y base inicial."""
    m = len(p.b)
    A = [fila[:] for fila in p.A]
    b = p.b[:]
    signos = p.signos[:]
    for i in range(m):
        if b[i] < 0:   # lado derecho negativo: multiplicar por -1
            A[i] = [-v for v in A[i]]
            b[i] = -b[i]
            signos[i] = {"<=": ">=", ">=": "<=", "=": "="}[signos[i]]
    c = p.c[:] if p.sentido == "max" else [-v for v in p.c]   # min Z = max (-Z)

    columnas = list(p.nombres)
    tipos = {nm: "decision" for nm in columnas}
    costos = {nm: MNum(cj) for nm, cj in zip(columnas, c)}
    col = {nm: [A[i][j] for i in range(m)] for j, nm in enumerate(columnas)}
    base = [""] * m
    ns = ne = na = 0

    def agregar(nombre, tipo, fila, valor, costo):
        columnas.append(nombre)
        tipos[nombre] = tipo
        costos[nombre] = costo
        col[nombre] = [Fraction(valor) if k == fila else Fraction(0) for k in range(m)]

    for i in range(m):
        if signos[i] == "<=":
            ns += 1
            agregar(f"S{ns}", "holgura", i, 1, MNum(0))
            base[i] = f"S{ns}"
        elif signos[i] == ">=":
            ne += 1
            na += 1
            agregar(f"E{ne}", "exceso", i, -1, MNum(0))
            agregar(f"A{na}", "artificial", i, 1, MNum(0, -1))   # costo -M
            base[i] = f"A{na}"
        else:
            na += 1
            agregar(f"A{na}", "artificial", i, 1, MNum(0, -1))
            base[i] = f"A{na}"
    return columnas, tipos, col, b, costos, base


# --------------------------------------------------------------------------
# Método
# --------------------------------------------------------------------------
def resolver_revisado(p: Problema, max_iter: int = 100) -> ResultadoRevisado:
    columnas, tipos, col, b, costos, base = preparar(p)
    m = len(b)
    iteraciones = []
    estado, mensaje = "optimo", ""

    for k in range(max_iter + 1):
        B = [[col[nb][i] for nb in base] for i in range(m)]
        B_inv = inversa(B)
        x_B = mat_vec(B_inv, b)
        c_B = [costos[nb] for nb in base]
        y = fila_por_mat(c_B, B_inv)
        z = sum((cb * xb for cb, xb in zip(c_B, x_B)), MNum(0))
        no_basicas = [nm for nm in columnas if nm not in base]
        d = {nm: sum((y[i] * col[nm][i] for i in range(m)), MNum(0)) - costos[nm] for nm in no_basicas}
        it = IteracionRevisada(numero=k, basicas=base[:], B=B, B_inv=B_inv, x_B=x_B, c_B=c_B,
                               y=y, z=z, costos_reducidos=d)
        iteraciones.append(it)

        negativos = [nm for nm in no_basicas if d[nm] < 0]
        if not negativos:
            break
        # Entra el d_j más negativo (desempate: el primero en el orden de columnas)
        e = min(negativos, key=lambda nm: (d[nm], columnas.index(nm)))
        it.entra = e
        alfa = mat_vec(B_inv, col[e])
        it.alfa = alfa
        mejor = None
        for i in range(m):
            if alfa[i] > 0:
                q = x_B[i] / alfa[i]
                it.cocientes.append((i + 1, f"{fmt(x_B[i])} ÷ {fmt(alfa[i])} = {fmt(q)}"))
                if mejor is None or q < mejor[0]:
                    mejor = (q, i)
            else:
                it.cocientes.append((i + 1, "no se puede (α ≤ 0)"))
        if mejor is None:
            estado = "no_acotado"
            mensaje = (f"Ningún α es positivo en la columna de {e}: ninguna variable puede salir "
                       "y Z crece sin límite.")
            break
        r = mejor[1]
        it.sale = base[r]
        base[r] = e
    else:
        estado = "no_acotado"
        mensaje = "Se alcanzó el número máximo de iteraciones."

    final = iteraciones[-1]
    valores = {nm: Fraction(0) for nm in columnas}
    for nb, v in zip(final.basicas, final.x_B):
        valores[nb] = v

    zval = None
    if estado == "optimo":
        art = [nb for nb in final.basicas if tipos[nb] == "artificial" and valores[nb] > 0]
        if art:
            estado = "infactible"
            mensaje = (f"La variable artificial {', '.join(art)} quedó positiva en la base final: "
                       "el problema no tiene solución factible.")
        else:
            zval = final.z.a if p.sentido == "max" else -final.z.a
            mensaje = "Todos los costos reducidos son ≥ 0: la solución es óptima."

    return ResultadoRevisado(estado=estado, iteraciones=iteraciones, columnas=columnas, tipos=tipos,
                             valores=valores, z=zval, mensaje=mensaje, sentido=p.sentido)


def comparar(tabular, revisado: ResultadoRevisado) -> list:
    """Filas para comparar los dos métodos iteración por iteración.

    tabular: Resultado de simplex.resolver. Se omite su tablero "con M" sin depurar,
    porque el revisado ya arranca con los costos reducidos correctos.
    """
    tab = [it for it in tabular.iteraciones]
    if len(tab) > 1 and tab[0].numero == 0 and tab[1].numero == 0:
        tab = tab[1:]
    filas = []
    for k in range(max(len(tab), len(revisado.iteraciones))):
        t = tab[k] if k < len(tab) else None
        r = revisado.iteraciones[k] if k < len(revisado.iteraciones) else None
        filas.append({
            "iteracion": k,
            "tab_basicas": ", ".join(t.basicas) if t else "—",
            "tab_entra": (t.entra or "—") if t else "—",
            "tab_sale": (t.sale or "—") if t else "—",
            "tab_z": fmt(t.z) if t else "—",
            "rev_basicas": ", ".join(r.basicas) if r else "—",
            "rev_entra": (r.entra or "—") if r else "—",
            "rev_sale": (r.sale or "—") if r else "—",
            "rev_z": fmt(r.z) if r else "—",
            "coinciden": bool(t and r and t.basicas == r.basicas and t.z == r.z
                              and (t.entra or None) == (r.entra or None)),
        })
    return filas
