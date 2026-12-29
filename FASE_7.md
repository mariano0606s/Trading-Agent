# Fase 7 · Consolidación en simulación interna

El punto de partida es main en 0f411da. La [auditoría de las seis fases](https://github.com/mariano0606s/Trading-Agent/blob/5c95f889b681f4c6d9086479a3f2fc9f4a7b65bf/auditoria/INFORME.md) conserva los casos originales. Las pruebas de esta rama verifican el comportamiento corregido con la nueva interfaz PAPER-2.

| Hito | Estado y evidencia | Criterio de avance |
|---|---|---|
| 7.1 · Continuidad | Implementado en dec6c86 y ampliado en 894150f. R01–R03 en test_continuity.py, test_reconcile.py y test_paper_decision.py. | Mantener HALTED, detenerse ante órdenes ajenas y recuperar una sola vez dos acciones y el remanente de tres. |
| 7.2 · Decisión | Implementado en 894150f. R10, R13, R15, R17, R20 y R21 en test_paper_decision.py y test_intel_feed.py. | Rechazar entradas sin ciclo, elegibilidad o agenda, fuera de horario, en conflicto o con marcas caducadas. Vincular reserva y orden al mismo ciclo. |
| 7.3 · Compromisos | Pendiente. Se adelantó la caducidad de reservas sin envío. | Reproducir R04, R05, R09 y R18. Verificar comisiones tardías, seis símbolos con parciales, préstamos, dividendos, liquidación y dos escritores. |
| 7.4 · Investigación | Pendiente | Impedir la reutilización de 39 sesiones finales en R11. Probar en R12 que el cierre futuro no altera la entrada. Contrastar resultados con un cálculo independiente. |
| 7.5 · Integración | Pendiente | Automatizar los casos R y T, repetir en Cloud, ensayar recuperación en equipo limpio y medir cargas de 50, 100 y 500 activos. Acordar objetivos de recuperación. |
| 7.6 · Preparación externa | Pendiente de datos y decisiones del responsable | Documentar licencias, cobertura, permisos, costos, evaluación de modelos e incidentes. Cualquier conexión externa requiere otra autorización. |

## Reproducción local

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
