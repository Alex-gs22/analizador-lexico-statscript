"""
Punto de entrada principal del compilador e intérprete StatScript.

Orquesta las cuatro fases del pipeline:
  1. Análisis Léxico (Scanner)
  2. Análisis Sintáctico (Parser LL(1) -> AST)
  3. Análisis Semántico (Tabla de Símbolos, tipos y alcances)
  4. Generación de Código Intermedio (TAC) e Interpretación
"""

import argparse
import sys
from pathlib import Path
from typing import Optional

from errors import ErrorReporter
from scanner import Scanner
from parser import Parser
from ast_nodes import imprimir_ast
from semantic_analyzer import SemanticAnalyzer
from codegen import TACGenerator
from interpreter import Interpreter, RuntimeErrorSignal


def print_tokens(tokens) -> None:
    """Imprime la lista de tokens numerada, excluyendo errores, NEWLINE y EOF."""
    valid = [t for t in tokens if not t.is_error() and not t.is_newline() and not t.is_eof()]
    if not valid:
        print("  (sin tokens)")
        return
    for i, token in enumerate(valid, 1):
        print(f"  {i}: ({token.type}, {token.value!r})")


def print_errors(tokens) -> None:
    """Imprime la lista de errores léxicos con línea, columna y descripción."""
    errors = [t for t in tokens if t.is_error()]
    if not errors:
        print("  Sin errores léxicos.")
        return
    for error in errors:
        msg = error.error_message or "Símbolo no reconocido"
        print(f"  Linea {error.line}, Columna {error.column}: {msg} {error.value!r}")


def print_parser_errors(errores) -> None:
    """Imprime la lista de errores sintácticos detectados por el parser."""
    if not errores:
        print("  Sin errores sintácticos.")
        return
    for error in errores:
        print(f"  {error}")


def compile_and_run(
    source: str,
    label: str = "",
    source_path: Optional[str] = None,
    show_tokens: bool = False,
    show_tac: bool = False,
    emit_tac_path: Optional[str] = None,
    output_dir: Optional[str] = None,
) -> int:
    """Ejecuta el pipeline completo de compilación e interpretación sobre un código fuente."""
    reporter = ErrorReporter()

    print(f"\n{'=' * 64}")
    if label:
        print(f" Archivo: {label}")
    print(" StatScript — Compilador e Intérprete (Pipeline Completo)")
    print(f"{'=' * 64}")

    # Fase 1: Análisis Léxico
    print("\n=== ANÁLISIS LÉXICO ===")
    scanner = Scanner(source, error_reporter=reporter)
    tokens = scanner.scan_tokens()
    valid_tokens = [t for t in tokens if not t.is_error() and not t.is_newline() and not t.is_eof()]
    print(f"  Tokens reconocidos: {len(valid_tokens)}")

    if show_tokens or reporter.has_errors("LEXER"):
        print("\nToken List:")
        print_tokens(tokens)

    if reporter.has_errors("LEXER"):
        print("\nError List (léxicos):")
        reporter.print_all("LEXER")
        print(f"\nCompilación abortada con {reporter.count('LEXER')} error(es) léxico(s).")
        return 1
    print("  Estado: PASS (sin errores léxicos)")

    # Fase 2: Análisis Sintáctico
    print("\n=== ANÁLISIS SINTÁCTICO (AST) ===")
    parser = Parser(tokens, error_reporter=reporter)
    ast = parser.parse()

    if parser.tiene_errores():
        print("Error List (sintácticos):")
        reporter.print_all("PARSER")
        print(f"\nCompilación abortada con {reporter.count('PARSER')} error(es) sintáctico(s).")
        return 1

    imprimir_ast(ast)
    print(f"\n  Estado: PASS ({len(ast.sentencias)} declaración(es)/sentencia(s) en AST)")

    # Fase 3: Análisis Semántico
    print("\n=== ANÁLISIS SEMÁNTICO ===")
    analyzer = SemanticAnalyzer(reporter, source_path=source_path)
    symbol_table = analyzer.analyze(ast)

    print("Tabla de símbolos:")
    print(symbol_table.format_table())

    if reporter.has_errors("SEMANTIC"):
        print("\nError List (semánticos):")
        reporter.print_all("SEMANTIC")
        print(f"\nCompilación abortada con {reporter.count('SEMANTIC')} error(es) semántico(s).")
        return 1

    print("  Verificación de tipos: PASS")
    print("  Verificación de alcance: PASS")

    # Fase 4A: Generación de Código Intermedio (TAC)
    print("\n=== GENERACIÓN DE CÓDIGO INTERMEDIO (TAC) ===")
    codegen = TACGenerator()
    tac_instructions = codegen.generate(ast)
    print(f"  Instrucciones TAC generadas: {len(tac_instructions)} (constantes plegadas: {codegen.optimizations_applied})")
    if show_tac or len(tac_instructions) <= 45:
        print(codegen.format_code())

    if emit_tac_path:
        tac_file = Path(emit_tac_path)
        tac_file.parent.mkdir(parents=True, exist_ok=True)
        tac_file.write_text("\n".join(tac_instructions) + "\n", encoding="utf-8")
        print(f"  Código TAC guardado en: {tac_file}")

    # Fase 4B: Interpretación Directa
    print("\n=== INTERPRETACIÓN (EJECUCIÓN) ===")
    interpreter = Interpreter(
        reporter,
        source_path=source_path,
        output_dir=output_dir,
        emit_stdout=True,
    )
    try:
        interpreter.execute(ast)
    except RuntimeErrorSignal:
        print("\nError List (ejecución):")
        reporter.print_all("RUNTIME")
        print("\nEjecución abortada con errores en tiempo de ejecución (Exit code: 1).")
        return 1

    if not interpreter.output:
        print("  (ejecución completada sin salida en consola)")
    print("\nExit code: 0")
    return 0


