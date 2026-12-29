# Auditoría definitiva de los doce hallazgos originales

**Dictamen del 29 de diciembre de 2026. Se cierran los doce hallazgos en el alcance de simulación interna.** Los siete casos cerrados en la fase 7 conservaron sus controles y las cinco correcciones de la fase 7.1 reprodujeron los resultados esperados. No quedan hallazgos críticos abiertos dentro de este conjunto. La autorización para operar con cuentas externas permanece deshabilitada.

## Objeto y evidencia

- [Auditoría original de las seis fases](https://github.com/mariano0606s/Trading-Agent/blob/5c95f889b681f4c6d9086479a3f2fc9f4a7b65bf/auditoria/INFORME.md) y [cierre parcial de la fase 7](https://github.com/mariano0606s/Trading-Agent/blob/5f2b65ac601de21e701a765d580d7a374ec78743/cierre7/INFORME.md).
- [Versión auditada](https://github.com/mariano0606s/Trading-Agent/commit/be606909453c80d7b91659dcc72813e0789f42e8). Se verificó que main en GitHub avanzó directamente desde d0c5389 a be606909453c80d7b91659dcc72813e0789f42e8. El árbol integrado es idéntico al validado previamente en Cloud. La ejecución posterior a la integración se realizó localmente en Windows con Python 3.12.16.
- [Matriz de regresión](matriz.json), [evidencia de la fase 7.1](../evidencia_7_1.json), [ensayos adicionales](ensayos.json) y [programa de verificación](verificar.py). La rama de auditoría añade exclusivamente archivos en cierre_final.
- Se considera cerrado un hallazgo cuando se verifica el criterio de aceptación original, se mantienen las regresiones relacionadas y el contraste de los casos residuales satisface las condiciones del cierre parcial. Los ensayos adicionales se cuentan por separado de pytest.

| Verificación | Local tras integrar | Cloud previo, mismo commit |
|---|---:|---:|
| Pruebas de regresión | 229/229 | 229/229 |
| Casos R y controles T aplicables | 21/21 y 29/29 | 21/21 y 29/29 |
| Contraste sin modificar contra el JSON publicado | Coincidencia completa | Coincidencia completa |
| Restauraciones sin diferencias de ejecuciones ni comisiones | 10/10 | 10/10 |
| Mediana y máximo de restauración | 60,4 y 92,7 ms | 14,4 y 18,9 ms |

Los recuentos R y T son agrupaciones de pruebas. T29 está excluido por ausencia de autorización y adaptador real. El programa de contraste original se recuperó del commit 5f2b65a y se ejecutó sin cambios. El verificador comprobó las huellas del código del ensayo local y la igualdad estructural de los datos. Los tiempos miden restauración y primera conciliación, sin incluir detección, reinicio del equipo ni revisión humana.

## Dictamen por hallazgo

| Hallazgo | Evidencia de cierre | Estado |
|---|---|---|
| A01 · Pérdida de parada | R01 y [continuidad](../test_continuity.py). El diario conserva HALTED después de restaurar un respaldo anterior. Las cuatro combinaciones nuevas de dirección y orden de pago conservaron la parada. | Cerrado |
| A02 · Decisión incompleta | R15, R17, R20 y [veto persistente](../test_cycle_veto.py). Se rechazan agenda ausente, mercado cerrado, conflicto por separado y reapertura tras invalidación. En ambos órdenes de llegada se restauró la copia, se revisó y se intentó enviar la intención anterior. Hubo cero órdenes. Un corte nuevo válido pudo reservar. | Cerrado |
| A03 · Recuperación incompleta | R02, R03 y [conciliación](../test_reconcile.py). Dos restauraciones recuperaron dos acciones ejecutadas y tres reservadas, una sola orden y la parada. Una orden ajena impide la reanudación normal. | Cerrado |
| A04 · Gastos pendientes | R04, R19 y [comisiones](../test_commitments.py). Confirmar 110 centavos dejó seis devengados y USD 9.498,84 libres antes y después del segundo cargo. Se probó también pago inverso, correcciones, liquidez mínima y recuperación de largos y cortos. | Cerrado |
| A05 · Reutilización del tramo final | R11 y [pruebas de integridad](../test_integrity.py). Se impidieron el solapamiento de 39 sesiones y la reutilización directa de 40. La prueba instrumentada impide llamar al simulador y comprueba REJECTED en el registro. El valor null del contraste original refleja que la llamada rechazada no devuelve un identificador. | Cerrado |
| A06 · Uso del cierre futuro | R12 y [motor diario](../research.py). Para cierres de 149, 150 y 151 la compra se ejecutó siempre a 149,0745, con tres resultados distintos. Se conservó el cálculo contable independiente. | Cerrado |
| A07 · Agenda contradictoria | R13 y [contexto inválido](../test_context_veto.py). La cita con vencimiento prematuro generó invalid_context. También se interrumpió un despacho ya preparado sin órdenes aceptadas y se mantuvieron fondos ante un envío incierto. | Cerrado |
| A08 · Silencio de precios | R21 y [supervisión](../test_paper_decision.py). A cinco segundos la marca seguía vigente y a seis se pausaron entradas. Se rechazó reanudar sin datos y se aceptó una salida de protección. | Cerrado |
| A09 · Doble cómputo | R05 y [límites](../capital_risk.py). Una posición parcial con su remanente y cinco símbolos más ocupó seis plazas. El séptimo fue rechazado. Se mantiene el tope monetario agregado por símbolo. | Cerrado |
| A10 · Préstamo a tarifa fija | R09 y [simulador](../execution_sim.py). Con cuatro observaciones de 3,6 %, 360 %, 7,2 % y 3,6 % se contabilizó una sola vez el máximo diario, equivalente al 1 % del precio de entrada. | Cerrado |
| A11 · Referencias negociables | R10 y [escáner](../test_scanner.py). SPY se excluyó con mayúsculas, minúsculas y espacio final. Un instrumento con una observación antigua de QQQ mantuvo la exclusión tras cambiar de símbolo. La serie sigue disponible para indicadores. | Cerrado |
| A12 · Reservas vencidas | R06, R18 y [compromisos](../test_commitments.py). La reserva sin envío venció exactamente a los 30 segundos. El remanente de dos acciones con orden viva seguía reservado a los 500 segundos. Se verificaron envío en curso, resultado incierto y cancelación pendiente. | Cerrado |

## Límites operativos que se mantienen

1. Las pruebas usan datos sintéticos. El catálogo histórico real, las licencias, los préstamos, las etiquetas de eventos y los costos y latencias observados siguen pendientes. El informe de preparación mantiene nueve combinaciones con evidencia insuficiente y tres cortos prohibidos en CASH.
2. El registro del laboratorio protege la base compartida. Las pruebas no acreditan segregación de permisos entre sistemas ni recuperación tras la pérdida simultánea del libro y el diario. El veto requiere que el productor entregue las señales del corte antes del despacho.
3. La medición anterior en Cloud con un trabajador y una ráfaga de cien lotes de 500 activos dio una espera p95 de 12,25 s. Supera la vigencia de cinco segundos de las cotizaciones. Mantener la supervisión separada de esa cola y definir objetivos de recuperación antes de evaluar conexiones externas.
4. El cierre se limita a las causas y criterios de A01–A12. Cualquier activación externa requiere una decisión humana separada. Este dictamen no certifica rentabilidad ni seguridad de operación real.

## Reproducción

En la rama de auditoría, con Python 3.12 y las dependencias de requirements.txt, ejecutar desde la raíz. El primer comando permite recuperar el contraste original en un clon que no contenga ese objeto.

~~~powershell
git fetch origin auditoria-cierre-fase-7
.\.venv\Scripts\python.exe quality.py
.\.venv\Scripts\python.exe measure_recovery.py
.\.venv\Scripts\python.exe readiness.py
.\.venv\Scripts\python.exe -m cierre_final.verificar
~~~

El último comando se ejecuta sin optimizaciones de Python. Una discrepancia interrumpe el proceso. En los ensayos, side vale 1 para largos y −1 para cortos. Los campos con sufijo cents están en centavos de USD. Las duraciones dependen del equipo.
