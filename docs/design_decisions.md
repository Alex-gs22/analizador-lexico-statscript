# Decisiones de Diseño — Compilador StatScript

Este documento resume las decisiones arquitectónicas tomadas durante la evolución de **StatScript**, desde el analizador léxico inicial hasta el compilador e intérprete completo de cuatro fases.

## 1. Extensión Retrocompatible del Lenguaje
- Se conservaron intactas las **33 palabras reservadas** del semestre anterior (comandos estadísticos, funciones de agregación, tipos de gráfica, preposiciones, modificadores, operadores lógicos y objetos del lenguaje), así como la sintaxis declarativa de comandos terminados en `;`.
- Para soportar programación estructurada y validación semántica completa, se añadieron de forma aditiva `funcion`, `retornar`, `si`, `sino`, `mientras`, las anotaciones de tipo opcionales (`entero`, `flotante`, `cadena`) y los delimitadores `{`, `}` y `:`.
- Todas las pruebas heredadas del analizador léxico y sintáctico inicial continúan ejecutándose sin modificaciones.

## 2. Parser Recursivo Descendente LL(1) con Recuperación en Modo Pánico
- Se optó por un parser recursivo descendente manual en `src/parser.py` en lugar de un generador automático (como ANTLR) para mantener cero dependencias externas y control explícito sobre la precedencia de operadores (`o` < `y` < `no` < relacionales < `+,-` < `*,/,%` < unario `-` < primarios).
- Ante errores sintácticos, el método `_sincronizar()` avanza en modo pánico hasta el siguiente `;`, llave de cierre `}` o inicio válido de sentencia, permitiendo reportar múltiples errores en una sola pasada y evitando bucles infinitos mediante seguimiento de la posición de inicio de sentencia.

## 3. Tabla de Símbolos con Alcances Anidados e Inferencia de Esquema CSV
- `SymbolTable` (`src/symbol_table.py`) administra una pila de diccionarios para diferenciar el alcance global, los marcos de función (`is_function=True`) y los bloques anidados (`si`/`mientras`), evitando que variables locales alteren variables globales homónimas.
- El analizador semántico (`src/semantic_analyzer.py`) trabaja en dos pasadas: primero registra todas las firmas de funciones (habilitando recursión mutua o directa y detección de redeclaraciones), y después recorre el AST validando tipos, aridad, retornos y columnas.
- Al encontrar `cargar "archivo.csv";`, si el archivo existe en el proyecto, se infiere automáticamente el tipo de cada columna (`entero`, `flotante`, `cadena`) para validar operaciones estadísticas numéricas en tiempo de compilación.

## 4. Backend Dual: Generador TAC + Intérprete Directo del AST
- **Generación de Código Intermedio (`src/codegen.py`)**: traduce el AST anotado a Código de Tres Direcciones (TAC) con temporales (`t1`, `t2`, ...) y etiquetas de salto (`L1`, `L2`, ...), aplicando **plegado de constantes** (*constant folding*) sobre subexpresiones literales cuando no involucran división/módulo por cero.
- **Intérprete Directo (`src/interpreter.py`)**: ejecuta directamente el AST con pila de marcos de activación para recursión (límite de profundidad 500), control de ciclos (`MAX_LOOP_ITERATIONS = 100000`), lectura/escritura real de archivos CSV con la biblioteca estándar `csv` y `statistics`, y renderizado de gráficas ASCII en consola.

## 5. Manejo Unificado de Errores y Cero Dependencias Externas
- Todos los errores se canalizan mediante `ErrorReporter` (`src/errors.py`) bajo un formato uniforme `[FASE] Linea L, Columna C: mensaje`, cubriendo las cuatro fases: `LEXER`, `PARSER`, `SEMANTIC` y `RUNTIME`.
- Todo el compilador está implementado exclusivamente con Python 3.12 estándar (`dataclasses`, `csv`, `statistics`, `math`, `argparse`, `pathlib`), garantizando portabilidad inmediata sin instalación de paquetes adicionales.
