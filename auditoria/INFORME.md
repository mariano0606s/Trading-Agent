# Trading Agent · Auditoría integral de las seis fases

**Dictamen del 28 de diciembre de 2026 · Mantener el uso en investigación y simulación interna.** Recomiendo aplazar la conexión a paper externo. Una restauración puede perder una parada manual y el ejecutor admite planes que no pasaron por las restricciones comunes. Son los dos bloqueos prioritarios. No se usaron credenciales, dinero, proveedores ni instrumentos reales.

**Versión auditada** [main en 0f411da](https://github.com/mariano0606s/Trading-Agent/tree/0f411da6b9bf36561497d4dab8dd347654ad5611), árbol 1dcbf9895de96fcf0f0a5e4b6ce9f22d18201d2c. Integración por avance directo desde b01fad4. Verificación local en Windows con Python 3.12.16 y datos sintéticos. La auditoría se conserva por separado. El código funcional de la versión evaluada permanece intacto.

## Qué se pudo demostrar

| Evidencia | Resultado | Interpretación |
|---|---|---|
| Suite de referencia | 128 pruebas aprobadas, 0 fallos | El comportamiento ya cubierto se mantiene. |
| [Matriz T01–T30](aceptacion.md) | 18 verificados, 8 parciales, 3 fallas, 1 fuera | T09, T27 y T30 tienen contraejemplos. T29 requiere un modo real inexistente. |
| [21 comprobaciones dirigidas](casos.json) | 7 conformes y 14 discrepancias | Son casos distintos de las 128 pruebas. Se agrupan en 12 hallazgos y no estiman una tasa de fallos en producción. |
| [Secuencias adicionales](secuencias.json) | 50 recorridos Cash, 437 conciliaciones y 10 carreras concurrentes | Sin diferencias de cantidad o efectivo en la muestra. No cubren todos los órdenes posibles de eventos. |
| [Repetibilidad](mediciones.json) | 10 pares de informes idénticos en 20 ejecuciones | La misma entrada reproduce los resultados, incluidos los comportamientos cuestionados. |
| [Cobertura del código](cobertura.txt) | 2.084/2.318 líneas ejecutables y 687/846 ramas | 89,9 % de líneas, 81,2 % de ramas y 87,6 % combinado. |

El recuento de 15 agentes representa responsabilidades implementadas. **No se encontró una ejecución única que encadene los 15 con una misma identidad de decisión, datos, permisos y libro.** Las pruebas correctas de un módulo no certifican la transferencia de sus restricciones a otro.

## Arquitectura e integración de los 15 agentes

| Fase | Recorrido observado | Límite constatado |
|---|---|---|
| 1 · 01, 02, 03 | [pipeline.py](../pipeline.py) importa, valida y filtra series diarias. | El universo admitido por 03 no es un prerrequisito del archivo intradía. Una referencia supera el filtro diario en R10. |
| 2 · 06, 13, 14 | [lab.py](../lab.py) reutiliza 01 y 02, divide las fechas, congela y reproduce un control diario. | 13 y 14 comparten simulador y espacio de almacenamiento. No se prueba aquí la rentabilidad de las seis variantes de 15 minutos. |
| 3 · 05, 07, 08 | [strategies.py](../strategies.py) toma un panel intradía externo, clasifica el régimen y simula una acción por operación. | Requiere referencias ya alineadas. No comparte el motor de ejecución y liquidación de la cuenta PAPER. |
| 4 · 09, 10 | [capital.py](../capital.py) toma dos planes de la muestra de estrategias y añade señales y retornos artificiales. | La ruta de órdenes usa reservas individuales. No exige el resultado de la resolución de conflictos del lote. |
| 5 · 11, 12, 15 | [paper.py](../paper.py) elige un plan de capital, inyecta ejecuciones, concilia y restaura el libro. | Eventos dirigidos, alertas locales y comprobaciones bajo demanda. No consume un flujo operativo permanente. |
| 6 · 04 | [intel_experiment.py](../intel_experiment.py) añade calendario, noticias y modelo al evaluador de estrategias. | La salida experimental no condiciona la aprobación exigida en PAPER. Un veto puede quedarse en este recorrido. |

**Caso trazable.** En R15 se retira la cobertura de calendario. El recorrido de inteligencia bloquea la entrada P-L del símbolo SIM. Para la misma señal y hora, el recorrido empleado por capital toma el plan cuantitativo original y el simulador devuelve ACKNOWLEDGED. Se aceptó la orden en un mercado local de prueba. No se simuló un llenado en este caso.

## Hallazgos priorizados

Las prioridades reflejan el impacto potencial si el patrón se trasladara a una integración externa. P0 bloquea la conexión. P1 exige corrección antes de confiar en el riesgo o en resultados experimentales. P2 afecta capacidad, costos o mantenimiento. El detalle de entradas, expectativas y observaciones se encuentra en [comprobar.py](comprobar.py) y [casos.json](casos.json).

### P0 · Dos bloqueos prioritarios

**A01 · La parada puede perderse al recuperar una copia antigua.** R01 crea el respaldo, activa HALTED y restaura el respaldo usando el mismo mercado. El supervisor devuelve PAPER y acepta una reserva de una acción. La parada vive en la copia del libro y no existe una fuente posterior independiente para recuperarla. Véase [paper_supervisor.py, restrict y restore](../paper_supervisor.py#L18). Registrar las restricciones fuera del estado restaurable, iniciar en RECOVERY y exigir revisión explícita si falta evidencia de continuidad. **Cierre:** ninguna reserva nueva después de restaurar una copia anterior a una parada, incluso con saldo conciliado y sin órdenes abiertas.

**A02 · El ejecutor no exige una decisión de ciclo completa.** R15 acepta una señal bloqueada por la agenda. R17 acepta una orden a las 20:00 de Nueva York de un viernes. R20 compara dos intenciones contrarias que 09 descarta juntas. Al procesarlas individualmente se reserva la primera. El agente 10 sí comprueba límites individuales, pero [Executor.prepare y submit](../paper_execution.py#L56) no exigen el resultado de [Capital.cycle](../reservations.py#L78), un estado de calendario válido y vigente ni el universo de 03. **Cierre:** una decisión identificada por símbolo y ciclo debe vincular elegibilidad, calendario, vetos, versión, perfil y resolución neta. Revalidar al reservar y al enviar. Los tres casos deben terminar sin reserva ni orden y con motivo persistente.

### P1 · Seis defectos de riesgo o validez

| ID | Resultado reproducido y causa | Criterio de corrección |
|---|---|---|
| A03 · Recuperación incompleta | R02–03. Una orden y dos acciones ejecutadas después del respaldo quedan fuera del libro restaurado. [project](../reconcile.py#L9) detecta identificadores distintos y bloquea en RECOVERY. El bloqueo es correcto, pero no reconstruye la operación. | Reproducir desde un diario independiente y un punto de control. Distinguir operaciones propias de manuales. Recuperar las dos acciones una sola vez, o escalar manteniendo el bloqueo y mostrando la diferencia. |
| A04 · Gastos pendientes | R04. Tras un llenado completo, el efectivo libre queda en USD 9.500,00 hasta recibir USD 1,10 de comisión y baja a USD 9.498,90. [reconcile.py](../reconcile.py#L64) mantiene la provisión solo para órdenes activas. | Mantener un pasivo para costos previstos sin confirmar. Una corrección debe reemplazar el importe anterior. Comprobar simultáneamente el suelo de liquidez con otra entrada. |
| A05 · Reutilización del test final | R11. Con 200 sesiones se reserva la ventana final. Con 199 sesiones, otro umbral y la misma base se admiten 39 sesiones ya vistas. [lab.py](../lab.py#L54) identifica el conjunto exacto y [independent.py](../independent.py#L74) solo comprueba esa clave. | Proteger intervalos superpuestos por universo, familia de hipótesis y versión de datos. Separar permisos de lectura de 13 y 14. Admitir reproducciones idénticas, registrar la exploración y rechazar la reselección. |
| A06 · El cierre futuro altera una entrada | R12. Con precio de apertura 149 y comisión extrema permitida de 149,95, cambiar solo el cierre de 150 a 151 cambia cash por filled. [research.simulate](../research.py#L19) usa el precio de salida al decidir la compra. Es un caso límite, sin estimación de frecuencia con costos normales. | Valorar la entrada solo con efectivo y costos conocidos entonces. Registrar la salida posteriormente. Variar el cierre y demostrar una decisión de apertura idéntica. |
| A07 · Cita conocida que desaparece | R13. Una cita de las 15:45 UTC caduca a las 15:30, pero la cobertura global sigue vigente. [Feed.calendar](../intel_feed.py#L79) no devuelve exclusión en la propia cita. El proveedor incumple el contrato y el sistema no lo rechaza. | Exigir vigencia hasta el fin de la ventana o una cancelación explícita y versionada. Ante cobertura contradictoria abstenerse y alertar. |
| A08 · El silencio de precios no activa la pausa | R21. Tras una marca válida, pasan 600 segundos simulados sin novedades y [Supervisor.check](../paper_supervisor.py#L49) sigue en PAPER. El umbral de cinco segundos se verifica al recibir otra marca. La validación del precio de una nueva orden es distinta. | Comprobar antigüedad por símbolo y latido aunque no llegue otro dato. Pausar aumentos, conservar protección y registrar tiempos de detección y recuperación. |

### P2 · Cuatro desviaciones funcionales

| ID | Evidencia | Corrección verificable |
|---|---|---|
| A09 · Doble conteo de plazas | R05. Un parcial y su remanente, más cuatro símbolos, ocupan seis entradas de la lista de [portfolio_veto](../capital_risk.py#L57). Se deniega el sexto símbolo. | Contar símbolos económicos únicos mientras se suman por separado todos los importes comprometidos. |
| A10 · Tarifa de préstamo fija | R09. Cambiar la tarifa anual simulada de 3,6 % a 360 % después de abrir conserva costo y motivo de salida. [execution_sim.py](../execution_sim.py#L37) fija un día al entrar. Es una simplificación documentada. | Versionar la tarifa vigente, definir cómo se devenga y ejecutar estrés de incremento sin contabilizar dos veces. |
| A11 · Referencias en el escáner | R10. Una serie sintética marcada SPY resulta elegible en [scanner.py](../scanner.py#L18). Las fases intradía y de cartera sí contienen controles posteriores. | Usar un catálogo histórico común de instrumentos negociables y referencias. Verificar que 03 las excluya sin eliminarlas del cálculo. |
| A12 · Reserva vencida sin envío | R18. Se deniega el envío vencido, pero USD 501,10 siguen reservados al revisar la cuenta 500 segundos después del alta. La liberación requiere una operación manual. | Caducar únicamente reservas cuya ausencia de envío esté demostrada. Nunca liberar SUBMITTING, UNKNOWN o una cancelación sin confirmar por el mero paso del tiempo. |

## Estrategias, inteligencia y solidez estadística

La fase 2 usa una regla de control diaria, dos tramos de validación y una reserva final. La fase 3 ejecuta seis motores intradía y la fase 6 compara tres configuraciones sobre los mismos datos ficticios. Ninguna de estas demostraciones acredita una ventaja económica. Las implementaciones de simulación son distintas y la validación independiente comparte código con investigación.

El agente 04 separa campos estructurados, referencias e inferencias. La prueba T21 y R14 detectan respuestas indebidas y cifras contradictorias en formatos reconocidos. Las etiquetas de fuente provienen del archivo. No autentican al emisor. El clasificador local usa un corpus de prueba reducido y la comprobación sintáctica no garantiza que el significado de la etiqueta sea correcto. La muestra anterior mostró 20, 17 y 12 operaciones en BORROW_SIM y 10, 8 y 7 en CASH. Reducir operaciones no acredita mejor rendimiento.

Antes de evaluar estrategias con históricos, fijar horizonte, costos, umbrales, tamaño de muestra y política de cambios. Registrar intentos y separar las ventanas protegidas. Usar históricos con bajas, revisiones, préstamos y calendario disponibles en cada fecha. Comparar con referencias de exposición similar y efectivo, y medir incertidumbre y sensibilidad por bloque temporal. No combinar resultados de variantes como cartera sin simularlas juntas.

## Ingeniería y preparación operativa

La ejecución local de las diez configuraciones tardó entre 1,076 y 1,314 segundos por proceso en dos repeticiones, incluido el arranque. Estos tiempos no son latencia por evento, capacidad con 500 activos ni percentiles operativos. No se midieron carga sostenida, picos, CPU o memoria. Las coberturas combinadas más bajas incluyen pipeline.py (65,1 %), lab.py (68,2 %) e intelligence.py (78,4 %). Se midieron los módulos de aplicación con la suite original, excluyendo las pruebas, la carpeta de auditoría y el entorno virtual.

La revisión encontró configuración repartida entre archivos y constantes, varias representaciones del tiempo y del dinero, dos simuladores de investigación y un tercero de órdenes. Los informes de [pipeline.py](../pipeline.py) identifican el código mediante todos los módulos de la raíz, por lo que cambios ajenos al cálculo también generan otra identidad de ejecución. No se encontró un servicio continuo, panel integrado de ocho vistas ni automatización de pruebas en el árbol Git revisado. La entrega actual usa comandos y archivos locales.

El entorno PAPER admite exclusivamente INTERNAL-PAPER. El control del operador es local, sin autenticación multiusuario ni canal externo de alertas. No se comprobó un proveedor, separación de permisos de producción, credenciales, latencias de red reales o conciliación con extractos externos. No se realizó una evaluación de vulnerabilidades ni una certificación regulatoria. El simulador no debe presentarse como paper de un bróker.

## Evidencia y siguiente decisión

El [roadmap de corrección](ROADMAP.md) define qué bloquea cada etapa y cómo verificarla. Los beneficios de completar primero A01 y A02 son observables en pruebas locales, sin acceso a proveedores. [Reproducción y alcance](README.md) contiene comandos, versiones, datos de prueba y limitaciones. Esta auditoría identifica problemas y conserva evidencia. No corrige el motor ni cambia los permisos de operación.
