# Dimensionamiento de un parque solar con baterías

Simulación Monte Carlo en Python para dimensionar la capacidad de almacenamiento de un parque solar que abastece a una planta industrial. El repositorio documenta casos sintéticos de verificación; no contiene datos reales de la planta, configuración definitiva ni resultados experimentales.

**Estado actual:** el simulador incluye el balance diario, la referencia determinística, el piloto con LCG y la corrida de precisión con PCG64. Las ejecuciones de verificación usan únicamente datos sintéticos. El escenario sintético base ya tiene una configuración aprobada, pero aún no se ha ejecutado como estudio. No representa mediciones de una planta real.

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

## Ejecutar el estudio

Ejecuta primero la suite de la ruta rápida: valida los costos de USD 20.000 y USD 14.000 en los casos manuales, además de la ENS determinística de 20 kWh. Usa un directorio nuevo para cada corrida; el programa no sobrescribe informes previos.

### Verificación sintética reproducible

Desde la raíz, con el paquete instalado, deriva una configuración de prueba de 7.300 días. No la uses como entrada experimental.

```bash
mkdir -p results
python - <<'PY'
import json
from pathlib import Path

config = json.loads(Path('config/prueba/balance.json').read_text(encoding='utf-8'))
config.update(horizonte_dias=7300, replicas=4)
config['procedencia']['horizonte_dias']['justificacion'] = 'Horizonte completo de la prueba sintética.'
config['procedencia']['replicas']['justificacion'] = 'Verificación sintética del modo PCG64; no estima la precisión del estudio.'
Path('results/verificacion-estudio.json').write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding='utf-8')
PY
python -m solar_sim pilot --config results/verificacion-estudio.json --output results/verificacion-lcg
python -m solar_sim precision --config results/verificacion-estudio.json --output results/verificacion-pcg64 --replica-limit 2
```

### Estudio con parámetros aprobados

La entrada aprobada está en [`config/experimento/escenario-sintetico-base.json`](config/experimento/escenario-sintetico-base.json). Sus valores son supuestos del escenario sintético o derivados de la metodología, no datos de una planta. Conserva una copia de la entrada realmente usada. `config/experimento/piloto.json` sigue disponible como plantilla para otros estudios. El horizonte experimental es de 7.300 días y `malla_k` debe registrar los cinco puntos calculados: `0`, `0,5Kref`, `Kref`, `1,5Kref` y `2Kref` (escala `Ddet` si `Kref = 0`). Si los puntos no coinciden, el programa indica la malla calculada sin ejecutar la simulación. La plantilla con entradas pendientes no es ejecutable.

```bash
python -m solar_sim pilot --config config/experimento/escenario-sintetico-base.json --output results/piloto
python -m solar_sim precision --config config/experimento/escenario-sintetico-base.json --output results/precision
```

El piloto prueba una sola trayectoria LCG y su repetibilidad. La precisión usa PCG64 con un flujo por réplica. Configura al menos **10.001 réplicas** para que la cota conservadora sea estrictamente menor a `0,005`. Si el tiempo obliga a reducir el número, registra `--replica-limit`, `n` efectivo y la cota alcanzada. Los dos modelos se evalúan sobre la misma malla final. Si el mínimo sigue en el extremo superior cuando se agota la ampliación, no se reporta un óptimo.

| Archivo | Contenido |
| --- | --- |
| `capacidades.csv` | ENS y costos de ambos modelos, `p̂`, error estándar, cota conservadora, réplicas, capacidad seleccionada y fracción media de días con ENS sobre el umbral |
| `ens.svg`, `costo.svg` | Curvas comparativas por capacidad |
| `resumen.json` | Comando, generador, semilla, horizonte, tiempo, réplicas efectivas y capacidad seleccionada |
| `configuracion.json` | Copia de los parámetros y su procedencia |

`deficit_day_fraction` promedia entre réplicas la fracción de días con `ENSₜ > ε`, donde el escenario base usa `ε = 10⁻⁶ kWh`. Es distinto de `p̂`, la proporción de réplicas con al menos un apagón. El error estándar de la fracción se estima entre réplicas y no se reporta con una sola réplica.

Para reproducir el estudio registra también el commit (`git rev-parse HEAD`). Las conclusiones aplican solo al escenario documentado y a la malla evaluada. El paso diario no identifica cortes intradiarios y el costo excluye descuento financiero, reposición y degradación.

## Qué incluye el repositorio

| Ruta | Contenido | Estado |
| --- | --- | --- |
| `src/solar_sim/` | Paquete Python de la simulación | Balance, referencia, piloto, precisión y exportación |
| `tests/` | Datos de verificación y pruebas `unittest` | Tablas III–V y TC-01–TC-07 determinísticos cubiertos |
| `config/` | Configuración declarativa y diccionario de datos | Convenciones definidas en [`config/README.md`](config/README.md); sin configuración final |
| `docs/` | Modelo, roadmap, issues y reporte de referencia | En revisión |
| `results/` | Artefactos de ejecuciones | Se ignora por Git; nada de resultados versionado |
| `pyproject.toml` | Instalación editable con setuptools | Listo |

Requisitos: **Python 3.10 o superior** y **NumPy 1.24 o superior** para PCG64. El paquete se instala en modo editable con **setuptools**. Las pruebas usan `unittest` y las gráficas SVG no requieren Matplotlib.

## Documentos clave

| Documento | Para qué sirve |
| --- | --- |
| [`docs/modelo.md`](docs/modelo.md) | Resumen del modelo: variables, balance, energía no servida, costo, referencia determinística, muestreo y precisión |
| [`docs/roadmap.md`](docs/roadmap.md) | Plan de cinco integrantes con fases, dependencias y puertas de control |
| [`docs/issues/primera-ronda/`](docs/issues/primera-ronda/) | Cuerpos de los cinco issues de la primera ronda, en orden |
| [`config/README.md`](config/README.md) | Diccionario de datos, configuración de prueba frente a configuración de experimento y reglas de procedencia |
| [`docs/informe-referencia.md`](docs/informe-referencia.md) | Copia pública del informe de referencia (sin datos privados) |
| [`docs/resultados-estudio.md`](docs/resultados-estudio.md) | Resultados del escenario sintético base: capacidad de menor costo, precisión alcanzada y análisis |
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
- **Sin resultados definitivos.** Las salidas sintéticas no establecen la capacidad óptima del caso industrial.
- **Sin datos privados.** El repositorio público no contiene datos de la planta, documentos compartidos internos ni PDFs de terceros.
- **Unidades explícitas.** Energía en kWh, costos en USD y costos unitarios en USD/kWh; toda magnitud publicada lleva unidad.
- **Verificación antes de experimentar.** Los casos manuales de las Tablas III, IV y V se reproducen con pruebas automáticas antes de ejecutar simulaciones experimentales.

## Siguiente paso

Una vez aprobados los parámetros, ejecuta el piloto y registra sus resultados y el comando en el [issue #5](https://github.com/Jaimewww/simulacion-parque-solar/issues/5) antes de programar la corrida de precisión.
