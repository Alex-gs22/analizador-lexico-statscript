"""
Intérprete directo del AST para StatScript.

Ejecuta programas completos incluyendo funciones con recursión,
control de flujo (si/sino, mientras), operaciones aritméticas y
procesamiento real de datos tabulares CSV.
"""

import csv
import math
import statistics
from pathlib import Path
from typing import Any, Dict, List, Optional

from errors import ErrorReporter
from utils import (
    PROJECT_ROOT,
    resolve_csv_path,
    parse_cell_value,
    format_table,
    render_ascii_chart,
)
from ast_nodes import (
    Programa, Bloque, FuncionDecl, SiStmt, MientrasStmt, RetornarStmt,
    CargarStmt, MostrarStmt, CalcularStmt, CalcularExpr, FiltrarStmt,
    OrdenarStmt, AgruparStmt, GraficarStmt, ExportarStmt, AsignacionStmt,
    LlamadaFunc, LlamadaStmt, Condicion, CondicionCompuesta, ExpresionBinaria,
    UnarioOp, Literal, Identificador, NodoAST, OPERADORES_SIMBOLO,
)


class _ReturnSignal(Exception):
    """Excepción interna para propagar valores de retorno desde funciones."""

    def __init__(self, value: Any) -> None:
        self.value = value
        super().__init__()


class RuntimeErrorSignal(Exception):
    """Se lanza cuando ocurre un error en tiempo de ejecución ya reportado."""


