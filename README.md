# Trading Agent · Fase 1

Escáner histórico de acciones estadounidenses al cierre de una sesión XNYS. Trabaja con archivos locales, sin credenciales. No genera órdenes ni simula rentabilidad.

## Ejecución en Windows

Desde esta carpeta, con Python 3.12 y PowerShell, ejecutar las dos primeras líneas una sola vez. Si ya existe el entorno .venv preparado, comenzar en la tercera.

~~~powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe pipeline.py --demo
~~~

En Linux se puede crear el entorno con python3.12 -m venv .venv y usar .venv/bin/python. Tras instalar las dependencias, el análisis funciona sin red. Las rutas predeterminadas de datos son relativas a la carpeta de ejecución.

La demostración crea data/demo/synthetic.csv. Incluye 60 instrumentos ficticios en 21 sesiones, con corte el 11 de marzo de 2024 a las 16:10 de Nueva York. Los casos se diseñaron para probar las reglas. Los diez candidatos carecen de significado financiero.

## Histórico externo

Preparar una instantánea completa en un archivo CSV UTF-8 con encabezado y coma como separador, o un Parquet con los mismos campos. Cada ejecución analiza un archivo. Para añadir sesiones o corregir datos, importar una nueva versión completa. El identificador por contenido permite recuperar la anterior.

~~~powershell
.\.venv\Scripts\python.exe pipeline.py --input data/historico.parquet --source proveedor-version --cutoff 2024-03-11T16:10:00-04:00
~~~

Usar --synthetic para datos de prueba externos. Para separar experimentos se admiten --root y --config. No guardar credenciales en la fuente. El usuario del archivo debe verificar su procedencia, cobertura histórica y derechos de uso.

### Contrato de entrada

Una fila por activo y sesión. La primera fila de datos tiene número 1. La demostración sirve como plantilla.

| Columnas | Convención |
|---|---|
| asset_id, symbol | Identificador estable y ticker vigente ese día. Mantener los identificadores como texto. |
| session, status | Fecha de sesión AAAA-MM-DD y estado active, suspended o delisted. |
| open, high, low, close, volume | Precios negociables sin ajustar en USD y volumen en acciones enteras. |
| bid, ask, market_cap | Cotización al cierre y capitalización en USD disponibles en esa fecha. |
| split, dividend, adjusted_close | Acciones nuevas por antigua (1 sin evento), dividendo por acción posterior al split (0 sin evento) y cierre ajustado retrospectivamente. |
| event_at, published_at, received_at, available_at | Cierre oficial, publicación, recepción original y disponibilidad efectiva. ISO 8601 con zona, en orden cronológico. |

El proveedor debe entregar los metadatos vigentes en cada fecha, incluidas bajas y cambios de ticker. La hora de disponibilidad debe cubrir todos los campos empleados. No se infieren activos ausentes del archivo ni se rellenan cotizaciones faltantes. Los archivos sin columnas obligatorias se rechazan completos. Los valores inválidos se aíslan por fila.

El validador compara el cierre ajustado anterior con (cierre anterior / split − dividendo) × factor de ajuste actual, con tolerancia relativa de 0,05 % o absoluta de USD 0,01. Otras convenciones requieren conversión previa. El escáner calcula el volumen monetario aproximado como cierre por volumen de cada una de las 20 sesiones previas. El spread relativo es (ask − bid) / punto medio. Los umbrales inclusivos y la antigüedad máxima de la barra de corte se editan en config.toml. Los 60 minutos son una propuesta para este prototipo diario.

### Cómo revisar una ejecución

1. Abrir el report.json indicado por la consola. El manifiesto identifica el archivo, la fuente, los parámetros, el código y las horas UTC y de Lima. En decisions se muestran las métricas y motivos por activo. Un descarte puede tener varios motivos.
2. Buscar los números de rows en normalized.parquet y los de rejected_rows en quarantine.json. Los datos posteriores al corte quedan excluidos y se registran con el motivo future. Un símbolo conocido únicamente en el futuro no aparece en las decisiones.
3. Consultar la misma fila en data/original/<input_sha256>.csv o .parquet. El recolector evita sobrescribir un original y detecta modificaciones al reimportar. Mantener copias de seguridad del directorio.
4. Revisar las tablas imports y runs de data/audit.sqlite. Las repeticiones idénticas comparten registro. Usar un único proceso escritor por carpeta. Las correcciones producen un nuevo identificador y otra carpeta en data/runs.

## Verificación y límites

| Hito | Evidencia automatizada |
|---|---|
| 1 | test_market.py verifica T27, feriados, cierre anticipado y horarios. |
| 2 | test_collector.py verifica CSV, Parquet, reimportación y detección de cambios. |
| 3 | test_validator.py verifica T09, T24, ajustes, duplicados y antigüedad. |
| 4 | test_scanner.py comprueba umbrales, disponibilidad, cambio de símbolo y bajas. |
| 5 | test_pipeline.py compara informes, formatos, trazabilidad, persistencia y el caso de cero candidatos. |

Resultado local en Python 3.12 con 23 pruebas aprobadas. De 1.260 filas sintéticas, 1.250 se normalizaron y 10 quedaron en cuarentena. De 60 símbolos, 10 pasaron y 50 quedaron descartados. La fase 1 también pasó las 23 pruebas en Cloud. Queda pendiente la comparación con históricos reales. Esta entrega procesa instantáneas diarias. No incluye alimentación intradía, conexión con bróker ni el laboratorio de estrategias.

## Fase 2

Consultar el [laboratorio diario](LABORATORIO.md) para ejecutar y auditar los ensayos de los agentes 06, 13 y 14.

## Fase 3

Consultar [Estrategias intradía](ESTRATEGIAS.md) para comparar las seis variantes con y sin clasificación de mercado.

## Fase 4

Consultar [Capital y riesgo](CAPITAL.md) para reproducir los escenarios conjuntos de los agentes 09 y 10.

## Fase 5

Consultar [Operación simulada](OPERACION_SIMULADA.md) para probar ejecución, conciliación, supervisión y restauración sin credenciales.

## Fase 6

Consultar [Inteligencia financiera](INTELIGENCIA.md) para reproducir la comparación del calendario, las noticias y el modelo local.

## Fase 7

Consultar [Consolidación y pruebas de regresión](FASE_7.md) para el contrato PAPER-2, la restauración con diario y los hitos pendientes.

## Fase 7.1

Consultar [Correcciones y evidencia de los cinco hitos](FASE_7_1.md) para reproducir la verificación de A02, A07, A04, A05 y A11.
