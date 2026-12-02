# Roadmap de la primera entrega

Plan de trabajo de las cinco personas del equipo para llegar, sin inventar parámetros ni resultados, desde el repositorio vacío hasta un informe con simulación verificada, piloto medido y corrida de precisión.

**Estado:** fase 0 en curso. No hay configuración final, ni corrida experimental, ni resultados. Los issues de la primera ronda están en [`issues/primera-ronda/`](issues/primera-ronda/) y todavía no tienen número de issue asignado: se identifican con IDs lógicos `01`–`05`.

## Ruta rápida

1. Cerrar la fase 0: estructura mínima, instalación editable y suite vacía que corre.
2. Ejecutar la primera ronda en orden: `01` → `02` y `03` → `04` → `05`.
3. Pasar las puertas de la fase 4 antes de gastar tiempo de cómputo: piloto de 7.300 días, trayectoria común entre capacidades, métricas definidas, presupuesto del LCG.
4. Ejecutar la corrida de precisión de 10.001 réplicas independientes y redactar el informe.

## Fases y puertas

| Fase | Objetivo | Entregable | Puerta de salida |
| --- | --- | --- | --- |
| 0. Andamiaje | Repositorio listo para contribuir | `pyproject.toml` con setuptools, paquete `src/solar_sim`, `tests/`, `config/`, `results/` ignorado, instalación editable funcionando | `python -m pip install -e .` y `python -m unittest discover -s tests` terminan sin error |
| 1. Balance | Reproducir el balance diario de la batería | `src/solar_sim/balance.py` y pruebas de las Tablas III, IV y V | Las tres tablas se reproducen con tolerancia absoluta `1e-9`; ningún `Bₜ` sale de `[0, K]` |
| 2. Referencia determinística | Tener una cota analítica contra la cual comparar el estocástico | `src/solar_sim/deterministico.py` con proporciones estacionarias, generación media ponderada, demanda media truncada y `Edet(K)` | La configuración sintética de medias reproduce `wd`, `wn`, `Ī`, `Gdet`, `Ddet` y `A = 0` |
| 3. Configuración y procedencia | Todo parámetro con fuente y unidad | Archivos de configuración de prueba y de experimento, diccionario de datos y tabla de procedencia | Ningún parámetro sin procedencia declarada; sin datos privados en el repositorio público |
| 4. Muestreo | Generadores y distribuciones listos y medidos | LCG, transformada inversa, aceptación-rechazo, demanda truncada, contraste con PCG64 | Consumo del LCG auditado; calidad documentada; contraste con PCG64 reportado (el diagnóstico completo puede diferirse) |
| 5. Escenarios y piloto | Corrida corta que mide costo, tiempo y consumo real | Malla de capacidades, escenarios por réplica y salidas agregadas | Piloto de 7.300 días por réplica ejecutado y cronometrado; trayectoria común entre capacidades de la misma réplica; métricas definidas |
| 6. Corrida de precisión | Estimar `P(apagón)` con error estándar menor a 0,005 | Corrida de 10.001 réplicas independientes por capacidad (sujeta a la puerta de tiempo) | Réplicas independientes verificadas, `SE(p̂)` reportado, número de réplicas ejecutadas declarado |
| 7. Informe | Comunicar resultados y decisiones | Informe, tablas, gráficas y diapositivas con las mismas ecuaciones del modelo | Ecuaciones de generación, batería, ENS, costo y definición de apagón idénticas en código, informe y presentación |

## Las seis puertas que ordenan el trabajo

