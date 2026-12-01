"""
Generador de Código Intermedio (TAC - Código de Tres Direcciones) para StatScript.

Traduce el AST anotado a instrucciones secuenciales simples e incluye
una pasada básica de plegado de constantes (constant folding).
"""

from typing import Any, List, Optional, Tuple
from ast_nodes import (
    Programa, Bloque, FuncionDecl, SiStmt, MientrasStmt, RetornarStmt,
    CargarStmt, MostrarStmt, CalcularStmt, CalcularExpr, FiltrarStmt,
    OrdenarStmt, AgruparStmt, GraficarStmt, ExportarStmt, AsignacionStmt,
    LlamadaFunc, LlamadaStmt, Condicion, CondicionCompuesta, ExpresionBinaria,
    UnarioOp, Literal, Identificador, NodoAST, OPERADORES_SIMBOLO,
)


class TACGenerator:
    """Genera instrucciones TAC de tres direcciones con plegado de constantes."""

    def __init__(self) -> None:
        self.instructions: List[str] = []
        self.temp_count = 0
        self.label_count = 0
        self.optimizations_applied = 0

    def generate(self, programa: Programa) -> List[str]:
        """Genera la secuencia completa de código intermedio para un programa."""
        self.instructions = []
        self.temp_count = 0
        self.label_count = 0
        self.optimizations_applied = 0

        for stmt in programa.sentencias:
            self._gen_stmt(stmt)

        return self.instructions

    def format_code(self) -> str:
        """Devuelve el código TAC numerado listo para impresión."""
        if not self.instructions:
            return "  (sin instrucciones TAC)"
        return "\n".join(
            f"  {idx:>3}: {inst}" for idx, inst in enumerate(self.instructions, 1)
        )

    def _new_temp(self) -> str:
        self.temp_count += 1
        return f"t{self.temp_count}"

    def _new_label(self, prefix: str = "L") -> str:
        self.label_count += 1
        return f"{prefix}{self.label_count}"

    def _emit(self, inst: str) -> None:
        self.instructions.append(inst)

    # ── Plegado de constantes ──

    def _try_fold(self, nodo: Optional[NodoAST]) -> Tuple[bool, Any]:
        """Intenta evaluar en tiempo de compilación expresiones puramente constantes."""
        if isinstance(nodo, Literal):
            return True, nodo.valor

        if isinstance(nodo, UnarioOp) and nodo.operador == "MENOS":
            ok, val = self._try_fold(nodo.operando)
            if ok and isinstance(val, (int, float)):
                self.optimizations_applied += 1
                return True, -val

        if isinstance(nodo, ExpresionBinaria):
            ok_l, lval = self._try_fold(nodo.izquierda)
            ok_r, rval = self._try_fold(nodo.derecha)
            if ok_l and ok_r:
                if isinstance(lval, (int, float)) and isinstance(rval, (int, float)):
                    if nodo.operador == "MAS":
                        self.optimizations_applied += 1
                        return True, lval + rval
                    if nodo.operador == "MENOS":
                        self.optimizations_applied += 1
                        return True, lval - rval
                    if nodo.operador == "MULTIPLICAR":
                        self.optimizations_applied += 1
                        return True, lval * rval
                    if nodo.operador == "DIVIDIR" and rval != 0:
                        self.optimizations_applied += 1
                        return True, lval / rval
                    if nodo.operador == "MODULO" and rval != 0:
                        self.optimizations_applied += 1
                        return True, lval % rval
                elif nodo.operador == "MAS" and isinstance(lval, str) and isinstance(rval, str):
                    self.optimizations_applied += 1
                    return True, lval + rval

        return False, None

    # ── Generación de sentencias ──

    def _gen_stmt(self, nodo: Optional[NodoAST]) -> None:
        if nodo is None:
            return

        if isinstance(nodo, FuncionDecl):
            self._emit(f"FUNC_BEGIN {nodo.nombre}")
            for p in nodo.parametros:
                self._emit(f"PARAM {p.nombre}")
            if nodo.cuerpo:
                for inner in nodo.cuerpo.sentencias:
                    self._gen_stmt(inner)
            self._emit(f"FUNC_END {nodo.nombre}")

        elif isinstance(nodo, Bloque):
            for inner in nodo.sentencias:
                self._gen_stmt(inner)

        elif isinstance(nodo, SiStmt):
            cond_val = self._gen_expr(nodo.condicion)
            lbl_else = self._new_label("L")
            self._emit(f"if_false {cond_val} goto {lbl_else}")
            if nodo.entonces:
                self._gen_stmt(nodo.entonces)
            if nodo.sino is not None:
                lbl_end = self._new_label("L")
                self._emit(f"goto {lbl_end}")
                self._emit(f"{lbl_else}:")
                self._gen_stmt(nodo.sino)
                self._emit(f"{lbl_end}:")
            else:
                self._emit(f"{lbl_else}:")

        elif isinstance(nodo, MientrasStmt):
            lbl_start = self._new_label("L")
            lbl_end = self._new_label("L")
            self._emit(f"{lbl_start}:")
            cond_val = self._gen_expr(nodo.condicion)
            self._emit(f"if_false {cond_val} goto {lbl_end}")
            if nodo.cuerpo:
                self._gen_stmt(nodo.cuerpo)
            self._emit(f"goto {lbl_start}")
            self._emit(f"{lbl_end}:")

        elif isinstance(nodo, RetornarStmt):
            if nodo.expresion is not None:
                val = self._gen_expr(nodo.expresion)
                self._emit(f"RETURN {val}")
            else:
                self._emit("RETURN")

        elif isinstance(nodo, CargarStmt):
            self._emit(f"LOAD_CSV {nodo.archivo!r}")

        elif isinstance(nodo, MostrarStmt):
            if nodo.expresion is not None:
                val = self._gen_expr(nodo.expresion)
                self._emit(f"PRINT {val}")
            else:
                self._emit(f"PRINT_OBJ {nodo.objetivo}")

        elif isinstance(nodo, CalcularStmt):
            cols = ", ".join(nodo.columnas) if nodo.columnas else nodo.columna
            tmp = self._new_temp()
            self._emit(f"{tmp} = STAT {nodo.funcion}, {cols}")
            if nodo.operador_extra and nodo.operando_extra is not None:
                op_sym = OPERADORES_SIMBOLO.get(nodo.operador_extra, nodo.operador_extra)
                opnd = self._gen_expr(nodo.operando_extra)
                tmp2 = self._new_temp()
                self._emit(f"{tmp2} = {tmp} {op_sym} {opnd}")

        elif isinstance(nodo, FiltrarStmt):
            cond_val = self._gen_expr(nodo.condicion)
            self._emit(f"FILTER {cond_val}")

        elif isinstance(nodo, OrdenarStmt):
            orden = nodo.orden or "ascendente"
            self._emit(f"SORT {nodo.columna}, {orden}")

        elif isinstance(nodo, AgruparStmt):
            self._emit(f"GROUP {nodo.columna}")

        elif isinstance(nodo, GraficarStmt):
            cols = ", ".join(nodo.columnas) if nodo.columnas else nodo.columna
            self._emit(f"CHART {nodo.tipo}, {cols}")

        elif isinstance(nodo, ExportarStmt):
            self._emit(f"EXPORT_CSV {nodo.archivo!r}")

        elif isinstance(nodo, AsignacionStmt):
            val = self._gen_expr(nodo.expresion)
            self._emit(f"{nodo.nombre} = {val}")

        elif isinstance(nodo, LlamadaStmt) and nodo.llamada:
            self._gen_expr(nodo.llamada)

    # ── Generación de expresiones ──

    def _gen_expr(self, nodo: Optional[NodoAST]) -> str:
        if nodo is None:
            return "None"

        folded, val = self._try_fold(nodo)
        if folded:
            return repr(val)

        if isinstance(nodo, Literal):
            return repr(nodo.valor)

        if isinstance(nodo, Identificador):
            return nodo.nombre

        if isinstance(nodo, UnarioOp):
            opnd = self._gen_expr(nodo.operando)
            tmp = self._new_temp()
            op_sym = OPERADORES_SIMBOLO.get(nodo.operador, nodo.operador)
            self._emit(f"{tmp} = {op_sym}{opnd}")
            return tmp

        if isinstance(nodo, ExpresionBinaria):
            izq = self._gen_expr(nodo.izquierda)
            der = self._gen_expr(nodo.derecha)
            op_sym = OPERADORES_SIMBOLO.get(nodo.operador, nodo.operador)
            tmp = self._new_temp()
            self._emit(f"{tmp} = {izq} {op_sym} {der}")
            return tmp

        if isinstance(nodo, Condicion):
            if nodo.operador == "BOOL":
                return self._gen_expr(nodo.izquierda)
            izq = self._gen_expr(nodo.izquierda)
            der = self._gen_expr(nodo.derecha)
            op_sym = OPERADORES_SIMBOLO.get(nodo.operador, nodo.operador)
            tmp = self._new_temp()
            self._emit(f"{tmp} = {izq} {op_sym} {der}")
            return tmp

        if isinstance(nodo, CondicionCompuesta):
            if nodo.derecha is None:
                izq = self._gen_expr(nodo.izquierda)
                tmp = self._new_temp()
                self._emit(f"{tmp} = NO {izq}")
                return tmp
            izq = self._gen_expr(nodo.izquierda)
            der = self._gen_expr(nodo.derecha)
            tmp = self._new_temp()
            self._emit(f"{tmp} = {izq} {nodo.operador_logico.upper()} {der}")
            return tmp

        if isinstance(nodo, LlamadaFunc):
            arg_vals = [self._gen_expr(arg) for arg in nodo.argumentos]
            for av in arg_vals:
                self._emit(f"ARG {av}")
            tmp = self._new_temp()
            self._emit(f"{tmp} = CALL {nodo.nombre}, {len(arg_vals)}")
            return tmp

        if isinstance(nodo, CalcularExpr):
            cols = ", ".join(nodo.columnas)
            tmp = self._new_temp()
            self._emit(f"{tmp} = STAT {nodo.funcion}, {cols}")
            if nodo.operador_extra and nodo.operando_extra is not None:
                op_sym = OPERADORES_SIMBOLO.get(nodo.operador_extra, nodo.operador_extra)
                opnd = self._gen_expr(nodo.operando_extra)
                tmp2 = self._new_temp()
                self._emit(f"{tmp2} = {tmp} {op_sym} {opnd}")
                return tmp2
            return tmp

        return str(nodo)
