"""
Nodos del Árbol de Sintaxis Abstracta (AST) para StatScript.

Cada clase representa un tipo de construcción del lenguaje.
El parser construye estas estructuras al analizar la lista de tokens.
"""

from dataclasses import dataclass, field
from typing import List, Any, Optional


@dataclass
class NodoAST:
    """Nodo base del árbol de sintaxis abstracta."""

    line: int = field(default=0, kw_only=True)
    column: int = field(default=0, kw_only=True)
    inferred_type: Optional[str] = field(default=None, kw_only=True)


# ── Nodo raíz y bloques ──

@dataclass
class Programa(NodoAST):
    """Representa un programa completo de StatScript (lista de declaraciones y sentencias)."""

    sentencias: List[NodoAST] = field(default_factory=list)


@dataclass
class Bloque(NodoAST):
    """Bloque delimitado por llaves con una secuencia de sentencias."""

    sentencias: List[NodoAST] = field(default_factory=list)


# ── Declaraciones y control de flujo ──

@dataclass
class Parametro(NodoAST):
    """Parámetro formal de una declaración de función."""

    nombre: str = ""
    tipo_anotado: Optional[str] = None


@dataclass
class FuncionDecl(NodoAST):
    """Declaración de función con parámetros, tipo de retorno opcional y cuerpo."""

    nombre: str = ""
    parametros: List[Parametro] = field(default_factory=list)
    tipo_retorno: Optional[str] = None
    cuerpo: Optional[Bloque] = None


@dataclass
class SiStmt(NodoAST):
    """Sentencia condicional si / sino."""

    condicion: Any = None
    entonces: Optional[Bloque] = None
    sino: Any = None


@dataclass
class MientrasStmt(NodoAST):
    """Ciclo mientras con condición booleana y cuerpo."""

    condicion: Any = None
    cuerpo: Optional[Bloque] = None


@dataclass
class RetornarStmt(NodoAST):
    """Sentencia de retorno dentro de una función."""

    expresion: Any = None


# ── Sentencias (comandos) ──

@dataclass
class CargarStmt(NodoAST):
    archivo: str = ""


@dataclass
class MostrarStmt(NodoAST):
    objetivo: str = ""
    expresion: Any = None


@dataclass
class CalcularStmt(NodoAST):
    funcion: str = ""
    columna: str = ""
    columnas: List[str] = field(default_factory=list)
    operador_extra: Optional[str] = None
    operando_extra: Any = None


@dataclass
class FiltrarStmt(NodoAST):
    condicion: Any = None


@dataclass
class OrdenarStmt(NodoAST):
    columna: str = ""
    orden: str = ""


@dataclass
class AgruparStmt(NodoAST):
    columna: str = ""


@dataclass
class GraficarStmt(NodoAST):
    tipo: str = ""
    columna: str = ""
    columnas: List[str] = field(default_factory=list)


@dataclass
class ExportarStmt(NodoAST):
    archivo: str = ""


@dataclass
class AsignacionStmt(NodoAST):
    nombre: str = ""
    expresion: Any = None


@dataclass
class LlamadaStmt(NodoAST):
    """Sentencia de invocación a función."""

    llamada: Optional["LlamadaFunc"] = None


# ── Expresiones ──

@dataclass
class Condicion(NodoAST):
    izquierda: Any = None
    operador: str = ""
    derecha: Any = None


@dataclass
class CondicionCompuesta(NodoAST):
    izquierda: Any = None
    operador_logico: str = ""
    derecha: Any = None


@dataclass
class ExpresionBinaria(NodoAST):
    izquierda: Any = None
    operador: str = ""
    derecha: Any = None


@dataclass
class UnarioOp(NodoAST):
    operador: str = ""
    operando: Any = None


@dataclass
class LlamadaFunc(NodoAST):
    nombre: str = ""
    argumentos: List[NodoAST] = field(default_factory=list)


@dataclass
class CalcularExpr(NodoAST):
    funcion: str = ""
    columnas: List[str] = field(default_factory=list)
    operador_extra: Optional[str] = None
    operando_extra: Any = None


