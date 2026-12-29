# Fase 5 · Operación simulada

El único destino admitido es INTERNAL-PAPER. Se trata de un mercado local de pruebas, sin red, claves ni conexión a una cuenta de bróker. CASH y BORROW_SIM son perfiles de la simulación. Los eventos de mercado se introducen de forma determinista para comprobar la contabilidad y la respuesta a fallos.

## Ejecución

Con el entorno descrito en el [README](README.md), ejecutar en PowerShell desde la raíz.

~~~powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe paper.py --demo
.\.venv\Scripts\python.exe paper.py --demo --account BORROW_SIM
~~~

Cada comando crea un entorno temporal y guarda sus resultados en data/paper bajo el SHA-256 de report.json. Usar --root para elegir otra carpeta. Los tiempos son segundos Unix del escenario y los importes se guardan en centavos de USD. La consola muestra dólares.

## Hitos verificables

| Hito | Prueba | Comportamiento esperado |
|---|---|---|
| 1. Mercado local | test_paper_broker.py | Rechazar una cuenta distinta, deduplicar ejecuciones, corregir precios y reconocer una comisión tardía. |
| 2. Agente 11 | test_paper_execution.py | Validar la autorización y la antigüedad del precio, guardar SUBMITTING antes del envío y bloquear reintentos inciertos. |
| 3. Agente 12 | test_reconcile.py | Contrastar el extracto, registrar parciales, impedir sobreventas y conservar reservas durante una cancelación pendiente. |
| 4. Agente 15 | test_paper_supervisor.py | Mantener bloqueos tras reinicios, alertar por desconexiones o precios vencidos, respetar el veto del agente 10 y restaurar una copia. |
| 5. Integración | test_paper.py | Repetir el recorrido en carpetas independientes y comparar informes, posiciones, saldos y registros de auditoría. |

## Recorrido de la demostración

1. Tomar una señal del [escenario de capital](CAPITAL.md). Reservar cinco acciones con el agente 10. Se verifica el contenido de la autorización, el perfil y el vencimiento. La orden identifica la cuenta y la versión de política. Se eligió una antigüedad máxima de cinco segundos para el precio de referencia.
2. El agente 11 persiste la solicitud. El mercado la acepta y omite deliberadamente la respuesta. La orden queda en UNKNOWN. Una desconexión conserva la reserva y bloquea nuevas entradas.
3. El mercado ejecuta dos acciones y repite el aviso. Al reiniciar, el agente 12 recupera una sola ejecución. Durante la cancelación se ejecuta una tercera acción. La confirmación libera solo el resto. Una corrección de precio y dos cargos actualizan el libro.
4. El agente 15 pausa las entradas. Se admite una protección por las tres acciones confirmadas. Se guarda una copia antes de la salida. El mercado ejecuta la protección durante la interrupción, a dos centavos del stop en dirección adversa.
5. Se restaura el libro en otra base, se relee el extracto completo y se contabiliza la salida sin reenviar. Un evento explícito confirma la liquidación. El escenario termina con bloqueo manual HALTED, sin posiciones ni reservas. Ese último bloqueo es una prueba del interruptor.

## Inspección del resultado

- report.json recoge la secuencia trace, alertas, extracto del mercado, versión del código y eventos del libro restaurado.
- market.sqlite contiene el mercado simulado y su diario journal. La columna revision indica la última actualización aceptada.
- ledger.sqlite conserva el libro anterior a la interrupción. backup contiene su copia y la configuración de recuperación con suma de comprobación.
- restored.sqlite contiene la cuenta recuperada y su auditoría. La recuperación usa las órdenes conocidas en la copia y las ejecuciones posteriores del extracto. Una orden desconocida requiere revisión y mantiene RECOVERY.

## Alcance y límites

La pausa de entradas permite reducciones verificadas. El bloqueo total detiene nuevos envíos y conserva las protecciones existentes. Para retirar un bloqueo del supervisor hace falta una revisión explícita y conciliación satisfactoria. El supervisor no puede anular los límites de riesgo. El operador de esta prueba es local, sin autenticación multiusuario.

La conciliación usa una base separada del mercado simulado, con las últimas versiones de las ejecuciones y cargos acumulados por ejecución. Se necesita un extracto completo. Una discrepancia no resuelta mantiene el bloqueo. Las alertas son locales y las comprobaciones se ejecutan al invocarlas. No existe vigilancia continua ni envío externo de avisos.

El simulador no estima probabilidad de ejecución, prioridad en cola, latencia real ni soporte de órdenes relacionadas del bróker. Las salidas se inyectan como eventos y no hay cancelación mutua garantizada. La liquidación y el préstamo son supuestos de prueba. No se han validado credenciales, conectividad real, extractos externos, objetivos de recuperación en producción ni rentabilidad.

## Actualización de fase 7

[PAPER-2](FASE_7.md) exige cerrar el ciclo antes de reservar. Conservar market.sqlite.continuity.sqlite junto al mercado. La restauración incorpora las órdenes posteriores al respaldo registradas en el diario, concilia el extracto y exige revisión explícita antes de reanudar. Las órdenes ajenas al diario siguen bloqueando la cuenta.
