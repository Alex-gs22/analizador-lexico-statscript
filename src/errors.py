"""Módulo de manejo unificado de errores para todas las fases de StatScript."""

from dataclasses import dataclass
from typing import List, Optional


VALID_PHASES = frozenset({"LEXER", "PARSER", "SEMANTIC", "RUNTIME"})


@dataclass
class CompilerError:
    """Representa un error detectado en alguna fase del compilador."""

    phase: str
    line: int
    column: int
    message: str
    lexeme: Optional[str] = None

    def __str__(self) -> str:
        base = f"[{self.phase}] Linea {self.line}, Columna {self.column}: {self.message}"
        if self.lexeme is not None:
            return f"{base} {self.lexeme!r}"
        return base


class ErrorReporter:
    """Acumula y formatea errores de compilación y ejecución por fase."""

    def __init__(self) -> None:
        self.errors: List[CompilerError] = []

    def report(
        self,
        phase: str,
        line: int,
        column: int,
        message: str,
        lexeme: Optional[str] = None,
    ) -> CompilerError:
        """Registra un nuevo error en la lista unificada."""
        normalized_phase = phase.upper()
        err = CompilerError(
            phase=normalized_phase,
            line=line,
            column=column,
            message=message,
            lexeme=lexeme,
        )
        self.errors.append(err)
        return err

    def errors_for(self, phase: str) -> List[CompilerError]:
        """Retorna los errores pertenecientes a una fase específica."""
        target = phase.upper()
        return [err for err in self.errors if err.phase == target]

    def has_errors(self, phase: Optional[str] = None) -> bool:
        """Indica si existen errores globales o en una fase específica."""
        if phase is None:
            return len(self.errors) > 0
        return len(self.errors_for(phase)) > 0

    def count(self, phase: Optional[str] = None) -> int:
        """Retorna la cantidad total de errores o los de una fase."""
        if phase is None:
            return len(self.errors)
        return len(self.errors_for(phase))

    def print_all(self, phase: Optional[str] = None) -> None:
        """Imprime los errores registrados, opcionalmente filtrados por fase."""
        items = self.errors if phase is None else self.errors_for(phase)
        for err in items:
            print(f"  {err}")

    def clear(self) -> None:
        """Limpia todos los errores acumulados."""
        self.errors.clear()
