"""Suite automatizada de pruebas para todas las fases del compilador StatScript."""

import sys
import tempfile
from pathlib import Path
from typing import Callable, List, Optional, Tuple

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from errors import ErrorReporter
from scanner import Scanner
from parser import Parser
from semantic_analyzer import SemanticAnalyzer
from codegen import TACGenerator
from interpreter import Interpreter, RuntimeErrorSignal


def run_pipeline(
    filepath: Path,
    output_dir: str,
) -> Tuple[bool, ErrorReporter, List[str], List[str]]:
    """Ejecuta el pipeline completo sobre un archivo y devuelve estado, errores, TAC y salida."""
    source = filepath.read_text(encoding="utf-8")
    reporter = ErrorReporter()

    tokens = Scanner(source, error_reporter=reporter).scan_tokens()
    if reporter.has_errors("LEXER"):
        return False, reporter, [], []

    parser = Parser(tokens, error_reporter=reporter)
    ast = parser.parse()
    if parser.tiene_errores():
        return False, reporter, [], []

    analyzer = SemanticAnalyzer(reporter, source_path=str(filepath))
    analyzer.analyze(ast)
    if reporter.has_errors("SEMANTIC"):
        return False, reporter, [], []

    codegen = TACGenerator()
    tac = codegen.generate(ast)

    interpreter = Interpreter(
        reporter,
        source_path=str(filepath),
        output_dir=output_dir,
        emit_stdout=False,
    )
    try:
        output = interpreter.execute(ast)
    except RuntimeErrorSignal:
        return False, reporter, tac, interpreter.output

    return True, reporter, tac, output


def main() -> int:
    valid_cases: List[Tuple[str, Optional[Callable[[List[str], List[str]], bool]]]] = [
        ("tests/valid/programa1.sts", lambda tac, out: len(tac) >= 10 and any("Exportado" in l for l in out)),
        ("tests/valid/programa2.sts", lambda tac, out: len(tac) >= 20 and any("promedio(" in l for l in out)),
        ("tests/valid/demo_precedencia.sts", lambda tac, out: len(tac) >= 8 and any("Exportado" in l for l in out)),
        ("tests/valid/factorial.sts", lambda tac, out: any(l.strip() == "120" for l in out)),
        ("tests/valid/funciones_y_control.sts", lambda tac, out: any(l.strip() == "21" for l in out) and any(l.strip() == "Aprobado" for l in out)),
        ("tests/valid/analisis_completo.sts", lambda tac, out: any(l.strip() == "2" for l in out) and any("Exportado" in l for l in out)),
        ("examples/fibonacci.sts", lambda tac, out: any(l.strip() == "8" for l in out)),
        ("examples/analisis_ventas.sts", lambda tac, out: any("Exportado" in l for l in out)),
        ("examples/estadistica_notas.sts", lambda tac, out: any("Exportado" in l for l in out)),
    ]

    invalid_cases: List[Tuple[str, str, int]] = [
        ("tests/invalid/errores1.sts", "LEXER", 5),
        ("tests/invalid/errores2.sts", "LEXER", 6),
        ("tests/invalid/demo_panic.sts", "PARSER", 2),
        ("tests/invalid/syntax_errors.sts", "PARSER", 3),
        ("tests/invalid/semantic_errors.sts", "SEMANTIC", 4),
        ("tests/invalid/type_errors.sts", "SEMANTIC", 4),
        ("tests/invalid/runtime_errors.sts", "RUNTIME", 1),
    ]

    passed = 0
    failed = 0

    print("\n" + "=" * 72)
    print(" StatScript — Suite Automatizada de Pruebas")
    print("=" * 72)

    with tempfile.TemporaryDirectory() as tmp_dir:
        print("\n[Pruebas Válidas y Ejemplos]")
        for rel_path, check_fn in valid_cases:
            full_path = PROJECT_ROOT / rel_path
            ok, reporter, tac, out = run_pipeline(full_path, tmp_dir)
            cond_ok = ok and (check_fn(tac, out) if check_fn else True)
            status = "PASS" if cond_ok else "FAIL"
            if cond_ok:
                passed += 1
                detail = f"TAC={len(tac)} instr, salida={len(out)} líneas"
            else:
                failed += 1
                errs = "; ".join(str(e) for e in reporter.errors) or f"salida={out}"
                detail = errs
            print(f"  [{status}] {rel_path:<36} ({detail})")

        print("\n[Pruebas con Errores Esperados]")
        for rel_path, expected_phase, min_errors in invalid_cases:
            full_path = PROJECT_ROOT / rel_path
            ok, reporter, _, _ = run_pipeline(full_path, tmp_dir)
            count = reporter.count(expected_phase)
            cond_ok = (not ok) and count >= min_errors
            status = "PASS" if cond_ok else "FAIL"
            if cond_ok:
                passed += 1
            else:
                failed += 1
            print(
                f"  [{status}] {rel_path:<36} "
                f"(esperado {expected_phase}>={min_errors}, obtenido {expected_phase}={count})"
            )

    total = passed + failed
    print("\n" + "-" * 72)
    print(f" Resumen: {passed}/{total} pruebas exitosas, {failed} fallida(s)")
    print("-" * 72)
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
