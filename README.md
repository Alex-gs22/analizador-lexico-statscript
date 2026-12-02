# StatScript — Compilador Completo

Compilador e intérprete educativo para **StatScript**, un lenguaje imperativo y de dominio específico (DSL) escrito en español para análisis estadístico de datos tabulares (CSV), funciones tipadas y control de flujo. Incluye analizador léxico, parser recursivo descendente LL(1), analizador semántico con tabla de símbolos, generador de código intermedio (TAC) e intérprete directo.

---

## Información del Curso

| Campo | Valor |
| --- | --- |
| **Materia** | Programación de Sistemas de Base II |
| **Institución** | Universidad Autónoma de Tamaulipas — Facultad de Ingeniería Tampico |
| **Semestre** | 9° Semestre · 2026-3 |
| **Docente** | Mtro. Muñoz Quintero Dante Adolfo |

## Integrantes del Equipo

| Nombre | Matrícula | Rol Principal |
| --- | --- | --- |
| Cabrales Cruz Raciel Julian | `2223330141` | Parser LL(1) & Construcción del AST |
| Guzmán Sánchez Alex Arath | `2223330162` | Análisis Semántico & Tabla de Símbolos |
| Muñoz Perales Luis Gonzalo | `2193283019` | Generación de Código Intermedio (TAC) & Integración |
| Saenz Rico Perez Marco Fernando | `2223330190` | Intérprete AST, Pruebas & Documentación |

---

## Descripción del Lenguaje

**StatScript** (extensión `.sts`) combina instrucciones declarativas en español orientadas a datos tabulares CSV (`cargar`, `calcular`, `filtrar`, `ordenar`, `agrupar`, `graficar`, `exportar`, `mostrar`) con construcciones imperativas completas: funciones con parámetros y retorno tipado (`funcion`, `retornar`), condicionales (`si` / `sino`), ciclos (`mientras`) y expresiones aritméticas, relacionales y lógicas.

### Ejemplo de código StatScript

```text
funcion aplicar_margen(valor: flotante, tasa: flotante): flotante {
    incremento = valor * tasa;
    retornar valor + incremento;
}

cargar "ventas_2024.csv";

promedio_precio = calcular promedio de precio;
precio_proyectado = aplicar_margen(promedio_precio, 0.16);
mostrar precio_proyectado;

filtrar precio > 100 y categoria == "electrónica";
ordenar precio descendente;
graficar barras de ventas;
exportar "reporte_integral.csv";
```

---

## Fases del Compilador

1. **Lexer (`2026-1`)** — Tokenización de 41 palabras reservadas, operadores, literales y comentarios.
2. **Parser (`2026-3`)** — Análisis sintáctico recursivo descendente LL(1), construcción del AST y recuperación en modo pánico.
3. **Análisis Semántico (`2026-3`)** — Tabla de símbolos con alcances anidados, inferencia de esquema CSV y verificación de tipos/aridad.
4. **Codegen TAC e Intérprete (`2026-3`)** — Generación de Código de Tres Direcciones con plegado de constantes y ejecución directa del AST.

---

## Cómo Ejecutar

### Requisitos

- Python 3.12 o superior
- Sin dependencias externas de ejecución (únicamente biblioteca estándar de Python)

### Compilar y Ejecutar

```bash
# Clonar repositorio
git clone https://github.com/Sync-Thread/analizador-lexico-statscript.git
cd analizador-lexico-statscript

# Ejecutar un programa completo
python3 src/main.py tests/valid/analisis_completo.sts

# Mostrar también la lista de tokens o guardar el código intermedio TAC
python3 src/main.py tests/valid/factorial.sts --tokens --tac

# Ejecutar la suite automatizada de pruebas
python3 tests/test_runner.py
```

### Modo interactivo

```bash
python3 src/main.py
```

Escribe instrucciones StatScript en consola y presiona Enter en una línea vacía para ejecutar el pipeline completo.

---

## Estructura del Proyecto

