# Roadmap propuesto después de la auditoría

**Decisión recomendada:** continuar en simulación interna hasta cerrar los bloqueos de integración y recuperación. Este plan propone entregas verificables y no implica aprobación para conectar cuentas externas. Las prioridades A01–A12 remiten al [informe](INFORME.md).

| Hito y responsable propuesto | Trabajo | Criterio para avanzar |
|---|---|---|
| 7.1 · Continuidad y parada · 11, 12, 15 | A01 y A03. Persistir el último bloqueo en un registro independiente de la copia. Registrar órdenes y ejecuciones con secuencia comprobable. Recuperar desde un punto de control y conciliar antes de habilitar entradas. | R01 siempre bloqueado hasta nueva autorización. R02 conserva RECOVERY ante órdenes desconocidas. R03 recupera las dos acciones en el caso conocido, sin duplicar. Repetir con caída antes y después de cada escritura. Medir tiempo de recuperación y pérdida de eventos. |
| 7.2 · Contrato único de decisión · 01–12 y 15 | A02, A07, A08 y A11. Encadenar identidad de instrumento, corte, agenda obligatoria, contexto, conflicto por ciclo, perfil, política, aprobación, reserva y ejecución. Mantener el veto de 10. Gobernar qué inferencias opcionales se admiten sin delegar autoridad al modelo. | R10, R13, R15, R17, R20 y R21 corregidos. Una señal válida atraviesa el recorrido hasta la conciliación con una traza. La misma señal sin cobertura, fuera de horario, en conflicto o con precios vencidos no llega al mercado. Validar mercado cerrado y cierre anticipado. |
| 7.3 · Contabilidad de compromisos · 08–12 | A04, A09, A10 y A12. Separar gastos devengados, cantidades abiertas y remanentes. Gestionar cambios de préstamo, dividendos y caducidad segura de reservas. | R04, R05, R09 y R18 corregidos. Probar seis símbolos con parciales, comisiones tardías y liquidación. Mantener fondos ante UNKNOWN. Extender secuencias generativas a cortos, cierres simultáneos y dos escritores. |
| 7.4 · Integridad experimental · 06, 13, 14 | A05 y A06. Separar investigación y validación, impedir superposición de datos finales y unificar las convenciones de costos y tiempos entre motores. | R11 impide la reutilización de 39 sesiones. R12 es invariante al cierre futuro. Congelar un protocolo nuevo antes de consultar históricos. El validador independiente reproduce desde originales y contrasta el P&L con una implementación separada. |
| 7.5 · Integración y calidad · ingeniería y operador | Automatizar pruebas de las seis fases y de cada caso R, registrar versiones y responsables, añadir vigilancia de latidos y alertas persistentes, probar restauración en una máquina limpia y construir las vistas operativas prioritarias. | Sin regresiones. Evidencia automática por T01–T30 con excepciones justificadas. Ensayos de 50, 100 y 500 activos con tiempos p50/p95/p99, cola, CPU y memoria. Acordar con el responsable objetivos de recuperación y demostrar su cumplimiento. |
| 7.6 · Datos y preparación externa · responsable de producto y validación | Evaluar licencias, presupuesto, cobertura, tipos de cuenta y fuente de préstamo. Contrastar la IA con datos etiquetados, costos y latencia observada. Definir funciones del operador, permisos y escalamiento. | Históricos autorizados y reproducibles. Dictamen independiente por variante, inventario de limitaciones y procedimiento de incidentes ensayado. Nueva decisión humana antes de cualquier conexión de paper externo. |

## Orden de trabajo

Resolver 7.1 y 7.2 antes de incorporar adaptadores. La revisión de los motores de investigación de 7.4 puede hacerse en paralelo con 7.3 una vez fijado el contrato temporal. Ejecutar 7.5 sobre una versión congelada y repetir los recorridos en Cloud. Reservar la selección de proveedor y la configuración de una cuenta externa para una decisión explícita.

## Prueba de integración propuesta

1. Importar un panel identificable por activo y hora. Reconstruir qué instrumentos y noticias estaban disponibles. Registrar la versión de datos y el calendario.
2. Producir una señal P-L válida y su alternativa contraria. Verificar primero el rechazo de ambas por conflicto. Repetir con una sola intención, con y sin un veto de calendario.
3. Reservar únicamente la decisión válida. Confirmar un parcial, perder la conexión y emitir una parada después del último respaldo.
4. Restaurar bajo bloqueo y comparar extracto, posiciones, riesgos, reservas, comisiones y ejecuciones con el historial del simulador.
5. Verificar que no se repitió el envío, que ninguna reserva viva se liberó prematuramente y que la parada no desapareció. Repetir los controles con las seis variantes y ambos perfiles. En CASH los cortos deben quedar rechazados.

**Límite de autorización.** Completar estos hitos no habilita envíos reales. T29, cuenta, permisos, capital, recuperación operativa, criterios de promoción y aprobación humana requieren una evaluación específica.
