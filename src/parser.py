"""
Parser recursivo descendente LL(1) para StatScript.

Consume la lista de tokens generada por el Scanner y construye
un Árbol de Sintaxis Abstracta (AST). Implementa recuperación
de errores en modo pánico mediante sincronización.
"""

from typing import List, Optional
from token_model import Token
from errors import ErrorReporter
from ast_nodes import (
    Programa, Bloque, Parametro, FuncionDecl, SiStmt, MientrasStmt, RetornarStmt,
    CargarStmt, MostrarStmt, CalcularStmt, CalcularExpr, FiltrarStmt,
    OrdenarStmt, AgruparStmt, GraficarStmt, ExportarStmt, AsignacionStmt,
    LlamadaFunc, LlamadaStmt, Condicion, CondicionCompuesta, ExpresionBinaria,
    UnarioOp, Literal, Identificador, NodoAST,
)


class ErrorSintactico(Exception):
    """Representa un error encontrado durante el análisis sintáctico."""

    def __init__(self, mensaje: str, token: Optional[Token] = None):
        self.mensaje = mensaje
        self.token = token
        if token is not None:
            self.linea = token.line
            self.columna = token.column
        else:
            self.linea = 0
            self.columna = 0
        super().__init__(mensaje)

    def __str__(self) -> str:
        if self.token is not None:
            return f"Linea {self.linea}, Columna {self.columna}: {self.mensaje}"
        return self.mensaje


# Conjuntos de tipos de token usados en las reglas gramaticales
FUNCIONES_ESTADISTICAS = {
    'PROMEDIO', 'MEDIANA', 'MODA', 'DESVIACION', 'VARIANZA',
    'CONTEO', 'SUMA', 'MINIMO', 'MAXIMO', 'CORRELACION',
}
TIPOS_GRAFICA = {'BARRAS', 'LINEAS', 'PASTEL', 'DISPERSION', 'HISTOGRAMA'}
OPS_RELACIONALES = {'MAYOR', 'MENOR', 'MAYOR_IGUAL', 'MENOR_IGUAL', 'IGUAL', 'DIFERENTE'}
OBJETOS_LENGUAJE = {'DATOS', 'COLUMNAS', 'REGISTROS'}
TIPOS_DATO = {'TIPO_ENTERO', 'TIPO_FLOTANTE', 'TIPO_CADENA'}
MAPA_TIPOS = {
    'TIPO_ENTERO': 'entero',
    'TIPO_FLOTANTE': 'flotante',
    'TIPO_CADENA': 'cadena',
}
STATEMENT_STARTERS = {
    'CARGAR', 'MOSTRAR', 'CALCULAR', 'FILTRAR', 'ORDENAR', 'AGRUPAR',
    'GRAFICAR', 'EXPORTAR', 'FUNCION', 'SI', 'MIENTRAS', 'RETORNAR',
}


