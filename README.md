# Umbral

Control de calidad para entregas CSV. Define un contrato de datos, audita cada lote y compara sus hallazgos contra la entrega anterior. Genera JSON para automatización y un informe HTML interactivo que se puede abrir sin conexión.

**[Explorar el informe de ejemplo](https://peraless.github.io/umbral/)**

![Informe de recepción de inventario con comparación entre entregas](assets/preview.png)

## Caso de ejemplo

Dos entregas sintéticas contienen 180 registros de inventario cada una. La primera tiene 24 hallazgos y la segunda 14. El descenso neto de diez oculta **tres errores nuevos**. Abre **Corregidos** y **Nuevos** en el informe para identificar los folios. Filtra por regla o busca un folio para inspeccionar la entrega actual.

## Reproducir el informe

Desde el repositorio, con Python 3.10 o superior. El motor y el generador de informes usan la biblioteca estándar.

```sh
python -m umbral scan examples/entrega-1.csv --contract examples/contract.json --json reports/primera.json
python -m umbral scan examples/entrega-2.csv --contract examples/contract.json --baseline reports/primera.json --json reports/segunda.json --html reports/informe.html
python -m umbral diff reports/primera.json reports/segunda.json
```

Abre `reports/informe.html` en tu navegador. La comparación devuelve 13 hallazgos resueltos, 3 nuevos y 11 persistentes. Puedes instalar el comando `umbral` con `python -m pip install .`.

## Escribir un contrato

El archivo [examples/contract.json](examples/contract.json) define la clave del registro y las columnas esperadas. La clave es obligatoria y única. Es posible agregar columnas al CSV sin modificar el contrato. Los encabezados requeridos deben existir y ser únicos.

| Regla | Comportamiento |
| --- | --- |
| `type` | Texto, entero, decimal de punto fijo o fecha de calendario ISO `YYYY-MM-DD` |
| `required` | Marca campos vacíos después de quitar espacios en los extremos |
| `min`, `max` | Límites numéricos inclusivos, comparados con aritmética decimal |
| `choices` | Catálogo de textos permitidos con coincidencia exacta |

Se acepta UTF-8 con o sin BOM. Usa `--delimiter ";"` para entregas separadas por punto y coma. El número de registro empieza en uno después del encabezado e identifica registros CSV lógicos, incluso cuando un campo citado abarca varias líneas.

## Integración con un pipeline

```sh
python -m umbral scan entrega.csv --contract examples/contract.json --strict --json reports/auditoria.json
```

| Salida | Significado |
| --- | --- |
| 0 | Lectura completa. En modo normal los hallazgos quedan registrados |
| 1 | Lectura completa con hallazgos en modo estricto |
| 2 | Error de argumentos, archivo, estructura o contrato |

## Decisiones de diseño

- El lector procesa las filas en una pasada. Conserva las claves únicas y la lista de hallazgos en memoria. Los lotes con muchos errores producen informes HTML grandes.
- La comparación usa un multiconjunto de tuplas `(clave, columna, regla)`. Reordenar filas conserva la identidad del hallazgo. Con claves vacías o repetidas, las coincidencias se agrupan por frecuencia. Un valor que cambia pero sigue violando la misma regla cuenta como persistente.
- El HTML incorpora sus estilos y filtros. Los informes sólo incluyen la clave, columna, regla y número de registro de cada hallazgo. El nombre del archivo, el contrato y los folios pueden ser sensibles.
- Las salidas se preparan en un archivo temporal y se reemplazan individualmente al terminar la escritura.

## Pruebas

```sh
python -m unittest discover -s tests -v
```

La suite verifica errores de datos y estructura, fechas, comparación entre lotes, escape del HTML, códigos de salida y protección de archivos de entrada.
