# Auditoría de cierre de la fase 7

**Dictamen de cierre parcial.** Siete hallazgos cumplen el criterio original en simulación interna. A02 sigue abierto con prioridad crítica. A04, A05, A07 y A11 tienen correcciones parciales. Mantener deshabilitadas las conexiones externas y la operación real.

Se contrastó la [auditoría original](https://github.com/mariano0606s/Trading-Agent/blob/5c95f889b681f4c6d9086479a3f2fc9f4a7b65bf/auditoria/INFORME.md) sobre 0f411da con [el código integrado en main](https://github.com/mariano0606s/Trading-Agent/commit/d0c53897f8850efeee0b0680dd43bff37de43438). El avance directo de main conserva el mismo commit validado en Cloud. Este informe y sus ensayos viven en una rama independiente. No introducen correcciones en el motor.

## Evidencia y límites

La repetición local tras integrar aprobó 201 pruebas en 18,88 s. La matriz registró 21 escenarios R y 29 controles T aprobados. T29 queda excluido por ausencia de autorización y adaptador real. Las diez recuperaciones conservaron la parada, las ejecuciones y las comisiones, con mediana de 62,4 ms y máximo de 75,3 ms. readiness.py mantuvo las autorizaciones deshabilitadas. Los tiempos son observaciones locales, sin objetivo acordado.

La suite previa también pasó en Cloud sobre el mismo SHA. Los [ensayos adicionales](contraste.py) se ejecutaron localmente con bases temporales y datos sintéticos. Sus [resultados](resultados.json) se registran por separado de la suite. Una prueba de regresión acredita su escenario concreto. Los cinco hallazgos pendientes surgieron al variar la secuencia de eventos, los datos o el punto de entrada. Las conclusiones se limitan a los doce hallazgos y al simulador.

## Contraste de los doce hallazgos

| ID | Estado | Corrección comprobada y alcance |
|---|---|---|
| A01 · Pérdida de parada | Cerrado | R01. [Diario](../continuity.py) y [revisión explícita](../paper_supervisor.py). Dos restauraciones de la misma copia anterior a la parada devolvieron HALTED. Se rechazan secuencias incompletas o ajenas. La pérdida simultánea de libro y diario queda fuera del ensayo. |
| A02 · Decisión incompleta | **Abierto crítico** | R15, R17 y R20. [Decisión](../paper_decision.py) y [ejecutor](../paper_execution.py) bloquean falta de agenda, mercado cerrado y conflicto conjunto. Los ensayos conflict y reopened demuestran que todavía puede enviarse una de las intenciones. |
| A03 · Operaciones posteriores a la copia | Cerrado | R02–03. [Restauración y conciliación](../test_continuity.py). El ensayo recovery reprodujo dos veces una sola orden con dos acciones ejecutadas y tres reservadas. La [orden ajena](../test_reconcile.py) conserva el bloqueo. |
| A04 · Gastos pendientes | Parcial | R04, R19. [Conciliación](../reconcile.py) y [libro](../ledger.py) mantienen la provisión tras un llenado único, reemplazan cargos corregidos y protegen el mínimo de liquidez. El ensayo commissions detecta una liberación prematura entre dos ejecuciones. |
| A05 · Reutilización de datos finales | Parcial | R11. [Registro por activo y sesión](../protocol.py) bloquea las 39 sesiones superpuestas y admite repeticiones idénticas por la ruta del laboratorio. La [función de investigación](../research.py) todavía acepta 40 sesiones finales bajo el manifiesto previo. |
| A06 · Información futura | Cerrado | R12. [Simulación diaria](../research.py) exige fondos para la entrada y ambas comisiones. Cambiar el cierre de 150 a 151 mantiene la compra y altera solo el resultado. [Prueba de cálculo separado](../test_integrity.py). |
| A07 · Cita que desaparece | Parcial | R13. [Agenda](../intel_feed.py) exige vigencia hasta después de la ventana. update_context invalida datos contradictorios. Un error al sellar el ciclo siguiente deja utilizable la reserva previa. |
| A08 · Silencio de precios | Cerrado | R21. [Supervisión](../paper_supervisor.py) y [control de entrada](../paper_decision.py) comprueban marcas por posición. A los 600 segundos se pausan entradas y se permite proteger. El proceso debe invocar los controles para registrar la alerta. |
| A09 · Plazas duplicadas | Cerrado | R05. [Riesgo](../capital_risk.py) cuenta símbolos únicos y suma importes por símbolo. [Pruebas](../test_commitments.py) admiten seis símbolos con un remanente y deniegan el séptimo o el exceso de exposición. |
| A10 · Tarifa fija | Cerrado | R09. [Simulador](../execution_sim.py) registra tasas por observación. Pasar de 3,6 % a 360 % multiplica el costo por cien y reduce el resultado una sola vez. El supuesto es un día al máximo observado. |
| A11 · Referencias negociables | Parcial | R10. [Escáner](../scanner.py) comparte la lista de referencias intradía. Excluye SPY, pero admite spy y SPY seguido de un espacio. Falta un catálogo histórico por identidad y fecha. |
| A12 · Reservas vencidas | Cerrado | R18 y R06. [Supervisor](../paper_supervisor.py) libera USD 501,10 tras 500 segundos solo sin ticket. [Pruebas](../test_commitments.py) conservan fondos ante SUBMITTING, UNKNOWN y cancelación pendiente. |

## Condiciones para cerrar los cinco pendientes

### 1. A02 · Preservar el conflicto durante todo el corte

En conflict se usó BORROW_SIM con ambas variantes aprobadas. Se selló P-L y se recibió P-S para el mismo símbolo e instante antes de reservar. El segundo sello devolvió «Ciclo ya cerrado». La primera intención todavía reservó una acción y recibió ACKNOWLEDGED. El productor debe entregar el conjunto completo, pero aquí el sistema sí recibió la segunda petición antes de reservar.

En reopened el veto conjunto ya había devuelto conflict y cantidad cero. Una actualización inválida eliminó el ciclo. Tras conciliar fue posible sellar de nuevo la misma hora con solo P-L y enviar una acción. Este caso reproduce el fallo incluso cuando el productor informó ambas intenciones desde el inicio.

**Criterio de aceptación.** Persistir la identidad y el veto del corte independientemente del contexto sustituible. Dos conjuntos incompatibles para la misma clave deben bloquear la entrada antes del envío. Tras error de contexto, conciliación, reinicio y restauración, exigir cero reservas nuevas y cero órdenes en ambos ensayos. Una repetición idéntica debe ser idempotente.

### 2. A07 · Invalidar autorizaciones ante agenda contradictoria

En invalid_calendar se reservó una acción y se presentó un ciclo nuevo con una cita a las 14:10 UTC que caducaba a las 14:05. El sello rechazó la agenda, pero la transacción revertida dejó vigente el ciclo anterior. Dos segundos después del corte inicial se aceptó su envío y no hubo alerta.

**Criterio de aceptación.** Tanto seal_cycle como update_context deben persistir el bloqueo y el motivo ante datos contradictorios. Impedir el despacho previo, exigir evidencia válida para reanudar y mantener las reservas de envíos inciertos.

### 3. A04 · Separar los costos de cada ejecución

En commissions se ejecutaron dos y tres acciones a USD 100. El primer cargo confirmado fue de 110 centavos, seis por encima de su previsión de 104. La provisión restante bajó a cero aunque faltaba confirmar la segunda ejecución. El efectivo libre pasó de 949.890 a 949.884 centavos cuando llegaron los seis centavos pendientes.

**Criterio de aceptación.** Asignar el fijo una sola vez y mantener el variable pendiente de cada ejecución por separado. En este caso deben quedar seis centavos devengados tras el primer cargo. Repetir invirtiendo el orden de confirmación, con correcciones y con una nueva entrada en el límite de liquidez.

### 4. A05 · Comprobar los datos de desarrollo contra el manifiesto

En reuse se abrió un ensayo normal de 200 sesiones. Se reutilizó su manifiesto con las últimas 160 sesiones como desarrollo y otro umbral. La longitud coincidía, pero los dos pliegues de validación contenían las 40 sesiones finales protegidas. research registró el segundo ensayo en estado FROZEN. La prueba demuestra acceso y evaluación en investigación. No demuestra que verify apruebe el segundo informe.

**Criterio de aceptación.** Comprobar protocolo, identificadores, fechas, contenido y corte contra el manifiesto antes de calcular los pliegues. Impedir que una coincidencia de clave autorice el uso de sesiones finales en desarrollo. Registrar el rechazo y mantener la reproducción exacta por la vía de validación.

### 5. A11 · Resolver identidad antes del escaneo

En scanner se usó el mismo historial válido con tres escrituras del símbolo. El escáner admitió las dos variantes sin normalizar. La validación posterior de Signal restringe esas cadenas, por lo que el ensayo demuestra un fallo de elegibilidad sin demostrar un envío.

**Criterio de aceptación.** Normalizar o rechazar símbolos no canónicos antes del filtro y resolver la identidad histórica del instrumento. Las tres escrituras deben quedar fuera de la lista negociable sin perder la referencia para indicadores.

## Reproducción

En la raíz de la rama de auditoría, con Python 3.12 y requirements.txt instalados, ejecutar en este orden.

~~~powershell
.\.venv\Scripts\python.exe quality.py
.\.venv\Scripts\python.exe measure_recovery.py
.\.venv\Scripts\python.exe readiness.py
.\.venv\Scripts\python.exe -X utf8 -m cierre7.contraste
~~~

El último comando imprime observaciones para compararlas con resultados.json. Su código de salida indica si terminó el ensayo. Para decidir el cierre hay que contrastar los valores con los criterios anteriores. Las cifras monetarias del JSON están en centavos de USD y reserved en recovery está en acciones.
