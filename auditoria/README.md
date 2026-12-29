# Paquete reproducible · Auditoría Trading Agent

[Dictamen y hallazgos](INFORME.md) · [Matriz de las 30 pruebas](aceptacion.md) · [Roadmap propuesto](ROADMAP.md)

La auditoría toma como referencia Trading_Agent_Configuracion_Final.md, secciones 1 a 11, SHA-256 337df2b39a3666162c971b3c8edd5a7f7f1e63b69bcb693b4b7f8b79017f112e. El documento de diseño permanece en la carpeta original del usuario. La evidencia se obtuvo en Windows el 28 de diciembre de 2026 con Python 3.12.16, pytest 9.2.0 y coverage 7.18.1 sobre el commit 0f411da6b9bf36561497d4dab8dd347654ad5611.

## Reproducción

Ejecutar desde la raíz de la rama de auditoría en PowerShell con el entorno virtual del [proyecto](../README.md). Los scripts usan datos sintéticos y carpetas temporales. No utilizan cuentas ni credenciales. Mantener habilitadas las aserciones de Python.

~~~powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m auditoria.comprobar
.\.venv\Scripts\python.exe -m auditoria.secuencias
.\.venv\Scripts\python.exe -m auditoria.medir
~~~

- [comprobar.py](comprobar.py) devuelve [casos.json](casos.json). Un valor cumple=false documenta la diferencia entre una expectativa de control y el resultado. No es un error al ejecutar el script. R01, R02 y R03 distinguen la pérdida de una parada, el bloqueo preventivo correcto y la falta de reconstrucción de títulos. R09 y R18 evalúan extensiones a comportamientos simplificados o manuales.
- [secuencias.py](secuencias.py) devuelve [secuencias.json](secuencias.json). Semilla 20261228, una acción ficticia en lotes de hasta cinco títulos por ciclo, ejecuciones duplicadas, ajustes de precio, comisiones, cancelaciones y venta con liquidación. Los 50 recorridos son Cash y 25 incluyen timeout. Se añaden 10 repeticiones del caso T03 con dos solicitudes por repetición.
- [medir.py](medir.py) devuelve [mediciones.json](mediciones.json). Dos procesos nuevos por configuración. Se compara el resumen report.json, no los bytes de bases SQLite. Solo los hashes y la estructura de resultados deben repetirse en el mismo entorno. Los tiempos dependen del equipo.
- [cobertura.txt](cobertura.txt) contiene las líneas y ramas de los 34 módulos originales. Se midió únicamente la suite inicial. Los casos adicionales no se sumaron a la cobertura. El paquete coverage se instaló en una carpeta separada, fuera del repositorio.

Para repetir la medición de cobertura sin modificar las dependencias del proyecto, usar una ruta de herramientas separada.

~~~powershell
.\.venv\Scripts\python.exe -m pip install --target ..\audit-tools-0f411da coverage==7.18.1
$env:PYTHONPATH=(Resolve-Path ..\audit-tools-0f411da).Path
$env:COVERAGE_FILE=Join-Path $env:PYTHONPATH '.coverage'
.\.venv\Scripts\python.exe -m coverage run --branch --source=. --omit="test_*,*/.venv/*,*/auditoria/*" -m pytest -q
.\.venv\Scripts\python.exe -m coverage report --precision=1
~~~

Las expectativas del paquete son pruebas de auditoría. Para la siguiente iteración conviene convertir los contraejemplos en pruebas que fallen antes de la corrección y pasen después. Las correcciones funcionales quedan fuera de esta rama.
