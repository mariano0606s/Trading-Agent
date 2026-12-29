# Fase 6 · Inteligencia financiera

El agente 04 compara el efecto de las noticias y de un clasificador de texto sobre las seis variantes de la fase 3. Trabaja con documentos locales. Su salida es contexto para investigación. No tiene credenciales, herramientas de negociación ni autoridad sobre órdenes.

## Repetir la comparación

En PowerShell, desde la raíz con el entorno del [README](README.md), ejecutar lo siguiente.

~~~powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe intelligence.py --demo
.\.venv\Scripts\python.exe intelligence.py --demo --account BORROW_SIM
~~~

CASH es el perfil predeterminado. Cada ejecución compara tres configuraciones con los mismos precios, reglas, costos, régimen y estado de préstamo. No se suman las ganancias individuales como rentabilidad de cartera.

| Configuración | Restricciones acumuladas |
|---|---|
| calendar | Motor cuantitativo con el calendario obligatorio y los vetos originales del panel. |
| news | Se añaden exclusiones por resultados, perspectivas, política monetaria, inflación, empleo y cifras contradictorias. |
| model | También se excluyen riesgo textual, información incierta y respuestas ausentes, tardías o no verificables. |

En la muestra de 728 velas y 13 registros documentales (incluida la cobertura de calendario), las tres configuraciones bloquean respectivamente 10, 28 y 45 velas de entrada. El total de operaciones de las variantes independientes es 10, 8 y 7 para CASH y 20, 17 y 12 para BORROW_SIM. La diferencia neta de cada paso se calcula contra el paso inmediatamente anterior. El modelo no mejora el resultado neto de ninguna variante en esta prueba. Las series y documentos ficticios se diseñaron para probar el funcionamiento. No se ha medido una ventaja estadística con históricos reales.

## Fuentes e instante de decisión

La entrada de --input es un paquete JSON UTF-8 con synthetic (booleano), rows (panel de [estrategias](ESTRATEGIAS.md)), documents (lista) y opcionalmente responses (mapa). Utilizar el archivo de data/intelligence/original generado por la demostración como plantilla. Cada paquete se conserva localmente, incluidos los rechazados. Usar únicamente material autorizado y sin secretos.

| Campo de documento | Uso |
|---|---|
| id, revision | Identificador estable y entero positivo. Versiones distintas deben tener disponibilidad creciente. |
| source, kind | SEC admite 10-K y 10-Q. ISSUER admite earnings, guidance, call y calendar. FED admite policy y calendar. BLS admite inflation, jobs y calendar. WIRE admite news y sector. AGENDA admite coverage. |
| symbol | Símbolo del panel o * para una referencia global. El archivo debe mapear las noticias sectoriales al símbolo afectado. |
| event_at, published, received, available, expires | Instantes ISO 8601 con zona horaria. Solo una cita de calendario puede anticipar un evento futuro. |
| text, numbers | Texto de hasta 100.000 caracteres y métricas estructuradas para contraste. Usar {} si faltan métricas. |

Solo se usa la última versión disponible antes del vencimiento. La revisión caducada nunca reactiva la anterior. La cobertura AGENDA debe estar vigente en cada consulta. Un hueco de cobertura bloquea entradas. La ventana experimental abarca 30 minutos antes y después del evento, inclusive. La vigencia del registro de calendario debe cubrir esa ventana. El panel conserva sus restricciones originales. En la apertura se comprueba el calendario con información disponible entonces, sin adelantar el contexto del cierre.

## Hechos e inferencias

El extractor reconoce líneas de etiqueta, dos puntos o signo igual, decimal y unidad. Por ejemplo, una línea «EPS: 1.25 USD/share» se cruza con el registro siguiente en numbers.

~~~json
{"eps":{"value":"1.25","unit":"USD/share"}}
~~~

Se admiten revenue en USD, eps y guidance_eps en USD/share, inflation, policy_rate y change en %, y jobs en persons. Las cifras estructuradas se expresan como texto decimal sin separador de miles. Cada hecho conserva la línea de respaldo, fuente, revisión, fechas y huella del documento. Una métrica textual reconocida sin respaldo estructurado figura como desconocida. El extractor no interpreta tablas arbitrarias ni autentica el origen de un archivo.

El clasificador local Naive Bayes usa un corpus fijo y pequeño de frases de prueba en español e inglés. Las etiquetas son risk, routine y unknown. No representan probabilidades de rentabilidad. Se simula un segundo de latencia. El modelo clasifica una vez por documento y reutiliza el resultado. No está entrenado ni calibrado sobre noticias reales.

Para reproducir respuestas externas ya obtenidas, incluir responses. Cada clave es el digest de la referencia de intel_facts.source_ref. El objeto asociado lleva received y payload. El payload incluye exactamente ref, facts y unknown de intel_facts.extract, además de model, generated e inference. La recepción no puede preceder a la generación y esta no puede preceder a la disponibilidad documental. Las claves adicionales, los hechos sin respaldo y las instrucciones de operación se rechazan. La validación de formato y cifras no prueba la exactitud semántica de una inferencia. No se hacen llamadas a proveedores externos.

## Auditoría y pruebas

En data/intelligence/reports cada ejecución reproducible guarda report.json con el manifiesto, métricas e incrementos. context.json contiene las referencias y motivos de exclusión por vela. Los 18 historiales registran decisiones y operaciones. trials.sqlite registra cada intento, su estado y la huella del informe. Los archivos de datos quedan fuera de Git.

| Hito | Comprobación |
|---|---|
| 1 | test_intel_feed.py verifica fuentes, fechas, agenda, versiones y claves duplicadas. |
| 2 | test_intel_facts.py verifica evidencia, contradicciones y T21. |
| 3 | test_market_intelligence.py verifica etiquetas, latencia, caché y respuestas externas. |
| 4 | test_intel_experiment.py verifica las seis variantes, las tres configuraciones y el bloqueo sin cobertura. |
| 5 | test_intelligence.py verifica repetición desde originales, hashes, registro de fallos y cero cortos en Cash. |

La comparación es exploratoria. Antes de evaluar un uso operativo faltan datos reales con historial de revisiones y licencias, validación de las etiquetas, costo y latencia observados, pruebas fuera de muestra y revisión de las ventanas de exclusión.
