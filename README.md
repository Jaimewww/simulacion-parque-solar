# Dimensionamiento de un parque solar con baterías

Simulación Monte Carlo en Python para dimensionar la capacidad de almacenamiento de un parque solar que abastece a una planta industrial. El repositorio documenta casos sintéticos de verificación; no contiene datos reales de la planta, configuración definitiva ni resultados experimentales.

**Estado actual: documentación y andamiaje.** Todavía no existe una simulación ejecutable, no hay configuración final y no hay resultados. Lo primero que se implementa es el balance diario con sus pruebas, a partir de los casos de verificación ya definidos.

## Ruta rápida

1. Lee [`docs/modelo.md`](docs/modelo.md) para conocer ecuaciones, unidades y supuestos.
2. Revisa [`docs/roadmap.md`](docs/roadmap.md) para ver fases, entregables y puertas de control del trabajo de las cinco personas.
3. Consultá la [primera ronda en GitHub](https://github.com/Jaimewww/simulacion-parque-solar/issues) y sus [especificaciones versionadas](docs/issues/primera-ronda/).
4. Prepará el entorno local:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
python -c 'import solar_sim'
```

El último comando comprueba la instalación, no la simulación. Los datos de prueba ya están en `tests/fixtures/balance_cases.json`; el primer PR agregará las aserciones con `unittest`.

## Qué incluye el repositorio

| Ruta | Contenido | Estado |
| --- | --- | --- |
| `src/solar_sim/` | Paquete Python de la simulación | Instalación lista; sin lógica del modelo |
| `tests/` | Datos de verificación y futuras pruebas `unittest` | Casos III–V disponibles; aserciones pendientes |
| `config/` | Configuración declarativa y diccionario de datos | Convenciones definidas en [`config/README.md`](config/README.md); sin configuración final |
| `docs/` | Modelo, roadmap, issues y reporte de referencia | En revisión |
| `results/` | Artefactos de ejecuciones | Se ignora por Git; nada de resultados versionado |
| `pyproject.toml` | Instalación editable con setuptools | Listo |

Requisitos: **Python 3.10 o superior**. El paquete se instala en modo editable con **setuptools** y **no declara dependencias de ejecución** mientras no se implementen módulos que las necesiten (NumPy y Matplotlib se incorporan recién cuando el código las use). Las pruebas usan `unittest` de la biblioteca estándar.

## Documentos clave

| Documento | Para qué sirve |
| --- | --- |
| [`docs/modelo.md`](docs/modelo.md) | Resumen del modelo: variables, balance, energía no servida, costo, referencia determinística, muestreo y precisión |
| [`docs/roadmap.md`](docs/roadmap.md) | Plan de cinco integrantes con fases, dependencias y puertas de control |
| [`docs/issues/primera-ronda/`](docs/issues/primera-ronda/) | Cuerpos de los cinco issues de la primera ronda, en orden |
| [`config/README.md`](config/README.md) | Diccionario de datos, configuración de prueba frente a configuración de experimento y reglas de procedencia |
| [`docs/informe-referencia.md`](docs/informe-referencia.md) | Copia pública del informe de referencia (sin datos privados) |
| [`CONTRIBUTING.md`](CONTRIBUTING.md) | Flujo de issue, rama y pull request, más criterios de revisión |

## Equipo y responsabilidades

| Integrante | Responsabilidad |
| --- | --- |
| Jaime | Simulador y repositorio: balance, ejecución Monte Carlo, exportación, integración de contribuciones |
| Víctor | Modelo matemático y verificación: balance, unidades, condiciones iniciales, referencia determinística |
| Doménica | Antecedentes y datos: procedencia de parámetros, configuración y diccionario de datos |
| Ivett | Muestreo y evaluación: LCG, transformada inversa, aceptación-rechazo, contraste con PCG64 |
| Martina | Experimentos y análisis: malla de capacidades, escenarios, piloto, corrida final, tablas y gráficas |

El repo se trabaja con un issue y una rama por tarea. Cada pull request incluye el comando ejecutado, las pruebas y un ejemplo reproducible, y lo revisa otra persona del equipo. Ver [`CONTRIBUTING.md`](CONTRIBUTING.md).

## Reglas que no se negocian

- **Sin parámetros inventados.** Todo parámetro sale de una fuente declarada o de un supuesto sintético explícito; la procedencia se registra en [`config/README.md`](config/README.md).
- **Sin resultados definitivos.** No hay corrida final, ni capacidad óptima, ni tablas de resultados todavía.
- **Sin datos privados.** El repositorio público no contiene datos de la planta, documentos compartidos internos ni PDFs de terceros.
- **Unidades explícitas.** Energía en kWh, costos en USD y costos unitarios en USD/kWh; toda magnitud publicada lleva unidad.
- **Verificación antes de experimentar.** Los casos manuales de las Tablas III, IV y V se reproducen con pruebas automáticas antes de ejecutar simulaciones experimentales.

## Siguiente paso

Empezá por el [issue #1: balance diario](https://github.com/Jaimewww/simulacion-parque-solar/issues/1). Usá los datos de las Tablas III, IV y V para escribir pruebas que fallen primero y pasen después de implementar `src/solar_sim/balance.py`. La [especificación versionada](docs/issues/primera-ronda/01-balance-diario.md) detalla los resultados esperados.
