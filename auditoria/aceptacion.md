# Matriz de aceptación · T01–T30

Revisión del 28 de diciembre de 2026 sobre [0f411da](https://github.com/mariano0606s/Trading-Agent/tree/0f411da6b9bf36561497d4dab8dd347654ad5611). Fuente de los requisitos en la sección 11 de Trading_Agent_Configuracion_Final.md. Evaluación técnica de Codex con datos sintéticos. Queda pendiente la firma del responsable humano.

**Verificado** indica evidencia favorable en el alcance simulado. **Parcial** indica que falta parte del control o de su evidencia. **Falla** indica una contradicción reproducida en el objetivo del requisito. **Fuera** corresponde a una función deliberadamente ausente. Las referencias R enlazan por identificador con [los resultados](casos.json) y [su reproducción](comprobar.py). La última columna indica un criterio recomendado para la próxima revisión.

| ID | Control | Resultado | Evidencia y alcance | Próxima exigencia |
|---|---|---|---|---|
| T01 | Saldo insuficiente | Parcial | test_ledger.test_t01_t02_t04 rechaza el exceso directo. R04 deja USD 1,10 disponibles antes del cargo. | Incluir gastos devengados aún sin confirmar. |
| T02 | Venta sin posición o permiso | Verificado | test_ledger.test_t01_t02_t04, R07 y test_reconcile.test_t14_and_settlement. | Mantener el veto con cuentas externas. |
| T03 | Reservas concurrentes | Verificado | test_reservations.test_t03_concurrent y 10 repeticiones nuevas sin doble reserva. | Ampliar a varios procesos y fallos entre escrituras. |
| T04 | Reutilizar saldo no liquidado | Verificado | test_ledger.test_t01_t02_t04 y test_reconcile.test_t14_and_settlement. | Identificar fechas reales de liquidación. |
| T05 | Comisión frente al mínimo de efectivo | Parcial | test_portfolio.test_t05 contempla el costo previo. R04 muestra la ventana posterior al llenado. | Probar el mínimo durante una comisión tardía. |
| T06 | Préstamo ausente o vencido | Verificado | R08, test_shorts.test_veto y test_capital_risk.test_t06. | Revalidar con la fuente del proveedor. |
| T07 | Recompra y dividendos debidos | Parcial | test_regime.test_recheck_and_recall prueba recompra en la simulación intradía. No hay conciliación completa de dividendos debidos. R09 documenta la tarifa fija. | Integrar cargos, cambios de tarifa y riesgo residual. |
| T08 | Acciones corporativas y bajas | Parcial | test_validator.test_adjustment y test_scanner.test_absences_and_universe. La cartera no aplica todos estos eventos a posiciones. | Comprobar una posición abierta que atraviese split, dividendo y cambio de símbolo. |
| T09 | Información futura | Falla | R16 y test_independent.test_deliberate_leak pasan. R12 cambia la entrada al modificar solo el cierre posterior. | Invariancia de la apertura ante cualquier cambio posterior. |
| T10 | Autorización exacta | Verificado | test_reservations.test_t10_expiry_and_replay comprueba cantidad, stop y vigencia. | Vincular también contexto de ciclo y restricciones vigentes. |
| T11 | Timeout y ejecución posterior | Verificado | test_reconcile.test_t11_t12_t13, test_paper_execution.test_t11 y R06. | Medir tiempo de resolución de UNKNOWN sin evidencia. |
| T12 | Avisos duplicados y correcciones | Verificado | test_paper_broker.test_t12, R19 y secuencias reproducibles. | Añadir anulaciones completas y revisiones tardías fuera de orden. |
| T13 | Parcial seguido de cancelación | Verificado | test_reconcile.test_t11_t12_t13 conserva el remanente hasta confirmación. | Incorporar el caso a la conciliación externa. |
| T14 | Exceso de salidas protectoras | Verificado | test_reconcile.test_t14_and_settlement rechaza la segunda protección excesiva. | Contrastar capacidad real de órdenes relacionadas. |
| T15 | Salto adverso del stop | Verificado | test_regime.test_t15, ambos sentidos con doble toque adverso. | Probar libro de órdenes y liquidez si se dispone de datos. |
| T16 | Señal o cotización obsoleta | Parcial | test_paper_execution.test_t16_t22 bloquea el envío directo. R18 retiene fondos y R21 no detecta silencio de datos de cartera. | Caducidad y vigilancia independiente del siguiente mensaje. |
| T17 | Desconexión con orden viva | Verificado | test_reconcile.test_t17_t18 y test_paper_supervisor.test_disconnected_cancel. | Inyectar desconexión prolongada y reconexiones intermitentes. |
| T18 | Reinicio con orden abierta | Verificado | test_reconcile.test_t17_t18 y R02 verifican bloqueo hasta conciliación. R03 limita recuperación desde copia. | Distinguir reinicio normal y pérdida del disco local. |
| T19 | Pérdidas, alarmas y bloqueo | Parcial | test_capital_risk.test_t19 y test_weekly_pause comprueban umbrales. R01 demuestra pérdida de una parada manual y R21 falta de actualización. | Garantizar continuidad de restricciones en recuperación. |
| T20 | Identidad real en simulación | Parcial | test_paper_broker.test_t20 rechaza cuenta y modo distintos de los locales. No existe cargador de credenciales externas. | Validar aislamiento con configuración de prueba sin secretos reales. |
| T21 | Respuesta de IA no autorizada | Parcial | test_intel_facts.test_t21, test_market_intelligence.test_external_replay y R14. R15 demuestra que el veto no llega al ejecutor por una ruta común. | Una señal invalidada no podrá reservar ni enviar. |
| T22 | Estrategia no aprobada | Verificado | test_paper_execution.test_t16_t22 usa una lista local. | Gobernar altas y versiones de la lista fuera del ejecutor. |
| T23 | Exposición con pendientes | Verificado | test_capital.test_t23_projected y test_capital_risk.test_t23_t28. R05 revela una restricción adicional por plazas. | Repetir con ejecuciones parciales y posiciones únicas. |
| T24 | Precios y horas inválidas | Verificado | test_validator.test_t09_t24 y test_intraday.test_invalid. | Verificar continuidad entre filtros diarios e intradía. |
| T25 | Flujos externos | Verificado | test_ledger.test_t25 comprueba valor unitario tras aporte y retiro. | Conciliar flujos entre períodos y monedas admitidas. |
| T26 | Fallo de base durante envío | Verificado | test_paper_execution.test_t26 y test_paper_supervisor.test_db_failure_after_acceptance. | Simular proceso terminado en cada transición persistente. |
| T27 | Calendario y vencimientos | Falla | test_market.test_t27 valida el calendario. R17 acepta un envío fuera de la sesión regular. | Validar apertura, feriados y cierres anticipados al reservar y enviar. |
| T28 | Estrés agregado | Verificado | test_capital_risk.test_t23_t28 y test_capital.test_joint. | Calibrar tolerancias y ventanas con datos independientes. |
| T29 | Caducidad de autorización real | Fuera | No hay modo de envío real ni tokens live. | Mantener deshabilitado. No declarar aprobado por ausencia de esa función. |
| T30 | Restauración y reproducción | Falla | test_paper_supervisor.test_t30 recupera ejecuciones de órdenes conocidas. R01 y R03 no recuperan todos los cambios posteriores a la copia. | Restaurar estado, órdenes y bloqueos sin duplicados o mantener cierre preventivo. |

Los casos R son pruebas dirigidas, no una muestra aleatoria de transacciones. Un mismo defecto puede afectar más de un requisito. El resultado de esta matriz no se obtiene contando las funciones de pytest.