class Parser:
    """
    Analizador sintáctico recursivo descendente para StatScript.

    Recibe una lista de tokens y produce un AST (Programa con declaraciones y sentencias).
    Los tokens NEWLINE y ERROR se filtran antes del análisis.
    """

    def __init__(self, tokens: List[Token], error_reporter: Optional[ErrorReporter] = None):
        self.tokens = [t for t in tokens if t.type not in ('NEWLINE', 'ERROR')]
        self.pos = 0
        self.errores: List[ErrorSintactico] = []
        self.error_reporter = error_reporter
        self._stmt_start_pos = 0

    # ── API pública ──

    def parse(self) -> Programa:
        """Punto de entrada del parser. Retorna el AST completo."""
        programa = Programa(line=1, column=1)
        while not self._es_fin():
            self._stmt_start_pos = self.pos
            try:
                decl = self._declaracion()
                if decl is not None:
                    programa.sentencias.append(decl)
            except ErrorSintactico as e:
                self._registrar_error(e)
                self._sincronizar()
        return programa

    def tiene_errores(self) -> bool:
        return len(self.errores) > 0

    # ── Navegación sobre la lista de tokens ──

    def _actual(self) -> Token:
        """Retorna el token en la posición actual sin consumirlo."""
        return self.tokens[self.pos]

    def _siguiente(self, offset: int = 1) -> Optional[Token]:
        """Retorna el token desplazado por offset sin consumirlo."""
        idx = self.pos + offset
        if 0 <= idx < len(self.tokens):
            return self.tokens[idx]
        return None

    def _siguiente_es(self, *tipos: str) -> bool:
        """Verifica si el siguiente token coincide con alguno de los tipos indicados."""
        sig = self._siguiente()
        return sig is not None and sig.type in tipos

    def _token_error_actual(self) -> Optional[Token]:
        """Retorna el token actual o el último token disponible (EOF) para reporte de línea/columna."""
        if self.pos < len(self.tokens):
            return self.tokens[self.pos]
        if self.tokens:
            return self.tokens[-1]
        return None

    def _es_fin(self) -> bool:
        """Verifica si se alcanzó el final de la lista de tokens."""
        return self.pos >= len(self.tokens) or self._actual().type == 'EOF'

    def _avanzar(self) -> Token:
        """Consume y retorna el token actual, avanzando la posición."""
        token = self.tokens[self.pos]
        self.pos += 1
        return token

    def _verificar(self, *tipos: str) -> bool:
        """Retorna True si el token actual es de alguno de los tipos indicados."""
        if self._es_fin():
            return False
        return self._actual().type in tipos

    def _consumir(self, *tipos: str) -> Optional[Token]:
        """Consume el token actual solo si su tipo coincide. Retorna None si no coincide."""
        if self._verificar(*tipos):
            return self._avanzar()
        return None

    def _esperar(self, tipo: str, mensaje: str = "") -> Token:
        """Consume el token actual si coincide con el tipo esperado, o lanza error."""
        if self._verificar(tipo):
            return self._avanzar()
        actual = self._token_error_actual()
        msg = mensaje or f"Se esperaba {tipo}"
        raise ErrorSintactico(msg, actual)

    def _esperar_id_o_objeto(self, mensaje: str = "") -> Token:
        """Consume un ID o un objeto del lenguaje (datos, columnas, registros) como identificador."""
        if self._verificar('ID', *OBJETOS_LENGUAJE):
            return self._avanzar()
        actual = self._token_error_actual()
        msg = mensaje or "Se esperaba un identificador"
        raise ErrorSintactico(msg, actual)

    def _registrar_error(self, e: ErrorSintactico) -> None:
        self.errores.append(e)
        if self.error_reporter is not None:
            self.error_reporter.report("PARSER", e.linea, e.columna, e.mensaje)

    def _sincronizar(self) -> None:
        """Avanza en modo pánico hasta el próximo punto seguro de sincronización."""
        if not self._es_fin() and self.pos == self._stmt_start_pos:
            self._avanzar()

        while not self._es_fin():
            tok = self._actual()
            if tok.type == 'PUNTO_COMA':
                self._avanzar()
                return
            if tok.type in STATEMENT_STARTERS or tok.type == 'RLLAVE':
                return
            if tok.type == 'ID' and self._siguiente_es('ASIGNAR', 'LPAREN'):
                return
            self._avanzar()

    # ── Reglas gramaticales de alto nivel ──

    def _declaracion(self) -> NodoAST:
        """declaracion → funcion_decl | sentencia"""
        if self._verificar('FUNCION'):
            return self._funcion_decl()
        return self._sentencia()

    def _funcion_decl(self) -> FuncionDecl:
        """funcion_decl → FUNCION ID LPAREN parametros? RPAREN (DOS_PUNTOS tipo)? bloque"""
        kw = self._avanzar()
        nombre = self._esperar('ID', "Se esperaba el nombre de la función")
        self._esperar('LPAREN', "Se esperaba '(' después del nombre de la función")
        parametros: List[Parametro] = []
        if not self._verificar('RPAREN'):
            parametros = self._parametros()
        self._esperar('RPAREN', "Se esperaba ')' después de los parámetros")

        tipo_retorno = None
        if self._consumir('DOS_PUNTOS'):
            tipo_retorno = self._esperar_tipo()

        cuerpo = self._bloque()
        return FuncionDecl(
            nombre=nombre.value,
            parametros=parametros,
            tipo_retorno=tipo_retorno,
            cuerpo=cuerpo,
            line=kw.line,
            column=kw.column,
        )

    def _parametros(self) -> List[Parametro]:
        """parametros → parametro (COMA parametro)*"""
        params = [self._parametro()]
        while self._consumir('COMA'):
            params.append(self._parametro())
        return params

    def _parametro(self) -> Parametro:
        """parametro → ID (DOS_PUNTOS tipo)?"""
        nombre = self._esperar('ID', "Se esperaba el nombre del parámetro")
        tipo_anotado = None
        if self._consumir('DOS_PUNTOS'):
            tipo_anotado = self._esperar_tipo()
        return Parametro(
            nombre=nombre.value,
            tipo_anotado=tipo_anotado,
            line=nombre.line,
            column=nombre.column,
        )

    def _esperar_tipo(self) -> str:
        """Consume un tipo de dato anotado (entero | flotante | cadena)."""
        if self._verificar(*TIPOS_DATO):
            tok = self._avanzar()
            return MAPA_TIPOS[tok.type]
        actual = self._token_error_actual()
        raise ErrorSintactico("Se esperaba un tipo de dato ('entero', 'flotante' o 'cadena')", actual)

    def _bloque(self) -> Bloque:
        """bloque → LLLAVE sentencia* RLLAVE"""
        llave = self._esperar('LLLAVE', "Se esperaba '{' para iniciar el bloque")
        sentencias: List[NodoAST] = []
        while not self._es_fin() and not self._verificar('RLLAVE'):
            self._stmt_start_pos = self.pos
            try:
                stmt = self._sentencia()
                if stmt is not None:
                    sentencias.append(stmt)
            except ErrorSintactico as e:
                self._registrar_error(e)
                self._sincronizar()
        self._esperar('RLLAVE', "Se esperaba '}' para cerrar el bloque")
        return Bloque(sentencias=sentencias, line=llave.line, column=llave.column)

    def _sentencia(self) -> NodoAST:
        """sentencia → si_stmt | mientras_stmt | retornar_stmt | comando PUNTO_COMA"""
        if self._verificar('SI'):
            return self._si()
        if self._verificar('MIENTRAS'):
            return self._mientras()
        if self._verificar('RETORNAR'):
            return self._retornar()

        stmt = self._comando()
        self._esperar('PUNTO_COMA', "Se esperaba ';' al final de la sentencia")
        return stmt

    def _si(self) -> SiStmt:
        """si_stmt → SI condicion bloque (SINO (si_stmt | bloque))?"""
        kw = self._avanzar()
        condicion = self._asegurar_condicion(self._condicion())
        entonces = self._bloque()
        sino = None
        if self._consumir('SINO'):
            if self._verificar('SI'):
                sino = self._si()
            else:
                sino = self._bloque()
        return SiStmt(
            condicion=condicion,
            entonces=entonces,
            sino=sino,
            line=kw.line,
            column=kw.column,
        )

    def _mientras(self) -> MientrasStmt:
        """mientras_stmt → MIENTRAS condicion bloque"""
        kw = self._avanzar()
        condicion = self._asegurar_condicion(self._condicion())
        cuerpo = self._bloque()
        return MientrasStmt(
            condicion=condicion,
            cuerpo=cuerpo,
            line=kw.line,
            column=kw.column,
        )

    def _retornar(self) -> RetornarStmt:
        """retornar_stmt → RETORNAR expresion? PUNTO_COMA"""
        kw = self._avanzar()
        expr = None
        if not self._verificar('PUNTO_COMA'):
            expr = self._expresion()
        self._esperar('PUNTO_COMA', "Se esperaba ';' después de 'retornar'")
        return RetornarStmt(expresion=expr, line=kw.line, column=kw.column)

    def _comando(self) -> NodoAST:
        """comando → cargar | mostrar | calcular | filtrar | ordenar | agrupar | graficar | exportar | asignacion | llamada"""
        if self._verificar('CARGAR'):
            return self._cargar()
        elif self._verificar('MOSTRAR'):
            return self._mostrar()
        elif self._verificar('CALCULAR'):
            return self._calcular()
        elif self._verificar('FILTRAR'):
            return self._filtrar()
        elif self._verificar('ORDENAR'):
            return self._ordenar()
        elif self._verificar('AGRUPAR'):
            return self._agrupar()
        elif self._verificar('GRAFICAR'):
            return self._graficar()
        elif self._verificar('EXPORTAR'):
            return self._exportar()
        elif self._verificar('ID'):
            if self._siguiente_es('LPAREN'):
                llamada = self._llamada_func()
                return LlamadaStmt(llamada=llamada, line=llamada.line, column=llamada.column)
            return self._asignacion()
        else:
            actual = self._token_error_actual()
            raise ErrorSintactico(
                f"Sentencia no reconocida: '{actual.value}'",
                actual,
            )

    def _cargar(self) -> CargarStmt:
        """cargar → CARGAR CADENA"""
        kw = self._avanzar()
        archivo = self._esperar('CADENA', "Se esperaba el nombre del archivo entre comillas")
        return CargarStmt(archivo=archivo.value, line=kw.line, column=kw.column)

    def _mostrar(self) -> MostrarStmt:
        """mostrar → MOSTRAR (DATOS | COLUMNAS | REGISTROS | expresion)"""
        kw = self._avanzar()
        if self._verificar(*OBJETOS_LENGUAJE):
            obj = self._avanzar()
            return MostrarStmt(objetivo=obj.value, line=kw.line, column=kw.column)
        if self._verificar('ID') and self._siguiente_es('PUNTO_COMA'):
            obj = self._avanzar()
            return MostrarStmt(objetivo=obj.value, line=kw.line, column=kw.column)
        expr = self._expresion()
        return MostrarStmt(expresion=expr, line=kw.line, column=kw.column)

    def _parsear_calcular_partes(self):
        """Parsea los componentes comunes de una instrucción o expresión calcular."""
        kw = self._avanzar()
        if not self._verificar(*FUNCIONES_ESTADISTICAS):
            raise ErrorSintactico("Se esperaba una función estadística", self._token_error_actual())
        funcion = self._avanzar()
        self._esperar('DE', "Se esperaba 'de' después de la función estadística")
        columna = self._esperar_id_o_objeto("Se esperaba el nombre de la columna")
        columnas = [columna.value]
        columna_val = columna.value

        if self._verificar('COMA'):
            self._avanzar()
            segunda = self._esperar_id_o_objeto("Se esperaba la segunda columna")
            columnas.append(segunda.value)
            columna_val = f"{columna_val}, {segunda.value}"

        operador_extra = None
        operando_extra = None
        if self._verificar('MAS', 'MENOS', 'MULTIPLICAR', 'DIVIDIR', 'MODULO'):
            op = self._avanzar()
            der = self._factor_simple()
            operador_extra = op.type
            operando_extra = der
            columna_val = f"{columna_val} {op.value} {_nodo_a_str(der)}"

        return kw, funcion.value, columna_val, columnas, operador_extra, operando_extra

    def _calcular(self) -> CalcularStmt:
        """calcular → CALCULAR funcion_estadistica DE id (COMA id)? (op_arit factor)?"""
        kw, func, col_str, cols, op_extra, opnd_extra = self._parsear_calcular_partes()
        return CalcularStmt(
            funcion=func,
            columna=col_str,
            columnas=cols,
            operador_extra=op_extra,
            operando_extra=opnd_extra,
            line=kw.line,
            column=kw.column,
        )

    def _calcular_expr(self) -> CalcularExpr:
        """calcular_expr → CALCULAR funcion_estadistica DE id (COMA id)? (op_arit factor)?"""
        kw, func, _, cols, op_extra, opnd_extra = self._parsear_calcular_partes()
        return CalcularExpr(
            funcion=func,
            columnas=cols,
            operador_extra=op_extra,
            operando_extra=opnd_extra,
            line=kw.line,
            column=kw.column,
        )

    def _filtrar(self) -> FiltrarStmt:
        """filtrar → FILTRAR condicion"""
        kw = self._avanzar()
        cond = self._asegurar_condicion(self._condicion())
        return FiltrarStmt(condicion=cond, line=kw.line, column=kw.column)

    def _ordenar(self) -> OrdenarStmt:
        """ordenar → ORDENAR identificador (ASCENDENTE | DESCENDENTE)?"""
        kw = self._avanzar()
        columna = self._esperar_id_o_objeto("Se esperaba el nombre de la columna")
        orden = ""
        if self._verificar('ASCENDENTE', 'DESCENDENTE'):
            orden = self._avanzar().value
        return OrdenarStmt(columna=columna.value, orden=orden, line=kw.line, column=kw.column)

    def _agrupar(self) -> AgruparStmt:
        """agrupar → AGRUPAR POR identificador"""
        kw = self._avanzar()
        self._esperar('POR', "Se esperaba 'por' después de 'agrupar'")
        columna = self._esperar_id_o_objeto("Se esperaba el nombre de la columna")
        return AgruparStmt(columna=columna.value, line=kw.line, column=kw.column)

    def _graficar(self) -> GraficarStmt:
        """graficar → GRAFICAR tipo_grafica DE identificador (COMA identificador)?"""
        kw = self._avanzar()
        if not self._verificar(*TIPOS_GRAFICA):
            raise ErrorSintactico("Se esperaba un tipo de gráfica", self._token_error_actual())
        tipo = self._avanzar()
        self._esperar('DE', "Se esperaba 'de' después del tipo de gráfica")
        columna = self._esperar_id_o_objeto("Se esperaba el nombre de la columna")
        columnas = [columna.value]
        columna_val = columna.value
        if self._verificar('COMA'):
            self._avanzar()
            segunda = self._esperar_id_o_objeto("Se esperaba la segunda columna")
            columnas.append(segunda.value)
            columna_val = f"{columna_val}, {segunda.value}"
        return GraficarStmt(
            tipo=tipo.value,
            columna=columna_val,
            columnas=columnas,
            line=kw.line,
            column=kw.column,
        )

    def _exportar(self) -> ExportarStmt:
        """exportar → EXPORTAR CADENA"""
        kw = self._avanzar()
        archivo = self._esperar('CADENA', "Se esperaba el nombre del archivo entre comillas")
        return ExportarStmt(archivo=archivo.value, line=kw.line, column=kw.column)

    def _asignacion(self) -> AsignacionStmt:
        """asignacion → ID ASIGNAR condicion"""
        nombre = self._avanzar()
        self._esperar('ASIGNAR', "Se esperaba '=' después del identificador")
        expr = self._condicion()
        return AsignacionStmt(
            nombre=nombre.value,
            expresion=expr,
            line=nombre.line,
            column=nombre.column,
        )

    # ── Condiciones y expresiones ──

    def _asegurar_condicion(self, nodo: NodoAST) -> NodoAST:
        """Envuelve un identificador/expresión simple como condición booleana si aplica."""
        if isinstance(nodo, (Condicion, CondicionCompuesta)):
            return nodo
        return Condicion(
            izquierda=nodo,
            operador='BOOL',
            derecha=None,
            line=nodo.line,
            column=nodo.column,
        )

    def _condicion(self) -> NodoAST:
        """condicion → conjuncion (O conjuncion)*"""
        izq = self._conjuncion()
        while self._verificar('O'):
            op = self._avanzar()
            der = self._conjuncion()
            izq = CondicionCompuesta(
                izquierda=self._asegurar_condicion(izq),
                operador_logico=op.value,
                derecha=self._asegurar_condicion(der),
                line=op.line,
                column=op.column,
            )
        return izq

    def _conjuncion(self) -> NodoAST:
        """conjuncion → negacion (Y negacion)*"""
        izq = self._negacion()
        while self._verificar('Y'):
            op = self._avanzar()
            der = self._negacion()
            izq = CondicionCompuesta(
                izquierda=self._asegurar_condicion(izq),
                operador_logico=op.value,
                derecha=self._asegurar_condicion(der),
                line=op.line,
                column=op.column,
            )
        return izq

    def _negacion(self) -> NodoAST:
        """negacion → NO negacion | comparacion"""
        if self._verificar('NO'):
            op = self._avanzar()
            operando = self._asegurar_condicion(self._negacion())
            return CondicionCompuesta(
                izquierda=operando,
                operador_logico='no',
                derecha=None,
                line=op.line,
                column=op.column,
            )
        return self._comparacion()

    def _comparacion(self) -> NodoAST:
        """comparacion → expresion (op_relacional expresion)?"""
        izq = self._expresion()
        if self._verificar(*OPS_RELACIONALES):
            op = self._avanzar()
            der = self._expresion()
            return Condicion(
                izquierda=izq,
                operador=op.type,
                derecha=der,
                line=op.line,
                column=op.column,
            )
        return izq

    def _expresion(self) -> NodoAST:
        """expresion → termino ((MAS | MENOS) termino)*"""
        izq = self._termino()
        while self._verificar('MAS', 'MENOS'):
            op = self._avanzar()
            der = self._termino()
            izq = ExpresionBinaria(
                izquierda=izq,
                operador=op.type,
                derecha=der,
                line=op.line,
                column=op.column,
            )
        return izq

    def _termino(self) -> NodoAST:
        """termino → unario ((MULTIPLICAR | DIVIDIR | MODULO) unario)*"""
        izq = self._unario()
        while self._verificar('MULTIPLICAR', 'DIVIDIR', 'MODULO'):
            op = self._avanzar()
            der = self._unario()
            izq = ExpresionBinaria(
                izquierda=izq,
                operador=op.type,
                derecha=der,
                line=op.line,
                column=op.column,
            )
        return izq

    def _unario(self) -> NodoAST:
        """unario → MENOS unario | primario"""
        if self._verificar('MENOS'):
            op = self._avanzar()
            operando = self._unario()
            return UnarioOp(
                operador=op.type,
                operando=operando,
                line=op.line,
                column=op.column,
            )
        return self._primario()

    def _primario(self) -> NodoAST:
        """primario → ENTERO | FLOTANTE | CADENA | calcular_expr | llamada_func | ID | LPAREN condicion RPAREN"""
        if self._verificar('ENTERO', 'FLOTANTE'):
            t = self._avanzar()
            return Literal(valor=t.value, tipo=t.type.lower(), line=t.line, column=t.column)
        if self._verificar('CADENA'):
            t = self._avanzar()
            return Literal(valor=t.value, tipo='cadena', line=t.line, column=t.column)
        if self._verificar('CALCULAR'):
            return self._calcular_expr()
        if self._verificar('ID'):
            if self._siguiente_es('LPAREN'):
                return self._llamada_func()
            t = self._avanzar()
            return Identificador(nombre=t.value, line=t.line, column=t.column)
        if self._verificar(*OBJETOS_LENGUAJE):
            t = self._avanzar()
            return Identificador(nombre=t.value, line=t.line, column=t.column)
        if self._consumir('LPAREN'):
            expr = self._condicion()
            self._esperar('RPAREN', "Se esperaba ')' para cerrar la expresión")
            return expr
        actual = self._token_error_actual()
        raise ErrorSintactico(
            "Se esperaba un valor (número, cadena o identificador)",
            actual,
        )

    def _factor_simple(self) -> NodoAST:
        """factor_simple → ENTERO | FLOTANTE | CADENA | ID | LPAREN expresion RPAREN"""
        if self._verificar('ENTERO', 'FLOTANTE'):
            t = self._avanzar()
            return Literal(valor=t.value, tipo=t.type.lower(), line=t.line, column=t.column)
        if self._verificar('CADENA'):
            t = self._avanzar()
            return Literal(valor=t.value, tipo='cadena', line=t.line, column=t.column)
        if self._verificar('ID', *OBJETOS_LENGUAJE):
            t = self._avanzar()
            return Identificador(nombre=t.value, line=t.line, column=t.column)
        if self._consumir('LPAREN'):
            expr = self._expresion()
            self._esperar('RPAREN', "Se esperaba ')' para cerrar la expresión")
            return expr
        actual = self._token_error_actual()
        raise ErrorSintactico(
            "Se esperaba un valor o una expresión entre paréntesis",
            actual,
        )

    def _llamada_func(self) -> LlamadaFunc:
        """llamada_func → ID LPAREN argumentos? RPAREN"""
        nombre = self._avanzar()
        self._esperar('LPAREN', "Se esperaba '(' en la llamada a función")
        argumentos: List[NodoAST] = []
        if not self._verificar('RPAREN'):
            argumentos.append(self._expresion())
            while self._consumir('COMA'):
                argumentos.append(self._expresion())
        self._esperar('RPAREN', "Se esperaba ')' después de los argumentos")
        return LlamadaFunc(
            nombre=nombre.value,
            argumentos=argumentos,
            line=nombre.line,
            column=nombre.column,
        )


def _nodo_a_str(nodo) -> str:
    """Convierte un nodo AST hoja a su representación como cadena."""
    if isinstance(nodo, Identificador):
        return nodo.nombre
    elif isinstance(nodo, Literal):
        return str(nodo.valor)
    return str(nodo)