```text
analizador-lexico-statscript/
├── README.md
├── .gitignore
├── LICENSE
├── src/
│   ├── main.py                # Punto de entrada y orquestador del pipeline
│   ├── tokens.py              # Definición de tipos de token y palabras reservadas
│   ├── token_model.py         # Modelo de datos del token
│   ├── scanner.py             # Analizador léxico manual
│   ├── parser.py              # Analizador sintáctico recursivo descendente LL(1)
│   ├── ast_nodes.py           # Nodos del Árbol de Sintaxis Abstracta (AST)
│   ├── semantic_analyzer.py   # Verificación de tipos, alcances y esquema CSV
│   ├── symbol_table.py        # Tabla de símbolos con alcances anidados
│   ├── codegen.py             # Generador de código intermedio TAC + constant folding
│   ├── interpreter.py         # Intérprete directo del AST
│   ├── errors.py              # Manejo unificado de errores por fase
│   └── utils.py               # Utilidades de CSV, formato tabular y gráficas ASCII
├── grammar/
│   ├── statscript_rules.py    # Reglas léxicas formales
│   └── statscript.ebnf        # Gramática EBNF completa del lenguaje
├── data/
│   ├── ventas_2024.csv        # Conjunto de datos de ventas
│   ├── calificaciones.csv     # Conjunto de datos académicos
│   └── calificaciones_2024.csv
├── tests/
│   ├── test_runner.py         # Suite automatizada de pruebas (16 casos)
│   ├── valid/                 # 6 programas válidos (incluye recursión, control de flujo y DSL)
│   └── invalid/               # 7 programas con errores léxicos, sintácticos, semánticos, de tipo y ejecución
├── examples/
│   ├── fibonacci.sts
│   ├── analisis_ventas.sts
│   └── estadistica_notas.sts
└── docs/
    ├── entregable_final.pdf   # Documento técnico y demostración funcional
    ├── architecture.png       # Diagrama de arquitectura de 4 fases
    ├── grammar_diagram.png    # Diagrama de producciones de la gramática
    └── design_decisions.md    # Decisiones de diseño del compilador
```

---

## Tokens Reconocidos

| Categoría | Tokens / Ejemplos | Descripción |
| --- | --- | --- |
| **Comandos DSL** | `cargar`, `mostrar`, `calcular`, `filtrar`, `ordenar`, `agrupar`, `graficar`, `exportar` | Instrucciones principales sobre datos tabulares |
| **Control y funciones** | `si`, `sino`, `mientras`, `funcion`, `retornar` | Estructuras de flujo y subrutinas |
| **Tipos de dato** | `entero`, `flotante`, `cadena` | Anotaciones opcionales de parámetros y retorno |
| **Funciones estadísticas** | `promedio`, `mediana`, `moda`, `desviacion`, `varianza`, `conteo`, `suma`, `minimo`, `maximo`, `correlacion` | Cálculos estadísticos sobre columnas |
| **Tipos de gráfica** | `barras`, `lineas`, `pastel`, `dispersion`, `histograma` | Visualizaciones en consola |
| **Conectores y lógica** | `de`, `por`, `ascendente`, `descendente`, `y`, `o`, `no`, `datos`, `columnas`, `registros` | Preposiciones, orden, operadores lógicos y objetos |
| **Operadores** | `+`, `-`, `*`, `/`, `%`, `=`, `>`, `<`, `>=`, `<=`, `==`, `!=` | Aritméticos, asignación y relacionales |
| **Delimitadores** | `;`, `,`, `(`, `)`, `{`, `}`, `:` | Separadores y agrupadores de bloque/tipo |
| **Literales e IDs** | Enteros (`42`), flotantes (`3.14`), cadenas (`"texto"`), identificadores (`total`) | Valores y nombres definidos por el usuario |
| **Comentarios** | `-- línea` y `<-- bloque -->` | Descartados durante el análisis léxico |

---

## Reportes de Error

El compilador reporta errores unificados con fase, línea, columna y descripción detallada:

```text
[LEXER] Linea 10, Columna 8: Cadena sin cerrar '"archivo_sin_cerrar.csv;'
[PARSER] Linea 4, Columna 20: Se esperaba ')' para cerrar la expresión
[SEMANTIC] Linea 11, Columna 7: La función 'multiplicar' espera 2 argumento(s), recibió 1
[RUNTIME] Linea 5, Columna 22: División por cero
```

---

## Documentación Completa

Consulta [docs/entregable_final.pdf](docs/entregable_final.pdf) para la especificación completa, diagramas de arquitectura y gramática, detalles de implementación y demostraciones funcionales ejecutadas.
