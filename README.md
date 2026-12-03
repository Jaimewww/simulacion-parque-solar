# Dimensionamiento de un parque solar con baterías

Simulación Monte Carlo en Python para dimensionar la capacidad de almacenamiento de un parque solar que abastece a una planta industrial. El repositorio documenta casos sintéticos de verificación; no contiene datos reales de la planta, configuración definitiva ni resultados experimentales.

**Estado actual: balance diario, referencia determinística y módulo matemático compartido implementados.** El balance del PR #6 está integrado en `main`. Ivett confirmó los acuerdos del issue 02, incluida la semilla `20261202` exclusivamente para el contraste estadístico y el orden de integración PR #10 → PR #8. El PR #10 está preparado para revisión; la adaptación de los muestreadores y sus verificaciones posteriores corresponden al issue 04. Ver [verificación](docs/verificacion-deterministica.md) e [interfaces y acuerdos](docs/distribuciones-compartidas.md). Todavía no hay una ejecución Monte Carlo, configuración final ni resultados experimentales.

## Ruta rápida

1. Lee [`docs/modelo.md`](docs/modelo.md) para conocer ecuaciones, unidades y supuestos.
2. Revisa [`docs/roadmap.md`](docs/roadmap.md) para ver fases, entregables y puertas de control del trabajo de las cinco personas.
3. Consultá la [primera ronda en GitHub](https://github.com/Jaimewww/simulacion-parque-solar/issues) y sus [especificaciones versionadas](docs/issues/primera-ronda/).
4. Prepará el entorno local:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
python -m unittest discover -s tests -v
```

La suite compara el balance con los valores de las tablas III–V, versionados en `tests/fixtures/balance_cases.json`. Para reutilizarlo, importá `balance_day` o `balance_trajectory` desde `solar_sim.balance`. `balance_trajectory` devuelve los resultados diarios, la ENS total en kWh, el indicador de apagón y los costos en USD. Requiere una tolerancia de apagón explícita en kWh: se aplica a cada día y no modifica la ENS acumulada ni el costo.

La referencia se importa desde `solar_sim.deterministico`: calcula proporciones estacionarias, medias Beta, irradiancia ponderada, generación y demanda Normal truncada. `deterministic_trajectory` reutiliza `balance_trajectory`; `analytical_unserved_energy` contrasta su ENS con la fórmula analítica. El [ejemplo reproducible y la evidencia TDD](docs/verificacion-deterministica.md) usan únicamente datos sintéticos de verificación y biblioteca estándar.

Las funciones canónicas `standard_normal_pdf`, `standard_normal_cdf`, `beta_mean` y `beta_pdf` se importan desde `solar_sim.distribuciones`, un módulo neutral sin generadores ni dependencias externas. Los tres nombres que ya exponía `deterministico` siguen disponibles como importaciones de esas mismas funciones.

## Qué incluye el repositorio

| Ruta | Contenido | Estado |
| --- | --- | --- |
| `src/solar_sim/` | Paquete Python de la simulación | Balance y referencia determinística disponibles |
| `tests/` | Datos de verificación y pruebas `unittest` | Tablas III–V y TC-01–TC-07 determinísticos cubiertos |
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

Revisá el [issue #1: balance diario](https://github.com/Jaimewww/simulacion-parque-solar/issues/1) con la [especificación versionada](docs/issues/primera-ronda/01-balance-diario.md). La referencia determinística del [issue #2](https://github.com/Jaimewww/simulacion-parque-solar/issues/2) reutiliza este balance.