@dataclass
class Literal(NodoAST):
    valor: Any = None
    tipo: str = ""


@dataclass
class Identificador(NodoAST):
    nombre: str = ""


# ── Impresión del AST ──

OPERADORES_SIMBOLO = {
    'MAYOR': '>', 'MENOR': '<', 'MAYOR_IGUAL': '>=', 'MENOR_IGUAL': '<=',
    'IGUAL': '==', 'DIFERENTE': '!=',
    'MAS': '+', 'MENOS': '-', 'MULTIPLICAR': '*', 'DIVIDIR': '/', 'MODULO': '%',
}


def imprimir_ast(nodo, indent=0):
    """Imprime el AST con indentación legible."""
    prefijo = "  " * indent

    if isinstance(nodo, Programa):
        print(f"{prefijo}Programa")
        for stmt in nodo.sentencias:
            imprimir_ast(stmt, indent + 1)

    elif isinstance(nodo, Bloque):
        print(f"{prefijo}Bloque")
        for stmt in nodo.sentencias:
            imprimir_ast(stmt, indent + 1)

    elif isinstance(nodo, FuncionDecl):
        params = ", ".join(
            f"{p.nombre}: {p.tipo_anotado}" if p.tipo_anotado else p.nombre
            for p in nodo.parametros
        )
        ret = f": {nodo.tipo_retorno}" if nodo.tipo_retorno else ""
        print(f"{prefijo}FuncionDecl(nombre=\"{nodo.nombre}\", params=[{params}]{ret})")
        if nodo.cuerpo:
            imprimir_ast(nodo.cuerpo, indent + 1)

    elif isinstance(nodo, SiStmt):
        print(f"{prefijo}SiStmt")
        print(f"{prefijo}  Condicion:")
        imprimir_ast(nodo.condicion, indent + 2)
        if nodo.entonces:
            print(f"{prefijo}  Entonces:")
            imprimir_ast(nodo.entonces, indent + 2)
        if nodo.sino:
            print(f"{prefijo}  Sino:")
            imprimir_ast(nodo.sino, indent + 2)

    elif isinstance(nodo, MientrasStmt):
        print(f"{prefijo}MientrasStmt")
        print(f"{prefijo}  Condicion:")
        imprimir_ast(nodo.condicion, indent + 2)
        if nodo.cuerpo:
            imprimir_ast(nodo.cuerpo, indent + 1)

    elif isinstance(nodo, RetornarStmt):
        print(f"{prefijo}RetornarStmt")
        if nodo.expresion is not None:
            imprimir_ast(nodo.expresion, indent + 1)

    elif isinstance(nodo, CargarStmt):
        print(f"{prefijo}CargarStmt(archivo=\"{nodo.archivo}\")")

    elif isinstance(nodo, MostrarStmt):
        if nodo.expresion is not None:
            print(f"{prefijo}MostrarStmt")
            imprimir_ast(nodo.expresion, indent + 1)
        else:
            print(f"{prefijo}MostrarStmt(objetivo=\"{nodo.objetivo}\")")

    elif isinstance(nodo, CalcularStmt):
        print(f"{prefijo}CalcularStmt(funcion=\"{nodo.funcion}\", columna=\"{nodo.columna}\")")

    elif isinstance(nodo, CalcularExpr):
        cols = ", ".join(nodo.columnas)
        extra = ""
        if nodo.operador_extra:
            op_sym = OPERADORES_SIMBOLO.get(nodo.operador_extra, nodo.operador_extra)
            extra = f" {op_sym} {_valor_str(nodo.operando_extra)}"
        print(f"{prefijo}CalcularExpr(funcion=\"{nodo.funcion}\", columnas=\"{cols}{extra}\")")

    elif isinstance(nodo, FiltrarStmt):
        print(f"{prefijo}FiltrarStmt")
        imprimir_ast(nodo.condicion, indent + 1)

    elif isinstance(nodo, OrdenarStmt):
        orden = nodo.orden if nodo.orden else "default"
        print(f"{prefijo}OrdenarStmt(columna=\"{nodo.columna}\", orden=\"{orden}\")")

    elif isinstance(nodo, AgruparStmt):
        print(f"{prefijo}AgruparStmt(columna=\"{nodo.columna}\")")

    elif isinstance(nodo, GraficarStmt):
        print(f"{prefijo}GraficarStmt(tipo=\"{nodo.tipo}\", columna=\"{nodo.columna}\")")

    elif isinstance(nodo, ExportarStmt):
        print(f"{prefijo}ExportarStmt(archivo=\"{nodo.archivo}\")")

    elif isinstance(nodo, AsignacionStmt):
        print(f"{prefijo}AsignacionStmt(nombre=\"{nodo.nombre}\")")
        imprimir_ast(nodo.expresion, indent + 1)

    elif isinstance(nodo, LlamadaStmt):
        print(f"{prefijo}LlamadaStmt")
        if nodo.llamada:
            imprimir_ast(nodo.llamada, indent + 1)

    elif isinstance(nodo, LlamadaFunc):
        print(f"{prefijo}LlamadaFunc(nombre=\"{nodo.nombre}\")")
        for arg in nodo.argumentos:
            imprimir_ast(arg, indent + 1)

    elif isinstance(nodo, CondicionCompuesta):
        op = nodo.operador_logico.upper()
        if nodo.derecha is None:
            print(f"{prefijo}NegacionLogica(NO)")
            imprimir_ast(nodo.izquierda, indent + 1)
        else:
            print(f"{prefijo}CondicionCompuesta(op=\"{op}\")")
            imprimir_ast(nodo.izquierda, indent + 1)
            imprimir_ast(nodo.derecha, indent + 1)

    elif isinstance(nodo, Condicion):
        if nodo.operador == 'BOOL':
            izq = _valor_str(nodo.izquierda)
            print(f"{prefijo}Condicion({izq})")
        else:
            op_sym = OPERADORES_SIMBOLO.get(nodo.operador, nodo.operador)
            izq = _valor_str(nodo.izquierda)
            der = _valor_str(nodo.derecha)
            print(f"{prefijo}Condicion({izq} {op_sym} {der})")

    elif isinstance(nodo, ExpresionBinaria):
        op_sym = OPERADORES_SIMBOLO.get(nodo.operador, nodo.operador)
        print(f"{prefijo}ExpresionBinaria(op=\"{op_sym}\")")
        imprimir_ast(nodo.izquierda, indent + 1)
        imprimir_ast(nodo.derecha, indent + 1)

    elif isinstance(nodo, UnarioOp):
        op_sym = OPERADORES_SIMBOLO.get(nodo.operador, nodo.operador)
        print(f"{prefijo}UnarioOp(op=\"{op_sym}\")")
        imprimir_ast(nodo.operando, indent + 1)

    elif isinstance(nodo, Literal):
        print(f"{prefijo}Literal({nodo.valor!r})")

    elif isinstance(nodo, Identificador):
        print(f"{prefijo}Identificador(\"{nodo.nombre}\")")

    else:
        print(f"{prefijo}{nodo}")


def _valor_str(nodo):
    """Convierte un nodo hoja a representación corta para impresión inline."""
    if isinstance(nodo, Identificador):
        return nodo.nombre
    elif isinstance(nodo, Literal):
        return repr(nodo.valor)
    elif isinstance(nodo, UnarioOp):
        op_sym = OPERADORES_SIMBOLO.get(nodo.operador, nodo.operador)
        return f"{op_sym}{_valor_str(nodo.operando)}"
    elif isinstance(nodo, ExpresionBinaria):
        op_sym = OPERADORES_SIMBOLO.get(nodo.operador, nodo.operador)
        return f"({_valor_str(nodo.izquierda)} {op_sym} {_valor_str(nodo.derecha)})"
    elif isinstance(nodo, LlamadaFunc):
        args = ", ".join(_valor_str(a) for a in nodo.argumentos)
        return f"{nodo.nombre}({args})"
    return str(nodo)
