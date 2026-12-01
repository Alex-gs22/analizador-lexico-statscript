"""Utilidades compartidas para resolución de rutas CSV, inferencia de esquema y visualización."""

import csv
from pathlib import Path
from typing import Any, Dict, List, Optional

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def resolve_csv_path(filename: str, source_path: Optional[str] = None) -> Optional[Path]:
    """Busca un archivo CSV relativo al archivo fuente, la carpeta data/ o la raíz del proyecto."""
    candidate = Path(filename)
    if candidate.is_absolute() and candidate.is_file():
        return candidate

    search_dirs: List[Path] = []
    if source_path:
        search_dirs.append(Path(source_path).resolve().parent)
    search_dirs.extend([
        Path.cwd(),
        PROJECT_ROOT / "data",
        PROJECT_ROOT,
    ])

    for base in search_dirs:
        full_path = (base / candidate).resolve()
        if full_path.is_file():
            return full_path
    return None


def parse_cell_value(raw: str) -> Any:
    """Convierte una celda CSV de texto a entero, flotante o cadena limpia."""
    text = raw.strip()
    if text == "":
        return ""
    try:
        return int(text)
    except ValueError:
        pass
    try:
        return float(text)
    except ValueError:
        return text


def infer_csv_schema(csv_path: Path) -> Dict[str, str]:
    """Infiere el tipo de cada columna de un archivo CSV ('entero', 'flotante' o 'cadena')."""
    schema: Dict[str, str] = {}
    with open(csv_path, "r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames:
            return schema
        rows = list(reader)
        for col in reader.fieldnames:
            col_name = col.strip()
            has_float = False
            is_string = False
            saw_value = False
            for row in rows:
                val = (row.get(col) or "").strip()
                if val == "":
                    continue
                saw_value = True
                try:
                    int(val)
                except ValueError:
                    try:
                        float(val)
                        has_float = True
                    except ValueError:
                        is_string = True
                        break
            if not saw_value or is_string:
                schema[col_name] = "cadena"
            elif has_float:
                schema[col_name] = "flotante"
            else:
                schema[col_name] = "entero"
    return schema


def format_table(headers: List[str], rows: List[Dict[str, Any]], max_rows: int = 15) -> str:
    """Formatea una lista de filas tabulares como tabla ASCII alineada."""
    if not headers:
        return "  (tabla sin columnas)"
    visible_rows = rows[:max_rows]
    widths = {h: len(str(h)) for h in headers}
    for row in visible_rows:
        for h in headers:
            widths[h] = max(widths[h], len(str(row.get(h, ""))))

    sep = "  +" + "+".join("-" * (widths[h] + 2) for h in headers) + "+"
    header_line = "  |" + "|".join(f" {str(h):<{widths[h]}} " for h in headers) + "|"

    lines = [sep, header_line, sep]
    for row in visible_rows:
        line = "  |" + "|".join(f" {str(row.get(h, '')):<{widths[h]}} " for h in headers) + "|"
        lines.append(line)
    lines.append(sep)
    if len(rows) > max_rows:
        lines.append(f"  ... ({len(rows) - max_rows} registros adicionales omitidos)")
    return "\n".join(lines)


def render_ascii_chart(
    chart_type: str,
    labels: List[str],
    values: List[float],
    second_values: Optional[List[float]] = None,
    title: str = "",
) -> str:
    """Genera una representación ASCII compacta para los tipos de gráfica de StatScript."""
    if not values:
        return f"  [Gráfica {chart_type}: sin datos numéricos disponibles]"

    lines = [f"  [Gráfica: {chart_type.upper()}] {title}".rstrip()]
    tipo = chart_type.lower()

    if tipo == "barras":
        max_val = max(abs(v) for v in values) or 1.0
        max_label = max((len(str(lb)) for lb in labels), default=8)
        max_label = min(max_label, 16)
        for lb, val in zip(labels[:12], values[:12]):
            bar_len = int(round((abs(val) / max_val) * 24))
            bar = "#" * max(bar_len, 1 if val != 0 else 0)
            lines.append(f"    {str(lb)[:max_label]:<{max_label}} | {bar:<24} {val:.2f}")

    elif tipo == "pastel":
        total = sum(abs(v) for v in values) or 1.0
        for lb, val in zip(labels[:10], values[:10]):
            pct = (abs(val) / total) * 100.0
            blocks = "*" * max(int(round(pct / 5.0)), 1)
            lines.append(f"    {str(lb):<16} {pct:5.1f}% ({val:.2f}) {blocks}")

    elif tipo == "lineas":
        min_v, max_v = min(values), max(values)
        span = (max_v - min_v) or 1.0
        for idx, (lb, val) in enumerate(zip(labels[:12], values[:12]), 1):
            pos = int(round(((val - min_v) / span) * 20))
            track = "." * pos + "o"
            lines.append(f"    {idx:>2}. {str(lb):<12} | {track:<22} {val:.2f}")

    elif tipo == "histograma":
        bins = 5
        min_v, max_v = min(values), max(values)
        span = (max_v - min_v) or 1.0
        step = span / bins
        counts = [0] * bins
        for v in values:
            idx = min(int((v - min_v) / step), bins - 1) if step > 0 else 0
            counts[idx] += 1
        max_c = max(counts) or 1
        for i, count in enumerate(counts):
            lo = min_v + i * step
            hi = lo + step
            bar = "#" * int(round((count / max_c) * 20))
            lines.append(f"    [{lo:6.1f}, {hi:6.1f}] | {bar:<20} ({count})")

    elif tipo == "dispersion" and second_values is not None:
        for lb, x_v, y_v in zip(labels[:12], values[:12], second_values[:12]):
            lines.append(f"    {str(lb):<14} -> (x={x_v:.2f}, y={y_v:.2f})")

    else:
        for lb, val in zip(labels[:10], values[:10]):
            lines.append(f"    {str(lb)}: {val:.2f}")

    return "\n".join(lines)
