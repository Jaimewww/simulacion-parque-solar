# 05 — Malla de capacidades, escenarios y piloto de 7.300 días

Definir la malla de capacidades evaluadas, armar el escenario por réplica con trayectoria común para todas las capacidades, calcular las métricas y ejecutar el piloto de 7.300 días que mide tiempo, consumo del generador y estabilidad de las estimaciones. Es la puerta que habilita la corrida de precisión.

## Resumen

Una réplica genera una única trayectoria de clima y demanda y la reutiliza para cada `K` de la malla, de modo que las diferencias entre capacidades no provengan del azar. Sobre esa base se calculan energía no servida acumulada, probabilidad de apagón, costo total esperado y `K*`. El piloto corre el horizonte completo de 20 años y reporta tiempo por réplica, consumo del LCG y comportamiento del mínimo; la corrida de precisión de 10.001 réplicas se planifica, no se ejecuta aquí.

## Alcance

- Escenario por réplica: rachas climáticas, irradiancia Beta, generación, demanda truncada.
- Malla de capacidades con `K = 0` incluida y regla de ampliación.
- Ejecución Monte Carlo por lotes con trayectoria común entre capacidades.
- Métricas: `Eᵣ(K)`, `Aᵣ(K)`, `Ĉ(K)`, `p̂(K)`, `SE(p̂)`, `K*`.
- Piloto de una réplica de 7.300 días por capacidad, con medición de tiempo y consumo.

**Fuera de alcance:** la corrida de precisión de 10.001 réplicas, el informe final, las conclusiones y cualquier afirmación sobre la capacidad óptima definitiva.

`generate_trajectory` toma el clima inicial del JSON, alterna rachas y aplica los mismos muestreadores con la fuente uniforme que se le pase. `preliminary_grid` devuelve cinco capacidades: 0, 0,5, 1, 1,5 y 2 veces `Kref`; si el déficit medio nublado es cero, la escala es `Ddet`. `run_monte_carlo` avisa si gana el borde superior. `run_with_expanding_grid` puede ampliar ese borde conservando los puntos previos: su fábrica debe volver a emitir las mismas réplicas, en el mismo orden, en cada evaluación.

## Entregables

| Ruta | Contenido |
| --- | --- |
| `src/solar_sim/escenarios.py` | Trayectoria diaria de clima, irradiancia, generación y demanda |
| `src/solar_sim/montecarlo.py` | Réplicas, trayectoria común, lotes y agregación por capacidad |
| `src/solar_sim/metricas.py` | Energía no servida media, probabilidad de apagón, error estándar, costo, `K*` |
| `tests/test_montecarlo.py` | Casos TC-01 a TC-10 |
| `config/experimento/piloto.json` | Configuración del piloto, con procedencia declarada |
| `results/piloto/` | Salidas del piloto; ignoradas por Git, no versionadas |

## Casos de prueba esperados

| Prueba | Qué se comprueba | Resultado esperado |
| --- | --- | --- |
| TC-01 | Trayectoria común | Para una réplica y tres capacidades, la secuencia de generación y demanda es idéntica; se compara un resumen estable de la trayectoria, no el objeto completo |
| TC-02 | Malla válida | Incluye `0`, es creciente y sin duplicados; un valor negativo produce error |
| TC-03 | `K = 0` | Energía no servida acumulada igual a la suma de déficits diarios y batería siempre en cero |
| TC-04 | Métricas de una réplica | `Ĉ(K) = cK · K + cENS · Eᵣ(K)` y `Aᵣ = 1` si y solo si `Eᵣ(K) > 0` |
| TC-05 | Agregación | `Ĉ(K)` promedia las réplicas con `1/n`; `p̂` es la proporción de réplicas con `Aᵣ = 1` |
| TC-06 | Reproducibilidad | Misma semilla maestra y misma configuración producen métricas idénticas; semilla distinta las cambia |
| TC-07 | Error estándar | `SE(p̂) = √(p̂(1 − p̂)/n)` coincide con el cálculo directo en un caso de prueba |
| TC-08 | `K*` | Es el argmin de `Ĉ(K)` sobre la malla; empate se resuelve por la capacidad menor, documentado |
| TC-09 | Regla de ampliación | Si el mínimo cae en el borde superior de la malla, la corrida falla con un error explícito que pide ampliar la malla |
| TC-10 | Independencia por réplica | Cada réplica usa un tramo o flujo propio; dos réplicas no comparten la misma secuencia |