class Interpreter:
    """Evalúa directamente el AST de StatScript mediante el patrón Visitor."""

    MAX_RECURSION_DEPTH = 500
    MAX_LOOP_ITERATIONS = 100_000

    def __init__(
        self,
        error_reporter: ErrorReporter,
        source_path: Optional[str] = None,
        output_dir: Optional[str] = None,
        emit_stdout: bool = True,
    ) -> None:
        self.error_reporter = error_reporter
        self.source_path = source_path
        self.output_dir = Path(output_dir) if output_dir else (PROJECT_ROOT / "output")
        self.emit_stdout = emit_stdout

        self.global_env: Dict[str, Any] = {}
        self.frames: List[List[Dict[str, Any]]] = [[self.global_env]]
        self.functions: Dict[str, FuncionDecl] = {}

        self.original_data: List[Dict[str, Any]] = []
        self.data: List[Dict[str, Any]] = []
        self.columns: List[str] = []
        self.output: List[str] = []

    def execute(self, programa: Programa) -> List[str]:
        """Registra funciones y ejecuta secuencialmente las sentencias del programa."""
        for stmt in programa.sentencias:
            if isinstance(stmt, FuncionDecl):
                self.functions[stmt.nombre] = stmt

        for stmt in programa.sentencias:
            if isinstance(stmt, FuncionDecl):
                continue
            self._exec_stmt(stmt)

        return self.output

    def _emit(self, text: str) -> None:
        self.output.append(text)
        if self.emit_stdout:
            print(text)

    def _runtime_error(self, line: int, column: int, message: str) -> None:
        self.error_reporter.report("RUNTIME", line, column, message)
        raise RuntimeErrorSignal(message)

    # ── Manejo de variables y marcos de ejecución ──

    def _lookup_var(
        self,
        name: str,
        line: int,
        column: int,
        row: Optional[Dict[str, Any]] = None,
    ) -> Any:
        for scope in reversed(self.frames[-1]):
            if name in scope:
                return scope[name]
        if name in self.global_env:
            return self.global_env[name]
        if row is not None and name in row:
            return row[name]
        self._runtime_error(line, column, f"Variable o columna '{name}' no definida en tiempo de ejecución")

    def _assign_var(self, name: str, value: Any) -> None:
        for scope in reversed(self.frames[-1]):
            if name in scope:
                scope[name] = value
                return
        self.frames[-1][-1][name] = value

    def _is_bound_scalar(self, name: str) -> bool:
        for scope in reversed(self.frames[-1]):
            if name in scope:
                return True
        return name in self.global_env

    def _expr_uses_columns(self, nodo: Optional[NodoAST]) -> bool:
        if nodo is None or not self.columns:
            return False
        if isinstance(nodo, Identificador):
            return nodo.nombre in self.columns and not self._is_bound_scalar(nodo.nombre)
        if isinstance(nodo, UnarioOp):
            return self._expr_uses_columns(nodo.operando)
        if isinstance(nodo, ExpresionBinaria):
            return self._expr_uses_columns(nodo.izquierda) or self._expr_uses_columns(nodo.derecha)
        if isinstance(nodo, LlamadaFunc):
            return any(self._expr_uses_columns(arg) for arg in nodo.argumentos)
        return False

    # ── Ejecución de sentencias ──

    def _exec_stmt(self, nodo: Optional[NodoAST]) -> None:
        if nodo is None:
            return

        if isinstance(nodo, Bloque):
            self.frames[-1].append({})
            try:
                for inner in nodo.sentencias:
                    self._exec_stmt(inner)
            finally:
                self.frames[-1].pop()

        elif isinstance(nodo, SiStmt):
            if self._to_bool(self._eval_expr(nodo.condicion)):
                if nodo.entonces:
                    self._exec_stmt(nodo.entonces)
            elif nodo.sino is not None:
                self._exec_stmt(nodo.sino)

        elif isinstance(nodo, MientrasStmt):
            iterations = 0
            while self._to_bool(self._eval_expr(nodo.condicion)):
                iterations += 1
                if iterations > self.MAX_LOOP_ITERATIONS:
                    self._runtime_error(
                        nodo.line,
                        nodo.column,
                        f"Ciclo 'mientras' excedió el límite de {self.MAX_LOOP_ITERATIONS} iteraciones",
                    )
                if nodo.cuerpo:
                    self._exec_stmt(nodo.cuerpo)

        elif isinstance(nodo, RetornarStmt):
            val = self._eval_expr(nodo.expresion) if nodo.expresion is not None else None
            raise _ReturnSignal(val)

        elif isinstance(nodo, CargarStmt):
            self._exec_cargar(nodo)

        elif isinstance(nodo, MostrarStmt):
            self._exec_mostrar(nodo)

        elif isinstance(nodo, CalcularStmt):
            res = self._compute_stat(
                nodo.funcion,
                nodo.columnas or [nodo.columna],
                nodo.operador_extra,
                nodo.operando_extra,
                nodo.line,
                nodo.column,
            )
            cols_label = ", ".join(nodo.columnas) if nodo.columnas else nodo.columna
            if isinstance(res, float):
                self._emit(f"  {nodo.funcion}({cols_label}) = {res:.4f}".rstrip("0").rstrip("."))
            else:
                self._emit(f"  {nodo.funcion}({cols_label}) = {res}")

        elif isinstance(nodo, FiltrarStmt):
            self._exec_filtrar(nodo)

        elif isinstance(nodo, OrdenarStmt):
            self._exec_ordenar(nodo)

        elif isinstance(nodo, AgruparStmt):
            self._exec_agrupar(nodo)

        elif isinstance(nodo, GraficarStmt):
            self._exec_graficar(nodo)

        elif isinstance(nodo, ExportarStmt):
            self._exec_exportar(nodo)

        elif isinstance(nodo, AsignacionStmt):
            self._exec_asignacion(nodo)

        elif isinstance(nodo, LlamadaStmt) and nodo.llamada:
            self._eval_call(nodo.llamada)

    def _exec_cargar(self, stmt: CargarStmt) -> None:
        csv_path = resolve_csv_path(stmt.archivo, self.source_path)
        if csv_path is None:
            self._runtime_error(stmt.line, stmt.column, f"Archivo CSV no encontrado: '{stmt.archivo}'")

        with open(csv_path, "r", encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            if not reader.fieldnames:
                self._runtime_error(stmt.line, stmt.column, f"El archivo CSV '{stmt.archivo}' no contiene encabezados")
            self.columns = [c.strip() for c in reader.fieldnames]
            rows: List[Dict[str, Any]] = []
            for raw_row in reader:
                parsed = {k.strip(): parse_cell_value(v or "") for k, v in raw_row.items() if k is not None}
                rows.append(parsed)

        self.original_data = rows
        self.data = [dict(r) for r in rows]
        self._emit(f"  Cargado '{stmt.archivo}': {len(self.data)} registros, {len(self.columns)} columnas")

    def _exec_mostrar(self, stmt: MostrarStmt) -> None:
        if stmt.expresion is not None:
            val = self._eval_expr(stmt.expresion)
            self._emit(f"  {val}")
            return

        obj = stmt.objetivo.lower()
        if obj == "datos":
            self._emit(format_table(self.columns, self.data))
        elif obj == "columnas":
            self._emit("  Columnas: " + ", ".join(self.columns))
        elif obj == "registros":
            self._emit(f"  Total de registros activos: {len(self.data)}")
        else:
            val = self._lookup_var(stmt.objetivo, stmt.line, stmt.column)
            self._emit(f"  {val}")

    def _exec_asignacion(self, stmt: AsignacionStmt) -> None:
        if self._expr_uses_columns(stmt.expresion) and self.data:
            computed: List[Any] = []
            for row in self.data:
                val = self._eval_expr(stmt.expresion, row=row)
                row[stmt.nombre] = val
                computed.append(val)
            if stmt.nombre not in self.columns:
                self.columns.append(stmt.nombre)
            self._assign_var(stmt.nombre, computed)
            self._emit(f"  Columna derivada '{stmt.nombre}' calculada ({len(computed)} registros)")
        else:
            val = self._eval_expr(stmt.expresion)
            self._assign_var(stmt.nombre, val)

    def _exec_filtrar(self, stmt: FiltrarStmt) -> None:
        base = self.original_data if self.original_data else self.data
        filtered: List[Dict[str, Any]] = []
        for row in base:
            if self._to_bool(self._eval_expr(stmt.condicion, row=row)):
                filtered.append(dict(row))
        self.data = filtered
        self._emit(f"  Filtrado: {len(self.data)} de {len(base)} registros cumplen la condición")

    def _exec_ordenar(self, stmt: OrdenarStmt) -> None:
        reverse = stmt.orden.lower() == "descendente"
        col = stmt.columna

        def sort_key(row: Dict[str, Any]):
            val = row.get(col, "")
            if isinstance(val, (int, float)):
                return (0, float(val), "")
            return (1, 0.0, str(val))

        self.data.sort(key=sort_key, reverse=reverse)
        sentido = "descendente" if reverse else "ascendente"
        self._emit(f"  Ordenado por '{col}' ({sentido})")

    def _exec_agrupar(self, stmt: AgruparStmt) -> None:
        col = stmt.columna
        groups: Dict[Any, int] = {}
        for row in self.data:
            key = row.get(col, "(vacío)")
            groups[key] = groups.get(key, 0) + 1
        summary = ", ".join(f"{k}: {v}" for k, v in groups.items())
        self._emit(f"  Agrupado por '{col}' -> {{{summary}}}")

    def _exec_graficar(self, stmt: GraficarStmt) -> None:
        cols = stmt.columnas or [stmt.columna]
        tipo = stmt.tipo.lower()
        labels: List[str] = []
        first_vals: List[float] = []
        second_vals: Optional[List[float]] = [] if len(cols) == 2 else None

        label_col = next((c for c in self.columns if c not in cols), None)

        if tipo in ("barras", "pastel") and len(cols) == 1 and self.data and isinstance(self.data[0].get(cols[0]), str):
            counts: Dict[str, int] = {}
            for row in self.data:
                key = str(row.get(cols[0], ""))
                counts[key] = counts.get(key, 0) + 1
            labels = list(counts.keys())
            first_vals = [float(v) for v in counts.values()]
        else:
            for idx, row in enumerate(self.data, 1):
                v1 = row.get(cols[0])
                if not isinstance(v1, (int, float)):
                    continue
                if second_vals is not None:
                    v2 = row.get(cols[1])
                    if not isinstance(v2, (int, float)):
                        continue
                    second_vals.append(float(v2))
                lb = str(row.get(label_col, f"#{idx}")) if label_col else f"#{idx}"
                labels.append(lb)
                first_vals.append(float(v1))

        chart = render_ascii_chart(
            tipo,
            labels,
            first_vals,
            second_values=second_vals,
            title=f"({', '.join(cols)})",
        )
        self._emit(chart)

    def _exec_exportar(self, stmt: ExportarStmt) -> None:
        target = Path(stmt.archivo)
        if not target.is_absolute():
            self.output_dir.mkdir(parents=True, exist_ok=True)
            target = self.output_dir / target

        with open(target, "w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=self.columns)
            writer.writeheader()
            for row in self.data:
                writer.writerow({c: row.get(c, "") for c in self.columns})

        self._emit(f"  Exportado '{target.name}' ({len(self.data)} registros)")

    # ── Cálculos estadísticos ──

    def _compute_stat(
        self,
        func: str,
        cols: List[str],
        operador_extra: Optional[str],
        operando_extra: Optional[NodoAST],
        line: int,
        column: int,
    ) -> Any:
        func_name = func.lower()

        if func_name == "conteo":
            col = cols[0]
            if col.lower() == "registros":
                base_val: Any = len(self.data)
            else:
                base_val = sum(1 for r in self.data if r.get(col, "") != "")
            if operador_extra and operando_extra is not None:
                rhs = self._eval_expr(operando_extra)
                return self._apply_arithmetic(operador_extra, base_val, rhs, operando_extra.line, operando_extra.column)
            return base_val

        if func_name == "correlacion":
            col1, col2 = cols[0], cols[1]
            pairs = [
                (float(r[col1]), float(r[col2]))
                for r in self.data
                if isinstance(r.get(col1), (int, float)) and isinstance(r.get(col2), (int, float))
            ]
            if len(pairs) < 2:
                return 0.0
            xs = [p[0] for p in pairs]
            ys = [p[1] for p in pairs]
            mx = sum(xs) / len(xs)
            my = sum(ys) / len(ys)
            num = sum((x - mx) * (y - my) for x, y in pairs)
            den = math.sqrt(sum((x - mx) ** 2 for x in xs) * sum((y - my) ** 2 for y in ys))
            base_val = 0.0 if den == 0 else num / den
            if operador_extra and operando_extra is not None:
                rhs = self._eval_expr(operando_extra)
                return self._apply_arithmetic(operador_extra, base_val, rhs, operando_extra.line, operando_extra.column)
            return base_val

        col = cols[0]
        if (
            operador_extra
            and isinstance(operando_extra, Identificador)
            and operando_extra.nombre in self.columns
            and not self._is_bound_scalar(operando_extra.nombre)
        ):
            col2 = operando_extra.nombre
            values = []
            for r in self.data:
                v1, v2 = r.get(col), r.get(col2)
                if isinstance(v1, (int, float)) and isinstance(v2, (int, float)):
                    values.append(
                        self._apply_arithmetic(operador_extra, v1, v2, operando_extra.line, operando_extra.column)
                    )
            return self._reduce_stat(func_name, values, line, column)

        values = [r[col] for r in self.data if isinstance(r.get(col), (int, float))]
        if func_name == "moda" and not values:
            values = [r[col] for r in self.data if r.get(col, "") != ""]

        base_val = self._reduce_stat(func_name, values, line, column)
        if operador_extra and operando_extra is not None:
            rhs = self._eval_expr(operando_extra)
            return self._apply_arithmetic(operador_extra, base_val, rhs, operando_extra.line, operando_extra.column)
        return base_val

    def _reduce_stat(self, func_name: str, values: List[Any], line: int, column: int) -> Any:
        if not values:
            self._runtime_error(line, column, f"No hay valores disponibles para calcular '{func_name}'")

        if func_name == "promedio":
            return statistics.mean(values)
        if func_name == "mediana":
            return statistics.median(values)
        if func_name == "moda":
            return statistics.mode(values)
        if func_name == "desviacion":
            return statistics.stdev(values) if len(values) >= 2 else 0.0
        if func_name == "varianza":
            return statistics.variance(values) if len(values) >= 2 else 0.0
        if func_name == "suma":
            return sum(values)
        if func_name == "minimo":
            return min(values)
        if func_name == "maximo":
            return max(values)
        self._runtime_error(line, column, f"Función estadística desconocida: '{func_name}'")

    # ── Evaluación de expresiones y llamadas ──

    def _eval_expr(self, nodo: Optional[NodoAST], row: Optional[Dict[str, Any]] = None) -> Any:
        if nodo is None:
            return None

        if isinstance(nodo, Literal):
            return nodo.valor

        if isinstance(nodo, Identificador):
            return self._lookup_var(nodo.nombre, nodo.line, nodo.column, row=row)

        if isinstance(nodo, UnarioOp):
            val = self._eval_expr(nodo.operando, row=row)
            if nodo.operador == "MENOS":
                return -val
            return val

        if isinstance(nodo, ExpresionBinaria):
            left = self._eval_expr(nodo.izquierda, row=row)
            right = self._eval_expr(nodo.derecha, row=row)
            return self._apply_arithmetic(nodo.operador, left, right, nodo.line, nodo.column)

        if isinstance(nodo, Condicion):
            if nodo.operador == "BOOL":
                return self._to_bool(self._eval_expr(nodo.izquierda, row=row))
            left = self._eval_expr(nodo.izquierda, row=row)
            right = self._eval_expr(nodo.derecha, row=row)
            return self._apply_relational(nodo.operador, left, right)

        if isinstance(nodo, CondicionCompuesta):
            if nodo.derecha is None:
                return not self._to_bool(self._eval_expr(nodo.izquierda, row=row))
            op = nodo.operador_logico.lower()
            left_bool = self._to_bool(self._eval_expr(nodo.izquierda, row=row))
            if op == "y":
                return left_bool and self._to_bool(self._eval_expr(nodo.derecha, row=row))
            return left_bool or self._to_bool(self._eval_expr(nodo.derecha, row=row))

        if isinstance(nodo, LlamadaFunc):
            return self._eval_call(nodo, row=row)

        if isinstance(nodo, CalcularExpr):
            return self._compute_stat(
                nodo.funcion,
                nodo.columnas,
                nodo.operador_extra,
                nodo.operando_extra,
                nodo.line,
                nodo.column,
            )

        return None

    def _eval_call(self, call: LlamadaFunc, row: Optional[Dict[str, Any]] = None) -> Any:
        if call.nombre not in self.functions:
            self._runtime_error(call.line, call.column, f"Función '{call.nombre}' no definida")

        if len(self.frames) >= self.MAX_RECURSION_DEPTH:
            self._runtime_error(
                call.line,
                call.column,
                f"Profundidad máxima de recursión ({self.MAX_RECURSION_DEPTH}) excedida en '{call.nombre}'",
            )

        decl = self.functions[call.nombre]
        arg_vals = [self._eval_expr(arg, row=row) for arg in call.argumentos]

        local_scope: Dict[str, Any] = {}
        for param, val in zip(decl.parametros, arg_vals):
            local_scope[param.nombre] = val

        self.frames.append([local_scope])
        ret_val = None
        try:
            if decl.cuerpo:
                for stmt in decl.cuerpo.sentencias:
                    self._exec_stmt(stmt)
        except _ReturnSignal as sig:
            ret_val = sig.value
        finally:
            self.frames.pop()

        return ret_val

    def _apply_arithmetic(self, op: str, left: Any, right: Any, line: int, column: int) -> Any:
        if op == "MAS":
            return left + right
        if op == "MENOS":
            return left - right
        if op == "MULTIPLICAR":
            return left * right
        if op == "DIVIDIR":
            if right == 0:
                self._runtime_error(line, column, "División por cero")
            return left / right
        if op == "MODULO":
            if right == 0:
                self._runtime_error(line, column, "Módulo por cero")
            return left % right
        op_sym = OPERADORES_SIMBOLO.get(op, op)
        self._runtime_error(line, column, f"Operador aritmético no soportado: '{op_sym}'")

    def _apply_relational(self, op: str, left: Any, right: Any) -> bool:
        if op == "MAYOR":
            return left > right
        if op == "MENOR":
            return left < right
        if op == "MAYOR_IGUAL":
            return left >= right
        if op == "MENOR_IGUAL":
            return left <= right
        if op == "IGUAL":
            return left == right
        if op == "DIFERENTE":
            return left != right
        return False

    def _to_bool(self, val: Any) -> bool:
        return bool(val)
