# Fase 3 · Comparación intradía

El ensayo evalúa una acción previamente seleccionada. Cada variante parte con USD 10.000 simulados, opera una acción por vez y conserva su propio historial. Los seis resultados se comparan por separado. Sumarlos como si formaran una cartera ignoraría la simultaneidad de las posiciones.

## Repetir la demostración

Desde la raíz con el entorno del [README](README.md), ejecutar en PowerShell.

~~~powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe strategies.py --demo
.\.venv\Scripts\python.exe strategies.py --demo --account CASH
~~~

La primera demostración usa BORROW_SIM con préstamo ficticio. La segunda debe bloquear todos los cortos. La salida imprime operaciones sin filtro, operaciones con filtro y la diferencia del resultado neto en USD (con filtro menos sin filtro). La muestra provoca patrones deliberadamente para verificar rutas del código. No permite elegir un ganador.

| Hito | Pruebas | Evidencia |
|---|---|---|
| 1. Contexto | test_intraday.py | Cierres especiales, validación, estabilidad al añadir sesiones y volumen por franja. |
| 2. Agente 07 | test_patterns.py | Retroceso, ruptura y reversión Long con niveles de invalidación y salida. |
| 3. Agente 08 | test_shorts.py | Las tres direcciones bajistas, disponibilidad, antigüedad de préstamo y veto en Cash. |
| 4. Agente 05 y ejecución | test_regime.py | Restricciones por régimen, doble toque adverso, salto de stop, señal vencida y recompra forzosa. |
| 5. Comparación | test_strategies.py | Doce historiales, decisiones causales, costos conciliados y reproducción exacta. |

## Panel de entrada

~~~powershell
.\.venv\Scripts\python.exe strategies.py --input data/panel.json --account CASH
~~~

Para una muestra artificial externa, añadir --synthetic. El perfil por defecto para archivos es CASH. Para estudiar cortos se requiere --account BORROW_SIM. Ninguna opción permite cursar órdenes. La entrada es una lista JSON ordenada con una fila por vela de 15 minutos, sesiones regulares completas y consecutivas en XNYS. Usar como plantilla el original generado por la demostración en data/strategies/original. Los históricos diarios de fases anteriores carecen de esta resolución.

| Campo | Significado |
|---|---|
| symbol, kind | Un único símbolo de acción y tipo US_STOCK. Los índices y ETF solo sirven de contexto. |
| end, available | Cierre y disponibilidad en ISO 8601 con zona. Esta versión exige que coincidan. |
| open, high, low, close, volume | OHLCV en USD y acciones. Excluir períodos con suspensiones o cambios de escala sin resolver. |
| spy, sector, vix, breadth, corr | Cierres de SPY y ETF sectorial, VIX, amplitud entre 0 y 1 y correlación de mercado entre −1 y 1. Deben conocerse al cierre. |
| event, open_event | Exclusión por evento conocida al cierre y en la apertura de esa misma barra, respectivamente. La entrada usa el estado de apertura de la vela siguiente. |
| borrow, open_borrow | Instantáneas en cierre y apertura. Cada una contiene asof con zona, eligible y recall booleanos, shares entero y annual_rate como fracción anual. Para cortos se exige antigüedad de 0 a 15 minutos. |

La selección del activo, sincronización de referencias y calendario de eventos son responsabilidad del proveedor del panel. El simulador rechaza huecos y datos tardíos. No reconstruye un universo intradía desde los archivos diarios.

## Reglas experimentales

Todos los indicadores usan velas terminadas. El contexto registra la última sesión completa y el último bloque de 4 h completo anclado a la apertura. Se exige un bloque de 1 h completo de la sesión actual. El primer cálculo requiere 50 velas. El volumen relativo compara la misma franja de hasta 20 sesiones previas. Los datos diarios y de 4 h se conservan como contexto, sin imponer dirección.

- P-L y P-S requieren dirección horaria, fuerza o debilidad ante SPY y sector, EMA 50 y pendiente concordantes, retroceso con menor volumen y cierre que recupere o pierda el pivote previo. El stop queda un centavo más allá del extremo del retroceso. El plazo es de 16 velas.
- B-L y B-S exigen superar el extremo de las 20 velas anteriores, volumen relativo superior a 1,5 y fuerza relativa concordante. El stop queda 0,1 ATR dentro del rango. El plazo es de 8 velas.
- M-L y M-S requieren Z previo inferior a −2 o superior a 2 y recuperación hacia la media de 20 sin alcanzarla. Objetivo en la media congelada, stop a 1,5 ATR y plazo de 4 velas. El ATR usa la media simple de los últimos 14 rangos verdaderos.
- Para P y B el objetivo se fija a dos veces la distancia al stop desde el cierre de señal. La apertura siguiente puede cambiar la relación efectiva. La orden caduca si la apertura se desplaza más de medio ATR o si el precio de entrada queda fuera del plan.
- El agente 05 recalcula al cierre de cada vela. Un movimiento horario de SPY de al menos 0,2 % con sector concordante y amplitud de al menos 55 % o como máximo 45 % habilita continuación Long o Short. VIX inferior a 13 y movimiento menor a 0,1 % permiten rupturas. En rango solo se estudia reversión. Ambos modos vetan eventos y estrés (VIX de 30 o más, o de 25 o más con correlación mínima de 0,9).
- Las entradas se simulan en la primera apertura posterior. Cada lado incluye 5 puntos básicos de fricción y USD 0,05 de comisión. Los cortos pagan como mínimo un día de préstamo sobre base 360. Se revisa el préstamo al emitir la señal y en cada apertura. Si deja de estar disponible, se cubre la posición.
- Si una vela toca stop y objetivo se asume el stop. Los saltos adversos salen a la apertura con fricción. No hay posiciones nocturnas ni reinversión del producto de una venta corta. El drawdown se mide sobre saldos realizados.

## Auditoría y límites

El directorio data/strategies/reports contiene una carpeta por combinación de datos, código, reglas y perfil. report.json resume los resultados y hashes. context.json conserva los indicadores. Cada archivo de variante incluye decisiones y operaciones. signal_index y last_index son índices desde cero sobre el original. En trials.sqlite se registran las repeticiones y los fallos de evaluación.

Esta es una comparación técnica en modo RESEARCH. No incluye optimización de parámetros, pruebas de cartera, validación independiente sobre históricos intradía reservados, integración con bróker ni autorización real.
