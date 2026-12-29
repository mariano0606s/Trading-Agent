# Fase 7 · Consolidación en simulación interna

El punto de partida es main en 0f411da. La [auditoría de las seis fases](https://github.com/mariano0606s/Trading-Agent/blob/5c95f889b681f4c6d9086479a3f2fc9f4a7b65bf/auditoria/INFORME.md) conserva los casos originales. Las pruebas de esta rama verifican el comportamiento corregido con la nueva interfaz PAPER-2.

| Hito | Estado y evidencia | Criterio de avance |
|---|---|---|
| 7.1 · Continuidad | Implementado en dec6c86 y ampliado en 894150f. R01–R03 en test_continuity.py, test_reconcile.py y test_paper_decision.py. | Mantener HALTED, detenerse ante órdenes ajenas y recuperar una sola vez dos acciones y el remanente de tres. |
| 7.2 · Decisión | Implementado en 894150f. R10, R13, R15, R17, R20 y R21 en test_paper_decision.py y test_intel_feed.py. | Rechazar entradas sin ciclo, elegibilidad o agenda, fuera de horario, en conflicto o con marcas caducadas. Vincular reserva y orden al mismo ciclo. |
| 7.3 · Compromisos | Verificado localmente en 96b0c2c, test_commitments.py. | Reproducir R04, R05, R09 y R18. Verificar comisiones tardías, seis símbolos con parciales, préstamos, dividendos, liquidación y dos escritores. |
| 7.4 · Investigación | Verificado localmente en 5634e0b, test_integrity.py. | Impedir la reutilización de 39 sesiones finales en R11. Probar en R12 que el cierre futuro no altera la entrada. Contrastar resultados con un cálculo independiente. |
| 7.5 · Integración | Implementación local en aad9b04. Falta Cloud y una segunda máquina. | Automatizar los casos R y T, repetir en Cloud, ensayar recuperación en equipo limpio y medir cargas de 50, 100 y 500 activos. Acordar objetivos de recuperación. |
| 7.6 · Preparación externa | Informe sintético en f37b222. Faltan datos autorizados y decisiones del responsable. | Documentar licencias, cobertura, permisos, costos, evaluación de modelos e incidentes. Cualquier conexión externa requiere otra autorización. |

## Verificación de los hitos 7.3 a 7.6

La extracción limpia de Git en f37b222 pasó 201 pruebas en 24,23 s con el Python local. La matriz relacionó 21 escenarios R y 29 controles T con pruebas aprobadas. T29 queda excluido porque no existe autorización real ni un adaptador para ejercerla. La matriz mide ejecución de casos, sin certificar cobertura completa de cada requisito. Diez restauraciones conservaron la parada, las ejecuciones y las comisiones del ensayo, con mediana de 68,6 ms y máximo de 77,4 ms.

~~~powershell
.\.venv\Scripts\python.exe quality.py
.\.venv\Scripts\python.exe measure_recovery.py
.\.venv\Scripts\python.exe load_scan.py --batches 100
.\.venv\Scripts\python.exe readiness.py
~~~

En Linux usar el intérprete del entorno con las dependencias de requirements.txt. quality.py produce data/quality/suite.xml y data/quality/matrix.json con las huellas del código. readiness.py escribe data/readiness/review.json. Una prueba faltante o fallida hace que quality.py termine con error. Los informes generados permanecen fuera de Git.

### 7.3 · Compromisos y liquidación

La cuenta resta el gasto estimado de entrada del efectivo libre y el patrimonio hasta que el mercado confirma la comisión. El saldo liquidado solo refleja cargos efectivos. Al ejecutar parcialmente se devenga el fijo una vez y la parte variable sobre las acciones ejecutadas. El remanente conserva su propia reserva. Las correcciones sustituyen el cargo previo. Las salidas siguen contabilizando sus comisiones al recibirlas, sin una estimación previa de tarifa de salida.

Los límites cuentan símbolos únicos y suman las exposiciones. En el simulador intradía se registra cada observación de préstamo y se cobra un mínimo de un día a la tarifa válida más alta observada durante la posición. Es un supuesto conservador sintético. El evento dividend del mercado local se aplica una vez por identificador a la cantidad con signo en el momento del evento. El ensayo supone que corte y pago coinciden. Falta separar las fechas de registro y pago para datos de proveedor.

### 7.4 · Laboratorio diario

El protocolo 2 exige fondos para la entrada y ambas comisiones conocidas. El cierre solo interviene en la salida. El verificador calcula de nuevo los importes en decimal sobre los precios originales. El registro SQLite protege cada par activo y sesión del tramo final incluso si se cambia el umbral o se acorta el archivo. Una reproducción idéntica conserva su clave. Los manifiestos anteriores permiten recuperar las fechas cuando constan en la base.

Conservar lab.sqlite y el archivo original juntos entre ensayos. La protección se limita al registro compartido. No es un control de permisos del sistema operativo. Quedan pendientes separar credenciales de investigación y validación y contrastar los motores diario e intradía sobre históricos autorizados.

### 7.5 · Rendimiento y supervisión

Medición local del validador y escáner tras calentamiento, con 21 sesiones por activo. Cada fila refleja una ráfaga de 100 lotes con un trabajador. Los tiempos de servicio excluyen la cola. Se midió el pico de asignaciones de Python en un lote adicional. No incluye toda la memoria nativa ni mide el ciclo completo de órdenes.

| Activos | Servicio p50 / p95 / p99 (ms) | Cola p50 / p95 / p99 (ms) | CPU total (s) | Pico Python (MB) |
|---|---|---|---|---|
| 50 | 17,39 / 27,84 / 54,10 | 919 / 1847 / 1930 | 1,92 | 1,23 |
| 100 | 36,48 / 61,11 / 79,72 | 1964 / 3787 / 3969 | 4,06 | 2,53 |
| 500 | 206,81 / 273,74 / 288,18 | 10517 / 19463 / 20472 | 20,73 | 12,78 |

La espera de la ráfaga de 500 activos supera los cinco segundos de vigencia de una cotización. Mantener la supervisión fuera de esa cola. Tras el primer Supervisor.heartbeat, un intervalo superior a cinco segundos bloquea entradas. Supervisor.check o el siguiente latido registra la alerta y activa la pausa. Hace falta un proceso que invoque estos métodos. No se instaló un servicio autónomo.

### 7.6 · Procedimiento y límites

1. El operador de simulación consulta el libro vigente con python paper_status.py RUTA_DEL_LIBRO. El informe de solo lectura muestra el último control, posiciones, reservas, órdenes y alertas. Un libro antiguo puede reflejar un estado desactualizado.
2. Ante pérdida del latido, el operador pausa nuevas entradas y verifica la fuente. Ante discrepancias de cuenta, activa la parada y conserva el mercado, el diario y la copia. No se reenvían órdenes desconocidas.
3. El responsable de validación contrasta extracto, cargos, reservas, ejecuciones y estado de recuperación. Ante diferencias mantiene el bloqueo y escala al responsable del sistema. Solo tras conciliación y revisión explícita puede el operador reanudar la simulación con motivo registrado.
4. El responsable de producto debe definir permisos efectivos, responsables nominales, presupuesto, límites de recuperación y licencias antes de evaluar conexiones. Los roles son propuestos y siguen sin aplicarse mediante cuentas diferenciadas.

El contraste recalcula precios y costos de las operaciones registradas por cada variante en tres escenarios y dos perfiles. Usa las salidas y planes registrados, sin reconstruir de forma independiente la selección de señales. En CASH los cortos no están permitidos. Las demás combinaciones tienen evidencia insuficiente. El CSV del archivo local coincide con la demostración sintética. Faltan históricos autorizados, cobertura de préstamos, eventos etiquetados, costos y latencias observadas, revisión independiente y autorización humana. Ninguna herramienta de esta fase habilita órdenes externas.

## Reproducción local de 7.1 y 7.2

Desde la raíz con el entorno de Python del proyecto, ejecutar en PowerShell lo siguiente.

~~~powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe measure_recovery.py
.\.venv\Scripts\python.exe paper.py --demo --account CASH
.\.venv\Scripts\python.exe paper.py --demo --account BORROW_SIM
~~~

La corrida local de 894150f aprobó 174 pruebas. Ambos recorridos finalizaron conciliados. En diez ensayos sintéticos, la restauración incluida la primera conciliación tardó una mediana de 53,2 ms y un máximo de 55,7 ms. Coincidieron las ejecuciones y comisiones del caso y se mantuvo la parada. La medición excluye detección del incidente, arranque del equipo y revisión humana.

## A01 · Continuidad y recuperación

El libro y el diario SQLite adyacente al mercado se actualizan en una transacción con bases adjuntas, modo DELETE y sincronización FULL. Cada registro contiene el estado del libro, los eventos y las intenciones nuevas. El respaldo conserva la identidad y la secuencia. La restauración exige el diario vigente, reproduce los registros posteriores, invalida las escrituras del libro anterior y concilia el extracto. El operador debe revisar la cuenta y llamar a Supervisor.resume con motivo explícito. Si faltan evidencias o hay una discrepancia no resuelta, la cuenta permanece bloqueada o la restauración falla.

Los ensayos inyectan errores antes y después de cada escritura de la parada y entre aceptación y confirmación local. Una parada que no llegó a confirmarse debe reintentarse. El diario comparte equipo con el libro. Perder o revertir todas las bases simultáneamente queda fuera de la garantía. Falta ensayar cortes físicos y establecer retención para el crecimiento del diario. Los libros PAPER antiguos carecen de diario y se rechazan. Conservarlos para revisión y usar bases nuevas para estos ensayos.

## A02 · Contrato de entrada

El productor entrega en una sola llamada a Executor.seal_cycle todas las señales del corte, filas diarias y documentos. El ejecutor verifica la sesión regular XNYS, valida la historia y aplica el escáner al cierre anterior. Resuelve conflictos por símbolo, conserva la identidad de instrumento, el perfil, la política y los motivos. Un ciclo posterior sustituye al anterior. El productor sigue siendo responsable de entregar el conjunto completo de intenciones y las novedades disponibles. El motor no puede detectar una señal omitida en origen.

Executor.prepare y Executor.submit verifican la decisión y los límites de riesgo. El último control se repite al despachar. Las novedades recibidas entre pasos se incorporan mediante Executor.update_context. Una actualización inválida invalida el ciclo. La agenda es obligatoria y las noticias o inferencias solo pueden vetar. Un latido de Supervisor.check detecta marcas vencidas tras cinco segundos y conserva las salidas de protección. El proceso que opera el simulador debe invocar ese latido.

La matriz prueba las seis variantes con señales sintéticas en ambos perfiles. CASH rechaza los tres cortos. El ejercicio verifica permisos y trazabilidad, sin evaluar rentabilidad ni certificar datos de proveedores.
