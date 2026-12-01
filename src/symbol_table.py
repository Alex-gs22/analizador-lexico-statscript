"""Tabla de símbolos con soporte para alcances anidados (global, función y bloque)."""

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple


@dataclass
class Symbol:
    """Entrada individual dentro de la tabla de símbolos."""

    name: str
    type: str
    kind: str  # "VARIABLE", "FUNCION", "PARAMETRO", "COLUMNA"
    scope: int
    line: int = 0
    column: int = 0
    params: Optional[List[Tuple[str, Optional[str]]]] = None
    return_type: Optional[str] = None
    value: Any = None


class SymbolTable:
    """Administra una pila de alcances y conserva el historial para inspección."""

    def __init__(self) -> None:
        self.scopes: List[Dict[str, Symbol]] = [{}]
        self.scope_names: List[str] = ["global"]
        self._frame_floors: List[int] = [0]
        self.history: List[Tuple[str, Symbol]] = []

    @property
    def current_scope(self) -> int:
        return len(self.scopes) - 1

    @property
    def function_scope_floor(self) -> int:
        return self._frame_floors[-1]

    def enter_scope(self, name: str, is_function: bool = False) -> int:
        """Abre un nuevo alcance léxico en la pila."""
        self.scopes.append({})
        self.scope_names.append(name)
        if is_function:
            self._frame_floors.append(self.current_scope)
        return self.current_scope

    def exit_scope(self) -> None:
        """Cierra el alcance actual manteniendo protegido el alcance global."""
        if len(self.scopes) <= 1:
            return
        exiting_idx = self.current_scope
        self.scopes.pop()
        self.scope_names.pop()
        if len(self._frame_floors) > 1 and self._frame_floors[-1] == exiting_idx:
            self._frame_floors.pop()

    def declare(self, symbol: Symbol) -> bool:
        """Declara un símbolo en el alcance actual. Retorna False si ya existe en ese alcance."""
        current = self.scopes[-1]
        if symbol.name in current:
            return False
        symbol.scope = self.current_scope
        current[symbol.name] = symbol
        self.history.append((self.scope_names[-1], symbol))
        return True

    def lookup(self, name: str) -> Optional[Symbol]:
        """Busca un símbolo desde el alcance actual hacia el alcance global."""
        for scope_dict in reversed(self.scopes):
            if name in scope_dict:
                return scope_dict[name]
        return None

    def lookup_in_current_frame(self, name: str) -> Optional[Symbol]:
        """Busca un símbolo únicamente dentro del marco de función (o global) activo."""
        for idx in range(len(self.scopes) - 1, self.function_scope_floor - 1, -1):
            if name in self.scopes[idx]:
                return self.scopes[idx][name]
        return None

    def lookup_current(self, name: str) -> Optional[Symbol]:
        """Busca un símbolo únicamente en el alcance superior de la pila."""
        return self.scopes[-1].get(name)

    def format_table(self) -> str:
        """Genera una representación tabular legible de los símbolos registrados."""
        if not self.history:
            return "  (tabla de símbolos vacía)"

        lines: List[str] = []
        for scope_name, sym in self.history:
            if sym.kind == "FUNCION":
                param_str = ", ".join(
                    f"{p_name}: {p_type}" if p_type else p_name
                    for p_name, p_type in (sym.params or [])
                )
                ret = sym.return_type or "desconocido"
                lines.append(
                    f"  - {sym.name} [FUNCION] ({scope_name}) params: [{param_str}], retorno: {ret}"
                )
            else:
                lines.append(
                    f"  - {sym.name} [{sym.kind}] ({scope_name}) tipo: {sym.type}"
                )
        return "\n".join(lines)