| Puerta | Qué se comprueba | Quién la cierra |
| --- | --- | --- |
| Piloto de 7.300 días | Una réplica completa del horizonte corre de punta a punta y se mide su tiempo y consumo del generador | Martina con Jaime |
| Rutas comunes entre `K` | Dentro de una réplica, todas las capacidades evaluadas consumen la misma trayectoria de clima y demanda | Jaime con Ivett |
| Métricas | Costo total esperado, energía no servida media, probabilidad de apagón y `K*` calculados con la misma definición | Víctor con Martina |
| Consumo del LCG | Extracciones por réplica dentro del tramo asignado, sin solapamiento de tramos | Ivett |
| Precisión de 10.001 réplicas | `n > 0,25/0,005²` y réplicas independientes; si no se alcanza el número, se reporta la precisión obtenida | Martina con Doménica |
| Informe | Cifras trazables a una corrida identificable, con configuración y semilla declaradas | Todo el equipo |

## Orden de la primera ronda

| ID | Issue | Dueño | Revisión | Depende de |
| --- | --- | --- | --- | --- |
| 01 | Balance diario y pruebas de las Tablas III, IV y V | Jaime | Víctor | Ninguna (primer PR) |
| 02 | Referencia determinística: medias estacionarias y truncada | Víctor | Ivett | `01` |
| 03 | Configuración y procedencia de parámetros | Doménica | Víctor | Ninguna |
| 04 | LCG, muestreadores y diagnóstico frente a PCG64 | Ivett | Jaime | `03` (semilla y parámetros) |
| 05 | Malla de capacidades y escenarios del piloto | Martina | Víctor | `01`, `02`, `04` |

`02` y `03` no comparten código, así que pueden avanzar en paralelo. `05` no arranca su corrida hasta que `04` tenga el consumo del generador auditado.

## Módulos objetivo

Propuesta de organización del paquete; el nombre exacto se confirma en el pull request de cada issue.

| Módulo | Responsabilidad | Issue |
| --- | --- | --- |
| `src/solar_sim/balance.py` | Un paso diario y el acumulado de energía no servida | 01 |
| `src/solar_sim/deterministico.py` | Proporciones estacionarias, medias ponderadas y `Edet(K)` | 02 |
| `src/solar_sim/configuracion.py` | Lectura y validación de configuración declarativa | 03 |
| `src/solar_sim/rng.py` | LCG, tramos de secuencia y contraste con PCG64 | 04 |
| `src/solar_sim/muestreo.py` | Transformada inversa, aceptación-rechazo y demanda truncada | 04 |
| `src/solar_sim/escenarios.py` | Rachas climáticas e irradiancia por día | 04 / 05 |
| `src/solar_sim/montecarlo.py` | Réplicas, trayectoria común y agregación por capacidad | 05 |
| `src/solar_sim/metricas.py` | Costo total, ENS media, probabilidad de apagón y `K*` | 05 |

## Qué queda fuera de esta entrega

- Estimación de cortes dentro del día, degradación de batería, potencia instantánea de carga y descarga, y reemplazo de equipos.
- Validación empírica con datos de una planta real: el trabajo es verificación de la implementación con parámetros sintéticos declarados.
- Solvers, aprendizaje automático, viento y modelos de falla y reparación.
- Publicación de datos privados, documentos internos compartidos o material bibliográfico.

## Riesgos abiertos

| Riesgo | Efecto | Mitigación acordada |
| --- | --- | --- |
| El LCG didáctico tiene período corto y tramos que no garantizan independencia | La corrida de precisión puede no ser defendible con LCG | Contrastar con PCG64 y ejecutar la corrida de precisión con flujos separados por réplica si el LCG no alcanza |
| 10.001 réplicas por capacidad implican ~73 millones de días por capacidad | El tiempo puede exceder el plazo de la materia | Medir en el piloto; si no se alcanza, reportar las réplicas ejecutadas y la precisión obtenida |
| Sin datos reales de la planta | El resultado no es un dimensionamiento definitivo | Declararlo como estudio con parámetros sintéticos y evaluar escenarios con rachas nubladas más largas |
| Mínimo en el borde superior de la malla | `K*` reportado sin sentido | Ampliar la malla antes de reportar |

## Siguiente paso

Abrir el issue 01: [`issues/primera-ronda/01-balance-diario.md`](issues/primera-ronda/01-balance-diario.md).
