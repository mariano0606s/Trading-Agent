# Fase 2 · Laboratorio diario

El criterio técnico de esta fase es reproducir un resultado desde el archivo original y bloquear una señal que emplea información futura. La hipótesis de control sirve para ejercitar los tres agentes. Las seis variantes del sistema corresponden a la fase 3.

## Reproducir el ensayo

Desde la raíz, con las dependencias del [README](README.md) instaladas, ejecutar en PowerShell.

~~~powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe lab.py --demo
.\.venv\Scripts\python.exe lab.py --demo
~~~

Cada ejecución imprime la ruta del informe y su SHA-256. Ambos deben coincidir al repetir con los mismos datos, código y dependencias. Se registra un intento por ejecución aunque el informe sea el mismo.

El ejemplo incluye 200 sesiones de dos instrumentos ficticios. SIM es el activo y SPY_SIM la referencia. La ventana final contiene 40 sesiones, 18 operaciones y una pérdida simulada de USD 3,51. El dictamen esperado es INSUFFICIENT_EVIDENCE. Estos valores permiten comprobar la instalación y carecen de valor predictivo.

## Hitos verificables

| Hito | Evidencia | Condición |
|---|---|---|
| 1. Protocolo | test_protocol.py | Desarrollo, validación y reserva final sin intersección. |
| 2. Agente 06 | test_quant.py | Las variables históricas se mantienen al añadir filas futuras. Los huecos y retrasos bloquean el cálculo. |
| 3. Agente 13 | test_research.py | Costos, saldo, falta de liquidez y registro de intentos fallidos. El agente solo recibe barras de desarrollo y validación. |
| 4. Agente 14 | test_independent.py | Detectar un indicador adelantado una sesión aunque mantenga su fecha original. Rechazar cambios al protocolo congelado. |
| 5. Reproducción | test_lab.py | Obtener el mismo informe desde la copia original, conservar ambos intentos y detectar cambios en el archivo. |

## Usar un histórico

~~~powershell
.\.venv\Scripts\python.exe lab.py --input data/panel.parquet --asset ID01 --benchmark SPY --source proveedor-v1 --cutoff 2024-12-31T16:10:00-05:00
~~~

Usar los identificadores estables asset_id del [contrato de la fase 1](README.md). El archivo debe terminar en el corte e incluir al menos 100 sesiones XNYS consecutivas y sincronizadas del activo y la referencia, ambos activos durante el período. Añadir --synthetic para un conjunto artificial externo. El ejemplo de 21 sesiones del escáner no alcanza para este ensayo. Los agentes 01 y 02 vuelven a importar y validar los datos. El agente 03 no preselecciona retrospectivamente los instrumentos.

### Convenciones de esta primera versión

- El agente 06 calcula variables al cierre más diez minutos. Usa 50 sesiones de calentamiento, cierres ajustados para retornos, referencia sincronizada, EMA 50, ATR 14, volumen relativo, ROC, dispersión, beta, correlación y spread. Una dispersión nula deja sin definir las métricas afectadas.
- El protocolo fija 60 % de desarrollo, 20 % de validación con dos tramos consecutivos y 20 % de reserva. Los dos tramos usan historia expansiva para indicadores. El control tiene parámetros fijos y no entrena un modelo. Cada tramo comienza con USD 10.000 y termina sin posiciones abiertas.
- Si el retorno diario menos el de la referencia es positivo, el control simula una acción larga en la apertura siguiente y su venta al cierre. Usa precios negociables, 5 puntos básicos por lado para fricción y USD 0,05 de comisión por lado. Requiere saldo y al menos 100 acciones de volumen previo. Estos son supuestos experimentales, no tarifas de un bróker.
- El agente 14 reconstruye las variables, contrasta el retorno relativo mediante una fórmula separada, compara el registro de operaciones de cada ventana y concilia el resultado neto. Comparte el simulador con el agente 13. La separación es lógica dentro del proceso y no ofrece aislamiento de permisos entre usuarios.
- Se prueban costos de 1,5 y 2 veces, retraso de una sesión, ausencia de liquidez, entrada adversa del 2 % y umbrales vecinos de ±0,001. El intervalo del 95 % para la media diaria usa 1.000 remuestreos de bloques de cinco sesiones con semilla fija.
- El Sharpe emplea 252 sesiones y tasa de referencia cero. La exposición es la fracción de sesiones con operación. El benchmark mide el retorno ajustado de mantener la referencia, con exposición distinta. Las métricas indefinidas aparecen como null.
- El ensayo sintético o con menos de 100 operaciones devuelve INSUFFICIENT_EVIDENCE. Con evidencia suficiente se devuelve REJECTED si fallan los filtros o REVIEW_REQUIRED si procede revisión. Ningún resultado autoriza operar. El laboratorio no modela aún cortos, ejecución intradía detallada, liquidaciones ni cartera multiactivo.

### Archivos de auditoría

La carpeta predeterminada es data/lab. El archivo lab.sqlite guarda trials, reserved y evaluations. La reserva vincula el tramo final de un activo con el primer protocolo que lo evaluó en esa base. Un cambio de protocolo exige datos de prueba nuevos. Este control solo cubre el mismo conjunto identificado dentro de la misma base. Conservar la base entre ensayos.

En reports, cada carpeta contiene signals.json y report.json. El manifiesto identifica el original, el código, la configuración, las sesiones y los límites de las ventanas. Los índices empiezan en cero y excluyen el límite superior. El campo execution_row señala la fila del archivo original. Los datos generados quedan fuera de Git.
