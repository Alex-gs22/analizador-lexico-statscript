"""
Analizador semántico para StatScript.

Valida tabla de símbolos, alcances léxicos (global, función y bloque),
compatibilidad de tipos, aridad de funciones y consistencia de esquema CSV.
"""

from typing import List, Optional, Tuple
from errors import ErrorReporter
from symbol_table import Symbol, SymbolTable
from utils import resolve_csv_path, infer_csv_schema
from ast_nodes import (
    Programa, Bloque, FuncionDecl, SiStmt, MientrasStmt, RetornarStmt,
    CargarStmt, MostrarStmt, CalcularStmt, CalcularExpr, FiltrarStmt,
    OrdenarStmt, AgruparStmt, GraficarStmt, ExportarStmt, AsignacionStmt,
    LlamadaFunc, LlamadaStmt, Condicion, CondicionCompuesta, ExpresionBinaria,
    UnarioOp, Literal, Identificador, NodoAST, OPERADORES_SIMBOLO,
)


NUMERIC_TYPES = frozenset({"entero", "flotante"})
NUMERIC_STAT_FUNCTIONS = frozenset({
    "promedio", "mediana", "desviacion", "varianza",
    "suma", "minimo", "maximo", "correlacion",
})


class SemanticAnalyzer:
    """Recorre el AST realizando verificación de tipos, alcances y reglas del dominio."""

    def __init__(self, error_reporter: ErrorReporter, source_path: Optional[str] = None):
        self.error_reporter = error_reporter
        self.source_path = source_path
        self.symbol_table = SymbolTable()
        self.dataset_loaded = False
        self.schema_known = False
        self.columns_schema: dict[str, str] = {}
        self._current_function: Optional[Symbol] = None
        self._current_returns: List[Tuple[Optional[str], int, int]] = []

    def analyze(self, programa: Programa) -> SymbolTable:
        """Ejecuta el análisis semántico en dos pasadas sobre el programa."""
        self._registrar_firmas_funciones(programa)

        for stmt in programa.sentencias:
            self._visitar(stmt)

        return self.symbol_table

    def _error(self, line: int, column: int, message: str) -> None:
        self.error_reporter.report("SEMANTIC", line, column, message)

    # ── Pasada 1: Registro de firmas de funciones ──

    def _registrar_firmas_funciones(self, programa: Programa) -> None:
        for stmt in programa.sentencias:
            if isinstance(stmt, FuncionDecl):
                vistos = set()
                params_meta: List[Tuple[str, Optional[str]]] = []
                for p in stmt.parametros:
                    if p.nombre in vistos:
                        self._error(
                            p.line,
                            p.column,
                            f"Parámetro '{p.nombre}' duplicado en función '{stmt.nombre}'",
                        )
                    else:
                        vistos.add(p.nombre)
                    params_meta.append((p.nombre, p.tipo_anotado))

                sym = Symbol(
                    name=stmt.nombre,
                    type="funcion",
                    kind="FUNCION",
                    scope=0,
                    line=stmt.line,
                    column=stmt.column,
                    params=params_meta,
                    return_type=stmt.tipo_retorno,
                )
                if not self.symbol_table.declare(sym):
                    self._error(
                        stmt.line,
                        stmt.column,
                        f"La función '{stmt.nombre}' ya fue declarada",
                    )

    # ── Pasada 2: Despacho de nodos AST ──

    def _visitar(self, nodo: Optional[NodoAST]) -> str:
        if nodo is None:
            return "vacio"

        if isinstance(nodo, FuncionDecl):
            return self._visitar_funcion(nodo)
        if isinstance(nodo, Bloque):
            return self._visitar_bloque(nodo)
        if isinstance(nodo, SiStmt):
            return self._visitar_si(nodo)
        if isinstance(nodo, MientrasStmt):
            return self._visitar_mientras(nodo)
        if isinstance(nodo, RetornarStmt):
            return self._visitar_retornar(nodo)
        if isinstance(nodo, CargarStmt):
            return self._visitar_cargar(nodo)
        if isinstance(nodo, MostrarStmt):
            return self._visitar_mostrar(nodo)
        if isinstance(nodo, CalcularStmt):
            return self._visitar_calcular(nodo)
        if isinstance(nodo, CalcularExpr):
            return self._visitar_calcular_expr(nodo)
        if isinstance(nodo, FiltrarStmt):
            return self._visitar_filtrar(nodo)
        if isinstance(nodo, OrdenarStmt):
            return self._visitar_ordenar(nodo)
        if isinstance(nodo, AgruparStmt):
            return self._visitar_agrupar(nodo)
        if isinstance(nodo, GraficarStmt):
            return self._visitar_graficar(nodo)
        if isinstance(nodo, ExportarStmt):
            return self._visitar_exportar(nodo)
        if isinstance(nodo, AsignacionStmt):
            return self._visitar_asignacion(nodo)
        if isinstance(nodo, LlamadaStmt):
            if nodo.llamada:
                return self._visitar_llamada(nodo.llamada)
            return "vacio"
        if isinstance(nodo, LlamadaFunc):
            return self._visitar_llamada(nodo)
        if isinstance(nodo, CondicionCompuesta):
            return self._visitar_condicion_compuesta(nodo)
        if isinstance(nodo, Condicion):
            return self._visitar_condicion(nodo)
        if isinstance(nodo, ExpresionBinaria):
            return self._visitar_binaria(nodo)
        if isinstance(nodo, UnarioOp):
            return self._visitar_unario(nodo)
        if isinstance(nodo, Literal):
            nodo.inferred_type = nodo.tipo
            return nodo.tipo
        if isinstance(nodo, Identificador):
            return self._visitar_identificador(nodo)

        return "desconocido"

    def _visitar_funcion(self, decl: FuncionDecl) -> str:
        func_sym = self.symbol_table.lookup(decl.nombre)
        prev_func = self._current_function
        prev_returns = self._current_returns

        self._current_function = func_sym
        self._current_returns = []

        self.symbol_table.enter_scope(f"funcion:{decl.nombre}", is_function=True)
        for p in decl.parametros:
            p_type = p.tipo_anotado or "desconocido"
            self.symbol_table.declare(
                Symbol(
                    name=p.nombre,
                    type=p_type,
                    kind="PARAMETRO",
                    scope=self.symbol_table.current_scope,
                    line=p.line,
                    column=p.column,
                )
            )

        if decl.cuerpo:
            for stmt in decl.cuerpo.sentencias:
                self._visitar(stmt)

        self.symbol_table.exit_scope()

        if func_sym is not None:
            if decl.tipo_retorno is not None:
                if not self._current_returns:
                    self._error(
                        decl.line,
                        decl.column,
                        f"La función '{decl.nombre}' declara retorno '{decl.tipo_retorno}' pero no contiene 'retornar'",
                    )
                for ret_type, rline, rcol in self._current_returns:
                    if ret_type is None or ret_type == "vacio":
                        self._error(
                            rline,
                            rcol,
                            f"La función '{decl.nombre}' debe retornar un valor de tipo '{decl.tipo_retorno}'",
                        )
                    elif not self._es_asignable(decl.tipo_retorno, ret_type):
                        self._error(
                            rline,
                            rcol,
                            f"Retorno de tipo incorrecto en '{decl.nombre}': se esperaba '{decl.tipo_retorno}', se obtuvo '{ret_type}'",
                        )
            else:
                concretos = [rt for rt, _, _ in self._current_returns if rt and rt not in ("desconocido", "error", "vacio")]
                if concretos:
                    if all(t in NUMERIC_TYPES for t in concretos):
                        func_sym.return_type = "flotante" if "flotante" in concretos else "entero"
                    elif len(set(concretos)) == 1:
                        func_sym.return_type = concretos[0]
                    else:
                        self._error(
                            decl.line,
                            decl.column,
                            f"Tipos de retorno inconsistentes en función '{decl.nombre}'",
                        )

        self._current_function = prev_func
        self._current_returns = prev_returns
        decl.inferred_type = func_sym.return_type if func_sym else "vacio"
        return decl.inferred_type or "vacio"

    def _visitar_bloque(self, bloque: Bloque, scope_name: str = "bloque") -> str:
        self.symbol_table.enter_scope(scope_name, is_function=False)
        for stmt in bloque.sentencias:
            self._visitar(stmt)
        self.symbol_table.exit_scope()
        return "vacio"

    def _visitar_si(self, stmt: SiStmt) -> str:
        self._visitar(stmt.condicion)
        if stmt.entonces:
            self._visitar_bloque(stmt.entonces, scope_name="si")
        if stmt.sino:
            if isinstance(stmt.sino, SiStmt):
                self._visitar(stmt.sino)
            elif isinstance(stmt.sino, Bloque):
                self._visitar_bloque(stmt.sino, scope_name="sino")
        return "vacio"

    def _visitar_mientras(self, stmt: MientrasStmt) -> str:
        self._visitar(stmt.condicion)
        if stmt.cuerpo:
            self._visitar_bloque(stmt.cuerpo, scope_name="mientras")
        return "vacio"

    def _visitar_retornar(self, stmt: RetornarStmt) -> str:
        if self._current_function is None:
            self._error(
                stmt.line,
                stmt.column,
                "'retornar' solo puede utilizarse dentro de una función",
            )
            return "error"

        ret_type = "vacio"
        if stmt.expresion is not None:
            ret_type = self._visitar(stmt.expresion)
        self._current_returns.append((ret_type, stmt.line, stmt.column))
        stmt.inferred_type = ret_type
        return ret_type

    # ── Sentencias del dominio estadístico ──

    def _visitar_cargar(self, stmt: CargarStmt) -> str:
        self.dataset_loaded = True
        csv_path = resolve_csv_path(stmt.archivo, self.source_path)
        if csv_path is not None:
            self.schema_known = True
            self.columns_schema = infer_csv_schema(csv_path)
            for col_name, col_type in self.columns_schema.items():
                existing = self.symbol_table.scopes[0].get(col_name)
                if existing is None:
                    sym = Symbol(
                        name=col_name,
                        type=col_type,
                        kind="COLUMNA",
                        scope=0,
                        line=stmt.line,
                        column=stmt.column,
                    )
                    self.symbol_table.scopes[0][col_name] = sym
                    self.symbol_table.history.append(("global", sym))
        else:
            self.schema_known = False
            self.columns_schema = {}
        return "vacio"

    def _validar_dataset_y_columnas(
        self,
        line: int,
        column: int,
        cols: List[str],
        permitir_registros: bool = False,
        requerir_numerica: bool = False,
        nombre_op: str = "",
    ) -> None:
        if not self.dataset_loaded:
            self._error(line, column, "Debe cargarse un archivo CSV con 'cargar' antes de operar sobre datos")
            return

        if not self.schema_known:
            return

        for col in cols:
            if permitir_registros and col.lower() == "registros":
                continue
            sym = self.symbol_table.lookup(col)
            if sym is None:
                self._error(line, column, f"Columna '{col}' no encontrada en el conjunto de datos")
            elif requerir_numerica and sym.type not in NUMERIC_TYPES and sym.type != "desconocido":
                self._error(
                    line,
                    column,
                    f"La operación '{nombre_op}' requiere columna numérica, pero '{col}' es de tipo '{sym.type}'",
                )

    def _visitar_calcular(self, stmt: CalcularStmt) -> str:
        func_name = stmt.funcion.lower()
        cols = stmt.columnas or [stmt.columna]

        if func_name == "correlacion" and len(cols) != 2:
            self._error(stmt.line, stmt.column, "La función 'correlacion' requiere exactamente 2 columnas")
        elif func_name != "correlacion" and len(cols) != 1:
            self._error(stmt.line, stmt.column, f"La función '{func_name}' requiere exactamente 1 columna")

        self._validar_dataset_y_columnas(
            stmt.line,
            stmt.column,
            cols,
            permitir_registros=(func_name == "conteo"),
            requerir_numerica=(func_name in NUMERIC_STAT_FUNCTIONS),
            nombre_op=func_name,
        )

        if stmt.operando_extra is not None:
            op_type = self._visitar(stmt.operando_extra)
            if op_type not in NUMERIC_TYPES and op_type not in ("desconocido", "error"):
                self._error(
                    stmt.operando_extra.line,
                    stmt.operando_extra.column,
                    f"Operando aritmético inválido de tipo '{op_type}' en 'calcular'",
                )

        res_type = "entero" if func_name == "conteo" and stmt.operador_extra != "DIVIDIR" else "flotante"
        stmt.inferred_type = res_type
        return res_type

    def _visitar_calcular_expr(self, expr: CalcularExpr) -> str:
        func_name = expr.funcion.lower()
        cols = expr.columnas

        if func_name == "correlacion" and len(cols) != 2:
            self._error(expr.line, expr.column, "La función 'correlacion' requiere exactamente 2 columnas")
        elif func_name != "correlacion" and len(cols) != 1:
            self._error(expr.line, expr.column, f"La función '{func_name}' requiere exactamente 1 columna")

        self._validar_dataset_y_columnas(
            expr.line,
            expr.column,
            cols,
            permitir_registros=(func_name == "conteo"),
            requerir_numerica=(func_name in NUMERIC_STAT_FUNCTIONS),
            nombre_op=func_name,
        )

        if expr.operando_extra is not None:
            op_type = self._visitar(expr.operando_extra)
            if op_type not in NUMERIC_TYPES and op_type not in ("desconocido", "error"):
                self._error(
                    expr.operando_extra.line,
                    expr.operando_extra.column,
                    f"Operando aritmético inválido de tipo '{op_type}' en 'calcular'",
                )

        res_type = "entero" if func_name == "conteo" and expr.operador_extra != "DIVIDIR" else "flotante"
        expr.inferred_type = res_type
        return res_type

    def _visitar_filtrar(self, stmt: FiltrarStmt) -> str:
        if not self.dataset_loaded:
            self._error(stmt.line, stmt.column, "Debe cargarse un archivo CSV antes de usar 'filtrar'")
        if stmt.condicion is not None:
            self._visitar(stmt.condicion)
        return "vacio"

    def _visitar_ordenar(self, stmt: OrdenarStmt) -> str:
        self._validar_dataset_y_columnas(stmt.line, stmt.column, [stmt.columna], nombre_op="ordenar")
        return "vacio"

    def _visitar_agrupar(self, stmt: AgruparStmt) -> str:
        self._validar_dataset_y_columnas(stmt.line, stmt.column, [stmt.columna], nombre_op="agrupar")
        return "vacio"

    def _visitar_graficar(self, stmt: GraficarStmt) -> str:
        tipo = stmt.tipo.lower()
        cols = stmt.columnas or [stmt.columna]
        if tipo == "dispersion" and len(cols) != 2:
            self._error(stmt.line, stmt.column, "La gráfica 'dispersion' requiere 2 columnas")
        elif tipo != "dispersion" and len(cols) != 1:
            self._error(stmt.line, stmt.column, f"La gráfica '{tipo}' requiere 1 columna")
        self._validar_dataset_y_columnas(stmt.line, stmt.column, cols, nombre_op=f"graficar {tipo}")
        return "vacio"

    def _visitar_exportar(self, stmt: ExportarStmt) -> str:
        if not self.dataset_loaded:
            self._error(stmt.line, stmt.column, "Debe cargarse un archivo CSV antes de usar 'exportar'")
        return "vacio"

    def _visitar_mostrar(self, stmt: MostrarStmt) -> str:
        if stmt.expresion is not None:
            self._visitar(stmt.expresion)
            return "vacio"

        objetivo = stmt.objetivo.lower()
        if objetivo in ("datos", "columnas", "registros"):
            if not self.dataset_loaded:
                self._error(stmt.line, stmt.column, f"No hay datos cargados para 'mostrar {objetivo}'")
            return "vacio"

        sym = self.symbol_table.lookup(stmt.objetivo)
        if sym is None:
            self._error(stmt.line, stmt.column, f"Variable '{stmt.objetivo}' no declarada")
        elif sym.kind == "FUNCION":
            self._error(stmt.line, stmt.column, f"Uso inválido de la función '{stmt.objetivo}' sin invocación")
        return "vacio"

    # ── Asignaciones y expresiones ──

    def _visitar_asignacion(self, stmt: AsignacionStmt) -> str:
        global_sym = self.symbol_table.lookup(stmt.nombre)
        if global_sym is not None and global_sym.kind == "FUNCION":
            self._error(
                stmt.line,
                stmt.column,
                f"No se puede asignar un valor a la función '{stmt.nombre}'",
            )
            self._visitar(stmt.expresion)
            return "error"

        rhs_type = self._visitar(stmt.expresion)
        existing = self.symbol_table.lookup_in_current_frame(stmt.nombre)

        if existing is not None:
            if existing.kind == "FUNCION":
                self._error(stmt.line, stmt.column, f"No se puede asignar a la función '{stmt.nombre}'")
                return "error"
            if rhs_type not in ("desconocido", "error") and existing.type != "desconocido":
                if not self._es_asignable(existing.type, rhs_type):
                    if existing.type == "entero" and rhs_type == "flotante":
                        existing.type = "flotante"
                    else:
                        self._error(
                            stmt.line,
                            stmt.column,
                            f"Incompatibilidad de tipos en asignación a '{stmt.nombre}': se esperaba '{existing.type}', se obtuvo '{rhs_type}'",
                        )
                        return "error"
            elif existing.type == "desconocido" and rhs_type not in ("desconocido", "error"):
                existing.type = rhs_type
            stmt.inferred_type = existing.type
            return existing.type

        new_type = rhs_type if rhs_type != "error" else "desconocido"
        sym = Symbol(
            name=stmt.nombre,
            type=new_type,
            kind="VARIABLE",
            scope=self.symbol_table.current_scope,
            line=stmt.line,
            column=stmt.column,
        )
        self.symbol_table.declare(sym)
        stmt.inferred_type = new_type
        return new_type

    def _visitar_llamada(self, call: LlamadaFunc) -> str:
        arg_types = [self._visitar(arg) for arg in call.argumentos]
        sym = self.symbol_table.lookup(call.nombre)

        if sym is None:
            self._error(call.line, call.column, f"Función '{call.nombre}' no declarada")
            return "error"

        if sym.kind != "FUNCION":
            self._error(call.line, call.column, f"'{call.nombre}' no es una función")
            return "error"

        expected_params = sym.params or []
        if len(call.argumentos) != len(expected_params):
            self._error(
                call.line,
                call.column,
                f"La función '{call.nombre}' espera {len(expected_params)} argumento(s), recibió {len(call.argumentos)}",
            )
            return sym.return_type or "desconocido"

        for idx, ((p_name, p_type), arg_type) in enumerate(zip(expected_params, arg_types)):
            if p_type is not None and arg_type not in ("desconocido", "error"):
                if not self._es_asignable(p_type, arg_type):
                    arg_node = call.argumentos[idx]
                    self._error(
                        arg_node.line,
                        arg_node.column,
                        f"Tipo incompatible para parámetro '{p_name}' en '{call.nombre}': se esperaba '{p_type}', se obtuvo '{arg_type}'",
                    )

        call.inferred_type = sym.return_type or "desconocido"
        return call.inferred_type

    def _visitar_condicion_compuesta(self, nodo: CondicionCompuesta) -> str:
        self._visitar(nodo.izquierda)
        if nodo.derecha is not None:
            self._visitar(nodo.derecha)
        nodo.inferred_type = "booleano"
        return "booleano"

    def _visitar_condicion(self, nodo: Condicion) -> str:
        t_izq = self._visitar(nodo.izquierda)
        if nodo.operador == "BOOL":
            nodo.inferred_type = "booleano"
            return "booleano"

        t_der = self._visitar(nodo.derecha)
        if t_izq in ("error", "desconocido") or t_der in ("error", "desconocido"):
            nodo.inferred_type = "booleano"
            return "booleano"

        op_sym = OPERADORES_SIMBOLO.get(nodo.operador, nodo.operador)
        if (t_izq in NUMERIC_TYPES and t_der in NUMERIC_TYPES) or (t_izq == "cadena" and t_der == "cadena"):
            nodo.inferred_type = "booleano"
            return "booleano"

        self._error(
            nodo.line,
            nodo.column,
            f"Comparación inválida '{op_sym}' entre tipos incompatibles '{t_izq}' y '{t_der}'",
        )
        return "error"

    def _visitar_binaria(self, nodo: ExpresionBinaria) -> str:
        t_izq = self._visitar(nodo.izquierda)
        t_der = self._visitar(nodo.derecha)

        if t_izq == "error" or t_der == "error":
            return "error"
        if t_izq == "desconocido" or t_der == "desconocido":
            nodo.inferred_type = "desconocido"
            return "desconocido"

        if t_izq in NUMERIC_TYPES and t_der in NUMERIC_TYPES:
            if nodo.operador == "DIVIDIR":
                res = "flotante"
            elif "flotante" in (t_izq, t_der):
                res = "flotante"
            else:
                res = "entero"
            nodo.inferred_type = res
            return res

        if nodo.operador == "MAS" and t_izq == "cadena" and t_der == "cadena":
            nodo.inferred_type = "cadena"
            return "cadena"

        op_sym = OPERADORES_SIMBOLO.get(nodo.operador, nodo.operador)
        self._error(
            nodo.line,
            nodo.column,
            f"Operación inválida '{op_sym}' entre tipos incompatibles '{t_izq}' y '{t_der}'",
        )
        return "error"

    def _visitar_unario(self, nodo: UnarioOp) -> str:
        t_op = self._visitar(nodo.operando)
        if t_op in ("error", "desconocido"):
            return t_op
        if t_op in NUMERIC_TYPES:
            nodo.inferred_type = t_op
            return t_op
        op_sym = OPERADORES_SIMBOLO.get(nodo.operador, nodo.operador)
        self._error(
            nodo.line,
            nodo.column,
            f"Operador unario '{op_sym}' inválido para tipo '{t_op}'",
        )
        return "error"

    def _visitar_identificador(self, nodo: Identificador) -> str:
        sym = self.symbol_table.lookup(nodo.nombre)
        if sym is None:
            self._error(nodo.line, nodo.column, f"Variable '{nodo.nombre}' no declarada")
            return "error"
        if sym.kind == "FUNCION":
            self._error(
                nodo.line,
                nodo.column,
                f"Uso inválido de la función '{nodo.nombre}' como variable",
            )
            return "error"
        nodo.inferred_type = sym.type
        return sym.type

    def _es_asignable(self, esperado: str, actual: str) -> bool:
        if actual in ("desconocido", "error") or esperado == "desconocido":
            return True
        if esperado == actual:
            return True
        if esperado == "flotante" and actual == "entero":
            return True
        return False