def analyze(source: str, label: str = "") -> int:
    """Alias compatible con versiones previas para ejecutar el pipeline completo."""
    return compile_and_run(source, label=label, show_tokens=True)


def _build_arg_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        description="StatScript — Compilador e Intérprete (Lexer, Parser, Semántico, TAC, Intérprete)"
    )
    ap.add_argument("archivo", nargs="?", help="Ruta al archivo fuente .sts")
    ap.add_argument("--tokens", action="store_true", help="Mostrar la lista completa de tokens")
    ap.add_argument("--tac", action="store_true", help="Mostrar siempre todas las instrucciones TAC")
    ap.add_argument("--emit-tac", metavar="RUTA", help="Guardar código intermedio TAC en un archivo")
    ap.add_argument("--output-dir", metavar="DIR", help="Directorio destino para archivos CSV exportados")
    return ap


def main() -> None:
    args = _build_arg_parser().parse_args()

    if args.archivo:
        filepath = args.archivo
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                source = f.read()
        except FileNotFoundError:
            print(f"Error: No se encontró el archivo '{filepath}'")
            sys.exit(1)
        except IOError as e:
            print(f"Error al leer el archivo: {e}")
            sys.exit(1)

        exit_code = compile_and_run(
            source,
            label=filepath,
            source_path=filepath,
            show_tokens=args.tokens,
            show_tac=args.tac,
            emit_tac_path=args.emit_tac,
            output_dir=args.output_dir,
        )
        sys.exit(exit_code)
    else:
        print("StatScript — Compilador e Intérprete")
        print("Escribe tu programa StatScript (línea vacía para compilar y ejecutar):\n")

        lines = []
        while True:
            try:
                line = input()
            except EOFError:
                break
            if line == "":
                break
            lines.append(line)

        source = "\n".join(lines)
        exit_code = compile_and_run(
            source,
            show_tokens=args.tokens,
            show_tac=args.tac,
            emit_tac_path=args.emit_tac,
            output_dir=args.output_dir,
        )
        sys.exit(exit_code)


if __name__ == "__main__":
    main()
