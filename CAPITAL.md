# Fase 4 · Capital y riesgo en simulación

Los agentes 09 y 10 convierten señales en propuestas, reservan efectivo y vuelven a validar antes de simular una ejecución completa. Solo se admiten CASH y BORROW_SIM. La cuenta inicial de las demostraciones es de USD 10.000. No hay conexión a un bróker.

## Reproducción

Con el entorno del [README](README.md), desde la raíz del proyecto en PowerShell, ejecutar los comandos siguientes.

~~~powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe capital.py --demo
.\.venv\Scripts\python.exe capital.py --demo --account BORROW_SIM
~~~

Cada demostración crea una cuenta temporal vacía, ejecuta el escenario, vuelve a abrir el libro y guarda report.json y capital.sqlite en data/capital bajo el SHA-256 del informe. Para comparar ejecuciones se usa el JSON, independiente de la representación binaria de SQLite. El informe contiene importes en centavos de USD y tiempos Unix en segundos. La consola muestra USD.

## Evidencia por hito

| Hito | Verificación |
|---|---|
| 1. Libro | test_ledger.py comprueba liquidaciones, garantías, salidas, depósitos y retiros. |
| 2. Agente 09 | test_portfolio.py reproduce los ejemplos de cantidades, lotes y costos del documento de arquitectura. |
| 3. Agente 10 | test_capital_risk.py prueba límites conjuntos, pérdidas latentes y concentración. |
| 4. Reservas | test_reservations.py enfrenta solicitudes concurrentes, duplicados, cambios y vencimientos. |
| 5. Integración | test_capital.py reproduce ambos perfiles, invierte el orden de ejecución y verifica el libro, los vetos y la integridad de SQLite. |

## Cómo leer la prueba conjunta

El adaptador from_plan toma dos planes simultáneos P-L y B-L sobre SIM de la demostración de [estrategias](ESTRATEGIAS.md). Se añaden propuestas, préstamos y series de retornos artificiales para provocar conflictos, concentración y escasez de plazas. Los puntajes y la capacidad de liquidez se suministran a la simulación. El ensayo examina un ciclo de cartera y no mide rentabilidad histórica.

1. El agente 09 da prioridad a las solicitudes protectoras. Si hay instrucciones de apertura opuestas se abstiene. Para el mismo lado elige la mejor puntuación, con desempate por símbolo e intención. Las cinco puntuaciones ya orientadas por lado pesan 35 %, 25 %, 20 %, 10 % y 10 %. La referencia por fuerza relativa se obtiene con resolve y baseline=True.
2. El tamaño por riesgo descuenta el costo fijo y divide el presupuesto entre distancia al stop, deslizamiento y costos variables, incluido el préstamo estimado. Se redondea hacia abajo al lote. En el ejemplo Long del documento, 15 acciones por riesgo se reducen a 10 por el límite nominal y el riesgo previsto es USD 32,20.
3. El agente 10 verifica por separado las cantidades, el efectivo y la cartera proyectada. En un ciclo con varias señales se descuenta del patrimonio de referencia una cota de las comisiones de las otras entradas posibles. Así se evita que el orden de ejecución invalide propuestas justo en el límite. La provisión no duplica comisiones.
4. La reserva y el evento se guardan en una transacción SQLite con bloqueo de escritura. El identificador de intención se consume también al rechazar. La aprobación liga perfil, intención completa, cantidad y vencimiento. La vigencia máxima elegida es 30 segundos, limitada además por la señal y el préstamo. Cambiar parámetros exige cancelar la reserva y presentar una intención nueva. Una reserva pendiente sigue bloqueando capacidad hasta cancelación o revisión en fill.
5. El libro provisiona los costos completos al abrir. Una venta larga deja efectivo pendiente hasta la confirmación explícita de liquidación. En cortos, los ingresos quedan restringidos y la garantía es el mayor entre nominal inicial y valor actual. Las pérdidas al recomprar se deducen de inmediato. El valor por unidad de patrimonio evita imputar aportes o retiros al rendimiento.

## Política y supuestos

| Control | Valor |
|---|---|
| Exposición bruta operativa y absoluta | 60 % y 100 % del patrimonio |
| Cortos totales | 30 %, exclusivamente en BORROW_SIM |
| Posición Long / Short | 10 % / 5 % |
| Sector, efectivo libre y plazas | 25 % máximo, 20 % mínimo y 6 posiciones |
| Riesgo por nueva entrada Long / Short | 0,50 % / 0,25 % |
| Riesgo abierto agregado | 2 % |
| Pausa diaria o semanal | 1 % o 2 % desde el inicio del período |
| Caída desde máximo | REDUCE_ONLY al 5 % y HALTED al 8 % |

Los parámetros adicionales son experimentales. Se agrupan por conexión transitiva los activos con correlación absoluta de Pearson de al menos 0,80 sobre 20 o más retornos sincronizados. La exposición bruta por grupo se limita al 20 %. El escenario previo a la entrada aplica una caída del 8 % a largos y una subida del 15 % a cortos, más los costos. La pérdida conjunta tolerada se fijó en 4 %. Estos valores requieren calibración con históricos.

Después de abrir, se valoran simultáneamente las posiciones con choques adversos de 4 %, 16 % y 30 % respecto del precio inicial. Son escenarios de precios y no porcentajes de pérdida del patrimonio. Se mantienen las posiciones para observar los modos de emergencia sin asumir que el stop garantiza la salida.

Las restricciones se conservan aunque el precio se recupere. El cambio de período requiere un evento period explícito. No hay reanudación automática. HALTED no liquida posiciones. La confirmación de salidas y liquidaciones es simulada. Ejecuciones parciales, conciliación con el bróker, permisos operativos y procedimientos de recuperación pertenecen a etapas posteriores.
