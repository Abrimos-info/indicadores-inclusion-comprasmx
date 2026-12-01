# Indicadores de inclusión en ComprasMX · libro de cierre y código del cruce OSSE

Fundación Novagob México, convocatoria CAIS-C3 del Fondo Nacional AC4ALL de Transparencia Mexicana. Análisis e ingeniería de datos: Abrimos.info (Anticoding S.C.). Entrega del 26 de noviembre de 2026.

## Contenido

| Archivo | Qué contiene |
|---|---|
| `Informe_final_CAIS-C3_v9.docx` | Informe final de Fundación Novagob México para la convocatoria CAIS-C3 |
| `Reporte_hallazgos_AC4ALL_v6.docx` | Reporte de hallazgos de Fundación Novagob México |
| `Matriz_indicadores_AC4ALL_40_indicadores_v6.xlsx` | Matriz de 40 indicadores con fórmula, fuente, valores 2025 y 2026, cobertura y calidad del dato. Su hoja `Leeme` explica cada hoja y la hoja `Fuentes` enlaza las fuentes públicas |
| `Cierre_AC4ALL_NovaGob.xlsx.zip` | Libro de cierre del 18 de octubre de 2026. Va comprimido para que el navegador no lo convierta a otro formato. Su hoja `Leeme` explica cada hoja. Versión pública: sin el sexo inferido de cada persona física (ver "Datos personales") |
| `09b_osse.py` | Código del cruce de proveedores con el catálogo de organismos del sector social de la economía (OSSE) |
| `catalogo_osse_2026-10-16/` | Catálogo OSSE de Fundación Novagob México con el que se hizo el cruce: `base_osse.csv` (34,323 registros), `reglas_razon_social.csv` (22 reglas por razón social), `tipologia_osse.csv` (22 tipos) y su diccionario |
| `base_consolidada.csv.zip` | Base de contratos que leen los scripts. Trae las mismas filas y columnas que la hoja `Base` del libro, en CSV UTF-8, sin la columna `primera_fila_procedimiento` |
| `genero_publico.py` | Código que calcula el sexo inferido por nombre de pila de las personas físicas y los indicadores G-01 y G-02 |
| `nombres_mx_ampliado.csv` | Diccionario de 1,087 nombres de pila mexicanos que usa el método ampliado (G-02): sexo asignado (`female`, `male` o `ambiguous`), confianza, si se revisó a mano y notas |

## El libro de cierre

- **Base:** una fila por registro del corte de datos abiertos de ComprasMX del 12 de octubre de 2026, 211,783 en total. Para los indicadores se filtra `en_universo = VERDADERO`: contratos en pesos, una vez cada código de contrato (127,767 en 2025 y 82,649 en 2026).
- **Consulta por procedimiento:** las columnas con prefijo `n2_` son el resultado de consultar en ComprasMX los 152,648 procedimientos del corte (respondieron 152,647). De ahí salen la reserva a MiPyMEs, el criterio de evaluación y la entidad de ejecución. Se repiten en cada contrato del procedimiento. Para contar procedimientos se usa `primera_fila_procedimiento = VERDADERO`.
- **Otras columnas:** lectura documental y reconocimiento óptico de caracteres de la muestra de 60 procedimientos (`n3_`) y cruce OSSE (`osse_`). La hoja `Diccionario` describe cada columna.
- **Indicadores:** la hoja `Resumen` calcula los indicadores centrales con fórmulas sobre `Base`, y su columna `Control` los compara con los valores publicados. Las demás hojas traen las tablas de cada indicador y los controles de calidad.

## Cómo reproducir el cruce OSSE

Requiere Python 3 con `pandas`. Descomprimir `base_consolidada.csv.zip` en la misma carpeta y correr:

```
python 09b_osse.py --osse catalogo_osse_2026-10-16 --base base_consolidada.csv --salida-base . --salida .
```

Escribe tres archivos: `osse_por_proveedor.csv` (clasificación de cada proveedor), `osse_nivel1.csv` (OSSE-01 por año y categoría) y `osse_pareos_revision.csv` (los 103 proveedores identificados como OSSE o posible OSSE). Reproduce los 103 proveedores y los valores de OSSE-01 del informe. Para sumar un padrón nuevo basta con agregar filas a `base_osse.csv` con las mismas columnas.

## Cómo recalcular el sexo inferido

Requiere Python 3 con `pandas` y `gender-guesser` (`pip install pandas gender-guesser`). Con `base_consolidada.csv` descomprimido en la misma carpeta:

```
python genero_publico.py --base base_consolidada.csv --diccionario nombres_mx_ampliado.csv --salida .
```

Escribe `genero_nivel1.csv` (G-01, método de agosto) y `genero_nivel1_ampliado.csv` (G-02, método ampliado), con el mismo esquema que las hojas `Genero_agosto` y `Genero_ampliado` del libro. Con este diccionario reproduce los valores de la matriz y del informe: G-01 en 38.27% (2025) y 39.02% (2026), G-02 en 41.28% y 42.80%. La opción `--por-persona` escribe además la clasificación de cada RFC, que es el dato que no se publica.

## Cambios posteriores al 18 de octubre de 2026

- **Acierto del cruce OSSE (C-05).** En el libro, la hoja `OSSE_pareos` tiene la columna `revision` vacía. La revisión se hizo el 17 de noviembre de 2026: de los 103 proveedores, 48 resultaron correctos, 2 incorrectos y 53 sin determinar. El valor está en la matriz de indicadores.
- **Catálogo OSSE.** La versión del 19 de noviembre de 2026 (69,009 registros) agrega sociedades rurales del Registro Agrario Nacional. Las cifras del informe usan la del 16 de octubre, que es la que va en esta carpeta.
- **Sexo inferido, método ampliado (G-02).** Después de revisar los nombres que el diccionario dejaba como indeterminados, G-02 queda en 41.28% en 2025 y 42.80% en 2026, que son los valores de la matriz y del informe. El libro conserva los anteriores a esa revisión (41.25% y 42.75%). Sigue siendo un indicador provisional.
- **C-12** se retiró de la matriz porque valía 100% por construcción.
- **Versión pública sin sexo por persona (1 de diciembre de 2026).** A pedido de Transparencia Mexicana, el libro y la base ya no traen las columnas `genero_inferido` y `genero_ampliado`. En el libro, G-01 pasó de la tabla de fórmulas de `Resumen` a "Calculados aparte", con enlace a `Genero_agosto`, y la tabla dinámica ya no filtra por género. El resto del libro no cambia. Se reescribió el historial del repositorio para que las versiones anteriores de esos dos archivos no queden en él.

## Lo que no incluye

El código de consulta a ComprasMX no forma parte de esta entrega. De esa consulta, el libro trae los tres campos que alimentan los indicadores de Nivel 2 (columnas `n2_`), no la respuesta completa. El informe técnico describe la consulta: qué campos se obtuvieron, sobre qué universo y con qué cobertura.

## Datos personales

La hoja `Base` trae el nombre y el Registro Federal de Contribuyentes (RFC) de las personas físicas proveedoras, tal como los publican los datos abiertos de ComprasMX. El RFC de una persona física contiene su fecha de nacimiento.

El sexo inferido a partir del nombre es una estimación válida solo para indicadores agregados. No sirve para caracterizar a una persona en lo individual. Por eso ni el libro ni la base traen el sexo inferido de cada persona: se publican los agregados (hojas `Genero_agosto`, `Genero_ampliado` y `Genero_validacion`), el código y el diccionario, para que el cálculo se pueda reproducir.