## Piloto: puerta obligatoria antes de la precisión

| Medición | Cómo se obtiene | Uso |
| --- | --- | --- |
| Tiempo por réplica de 7.300 días | Cronometraje de la corrida del piloto | Estimar el costo de 10.001 réplicas y decidir si el número es alcanzable |
| Consumo del generador por réplica | Auditoría del issue 04 sobre la corrida real | Confirmar que el tramo asignado alcanza y que no hay solapamiento |
| Trayectoria común | Comprobación de TC-01 sobre las tres capacidades del piloto | Garantizar que las diferencias entre `K` son del balance, no del azar |
| Métricas por capacidad | `Ĉ(K)`, `Eᵣ(K)`, `p̂(K)` y `SE(p̂)` | Verificar que las definiciones son las del modelo y que los valores son interpretables |
| Posición del mínimo | `K*` respecto de los bordes de la malla | Decidir si la malla se amplía antes de la corrida de precisión |

El piloto usa `n = 1` réplica para el cronometraje y las comprobaciones de consistencia. `SE(p̂)` no tiene sentido con `n = 1`: se calcula y se reporta a partir de la corrida de precisión.

## Precisión planificada (no ejecutada aquí)

- `n > 0,25/0,005² = 10.000`, es decir `n = 10.001` réplicas independientes por capacidad.
- Unidad de análisis: la réplica completa de 7.300 días, no el día.
- Si el LCG no soporta el presupuesto, la corrida se ejecuta con PCG64 y flujos separados por réplica, con la decisión documentada.
- Si el tiempo no alcanza, se reportan las réplicas efectivamente ejecutadas y la precisión obtenida, sin presentarla como si fuera la planificada.
- La tolerancia experimental y el criterio de comparación entre modelos se fijan en esta fase, no antes.

## Criterios de aceptación

- [ ] Los casos TC-01 a TC-10 existen antes de la implementación y fallan por ausencia de las funciones.
- [ ] `python -m unittest discover -s tests` termina en verde.
- [ ] La trayectoria común está probada sobre al menos tres capacidades de la misma réplica.
- [ ] El piloto corrió el horizonte completo de 7.300 días y el tiempo observado queda registrado con el comando exacto y la configuración usada.
- [ ] El consumo del generador por réplica queda auditado y dentro del tramo asignado.
- [ ] Las métricas son las del modelo: mismo `Ĉ(K)`, misma definición de apagón, misma acumulación de energía no servida.
- [ ] El mínimo en el borde de la malla produce error explícito, no un `K*` reportado sin aviso.
- [ ] `results/` no se versiona y no hay artefactos de corrida en el pull request.
- [ ] El plan de la corrida de precisión queda escrito con `n`, criterio de independencia, semilla y decisión sobre el generador.

## Verificación

```bash
python -m pip install -e .
python -m unittest discover -s tests -v
python -m solar_sim --config config/experimento/piloto.json
```

El tercer comando se ajusta al punto de entrada real que defina el andamiaje; se registra el usado.

## Dueño y revisión

| Rol | Persona | Qué verifica |
| --- | --- | --- |
| Dueño | Martina | Malla, escenarios, piloto, métricas y plan de precisión |
| Revisor | Víctor | Que las métricas y el balance correspondan al modelo publicado |

## Dependencias

- Depende de `01` (balance), `02` (referencia determinística) y `04` (muestreadores y consumo auditado).
- Depende de `03` para la configuración experimental del piloto.
- Habilita la corrida de precisión y el informe.

## Notas

- El piloto no produce resultados del estudio: produce tiempos, consumos y comprobaciones de consistencia.
- El número de réplicas de la corrida de precisión es una cota estadística, no una promesa de plazo.
