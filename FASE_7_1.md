# Fase 7.1 · Correcciones de la auditoría de cierre

La rama fase-7-1-correcciones parte de d0c5389. Se contrastó con el [informe original](https://github.com/mariano0606s/Trading-Agent/blob/5f2b65ac601de21e701a765d580d7a374ec78743/cierre7/INFORME.md) en simulación interna. La [evidencia local](evidencia_7_1.json) recoge la salida del programa de contraste publicado, sin modificar ese programa.

## Hitos y pruebas de aceptación

| Hito | Implementación | Resultado reproducido |
|---|---|---|
| 1 · A02 · 8744940 | [Veto de ciclo](test_cycle_veto.py) | La intención contraria recibida por separado y la reapertura tras un error dejan la cantidad en cero. Ninguna llega al simulador. Se prueban dos escritores, reserva anterior, repetición, despacho, reinicio y restauración. |
| 2 · A07 · 91f34e8 | [Agenda y contexto](test_context_veto.py) | Una cita que caduca antes de su ventana registra invalid_context. La orden previa no se envía. Se retienen los fondos si el envío ya empezó y su resultado es desconocido. |
| 3 · A04 · 6ffa0bd | [Comisiones por ejecución](test_commitments.py) | Tras confirmar 110 centavos para la ejecución x quedan 6 devengados para y. El efectivo libre antes y después del segundo cargo es USD 9.498,84. Se prueban confirmaciones inversas, correcciones y el mínimo de liquidez. |
| 4 · A05 · c2fe253 | [Separación de datos](test_integrity.py) | Se rechaza el desplazamiento de 40 sesiones antes de simular. El registro marca REJECTED. Un fallo posterior del simulador queda como FAILED. Se prueba también la clave del propietario original. |
| 5 · A11 · 3cbebf9 | [Escáner](test_scanner.py) | SPY, spy y SPY con espacio final quedan excluidos de los candidatos. Las barras válidas siguen disponibles para calcular indicadores. Se verifican cambios de símbolo y fechas de vigencia. |

En Windows se aprobaron 229 pruebas, 28 más que en la fase 7. Se relacionaron los nuevos casos con R20, R13, R04, R11 y R10 en quality.py. La matriz registró 21 casos R y 29 controles T aprobados. T29 continúa excluido por ausencia de autorización y adaptador real. En diez restauraciones se conservaron la parada, las ejecuciones y los cargos. La mediana fue de 61 ms y el máximo de 67,2 ms en este equipo. La validación en Cloud de d0c5389 corresponde a la fase anterior.

## Decisiones y límites

- El reloj del libro es monotónico. El último corte conserva la huella de la solicitud y su veto fuera del contexto sustituible. Un reintento idéntico conserva el identificador y las actualizaciones posteriores. Una segunda petición distinta para el mismo corte invalida todo el lote. El productor debe entregar juntas las señales de cada corte. El bloqueo actúa antes del despacho y no revierte órdenes aceptadas.
- Una invalidación libera solo reservas sin ticket. La conciliación y la reanudación del operador no autorizan de nuevo un corte vetado. Se requiere un corte posterior válido. Los ensayos utilizan libros nuevos y copias generadas con esta versión. No se reconstruyen vetos perdidos por versiones anteriores.
- Se asigna el fijo a la primera ejecución de entrada en el orden del simulador y el variable según cantidad. La confirmación de cada cargo sustituye su propia estimación. Las salidas conservan el tratamiento de la fase 7.
- El manifiesto incluye huellas del activo y la referencia en desarrollo y en el tramo final. La investigación recalcula indicadores desde las filas y comprueba los intervalos en lab.sqlite antes de evaluar. Conservar el registro compartido y los originales. Los manifiestos antiguos sin la huella de desarrollo no permiten nuevos ensayos con esta interfaz. El control local no separa permisos de sistema operativo.
- El escáner normaliza símbolos y excluye identidades observadas como referencias hasta la fecha consultada. Para referencias históricas fuera del archivo de entrada se puede añadir a config.toml un intervalo por identidad, con inicio incluido y fin excluido. Ejemplo sintético con fechas entre comillas.

~~~toml
[[reference_intervals]]
asset_id = "REF-SIM"
start = "2024-01-01"
end = "2025-01-01"
~~~

El ejemplo no instala un catálogo de proveedor. La cobertura histórica sigue dependiendo de los datos aportados. No se habilita operación real ni paper externo.

## Reproducción

Con el entorno de Python del repositorio, ejecutar desde la raíz de la rama.

~~~powershell
.\.venv\Scripts\python.exe quality.py
.\.venv\Scripts\python.exe measure_recovery.py
.\.venv\Scripts\python.exe readiness.py
~~~

Para comparar con la auditoría original se necesita el commit publicado de la rama auditoria-cierre-fase-7. El siguiente bloque lee el programa fijado en Git y compara su salida con la evidencia de esta versión. Las cantidades monetarias del JSON están en centavos de USD. En recovery la cantidad reserved representa acciones.

~~~powershell
git fetch origin auditoria-cierre-fase-7
@'
import json, pathlib, subprocess, sys
spec = "5f2b65ac601de21e701a765d580d7a374ec78743:cierre7/contraste.py"
src = subprocess.check_output(["git", "show", spec])
raw = subprocess.check_output([sys.executable, "-X", "utf8", "-"], input=src)
if json.loads(raw) != json.loads(pathlib.Path("evidencia_7_1.json").read_bytes()):
    raise SystemExit("El contraste difiere de la evidencia guardada")
print("Contraste reproducido")
'@ | .\.venv\Scripts\python.exe -
~~~
