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
| TC-04 | Métricas de una réplica | `Ĉ(K) = cK · K + cENS · Eᵣ(K)` y `Aᵣ = 1` si algún `ENSₜ > ε`. Con `ε = 0`, esto equivale a `Eᵣ(K) > 0`. Toda la ENS diaria se incluye en el acumulado y en el costo. |
| TC-05 | Agregación | `Ĉ(K)` promedia las réplicas con `1/n`; `p̂` es la proporción de réplicas con `Aᵣ = 1` |
| TC-06 | Reproducibilidad | Misma semilla maestra y misma configuración producen métricas idénticas; semilla distinta las cambia |
| TC-07 | Error estándar | `SE(p̂) = √(p̂(1 − p̂)/n)` coincide con el cálculo directo en un caso de prueba |
| TC-08 | `K*` | Es el argmin de `Ĉ(K)` sobre la malla; empate se resuelve por la capacidad menor, documentado |
| TC-09 | Regla de ampliación | Si el mínimo cae en el borde superior de la malla, la corrida falla con un error explícito que pide ampliar la malla |
| TC-10 | Separación por réplica | Los tramos asignados del LCG tienen estados iniciales separados por el presupuesto y las extracciones de cada réplica quedan dentro de su tramo. |

## Piloto: puerta obligatoria antes de la precisión

| Medición | Cómo se obtiene | Uso |
| --- | --- | --- |
| Tiempo por réplica de 7.300 días | Cronometraje de la corrida del piloto | Estimar el costo de 10.001 réplicas y decidir si el número es alcanzable |
| Consumo del generador por réplica | Auditoría del issue 04 sobre la corrida real | Confirmar que el tramo asignado alcanza y que no hay solapamiento |
| Trayectoria común | Comprobación de TC-01 sobre al menos tres capacidades | Garantizar que las diferencias entre `K` son del balance, no del azar |
| Métricas por capacidad | `Ĉ(K)`, `Eᵣ(K)`, `p̂(K)` y `SE(p̂)` | Verificar que las definiciones son las del modelo y que los valores son interpretables |
| Posición del mínimo | `K*` respecto de los bordes de la malla | Decidir si la malla se amplía antes de la corrida de precisión |

El piloto usa `n = 1` réplica para el cronometraje y las comprobaciones de consistencia. `SE(p̂)` no tiene sentido con `n = 1`: se calcula y se reporta a partir de la corrida de precisión.

## Configuración y comando del piloto

La [plantilla experimental](../../../config/experimento/piloto.json) declara `horizonte_dias = 7300` y `replicas = 1`. Quedan pendientes la malla, `s0`, las eficiencias, la generación máxima, los costos, los parámetros climáticos y de demanda y la semilla maestra del piloto. Cada valor requiere fuente, unidad, justificación y estado `vigente`. La semilla `20261202` está reservada a las pruebas de verificación.

Con las entradas aprobadas se puede obtener la propuesta preliminar mediante este comando.

```bash
python -m solar_sim.montecarlo --config config/experimento/piloto.json --proponer-malla
```

La propuesta se imprime como una lista JSON. Usa `δn = máx(Ddet − Ḡn, 0)` y `Kref = δn/(pn · ηd)`, con la demanda media truncada `Ddet` y la generación media del régimen nublado `Ḡn`. La implementación usa nueve puntos de `0` a `2S` con paso `S/4`, donde `S = Kref` si hay déficit entre medias y `S = Ddet` cuando `Kref = 0`. El equipo decidirá entre cinco y nueve puntos. La lista aprobada se registra en `malla_k`; el comando de propuesta deja intacto el archivo de configuración. Las definiciones y el ejemplo sintético están en el [modelo](../../modelo.md).

Con la configuración completa, sustituye los tres marcadores por los valores aprobados.

```bash
python -m solar_sim.montecarlo --config config/experimento/piloto.json --regimen-inicial REGIMEN_APROBADO --tolerancia-apagon-kwh TOLERANCIA_APROBADA --presupuesto-lcg PRESUPUESTO_APROBADO --salida results/piloto/resumen.json
```

| Argumento | Valor para el piloto |
| --- | --- |
| `--config` | Ruta del JSON experimental. Incluye la semilla maestra y la malla aprobada. |
| `--regimen-inicial` | Régimen inicial aprobado, `despejado` o `nublado`. |
| `--tolerancia-apagon-kwh` | Umbral diario experimental `ε ≥ 0`, en kWh. El apagón se activa si algún `ENSₜ` supera este umbral. |
| `--presupuesto-lcg` | Entero positivo aprobado de extracciones por réplica, dentro del período del generador. |
| `--salida` | Ruta del reporte JSON. El valor predeterminado es `results/piloto/resumen.json`. |

## Reporte y gráficas

El reporte se escribe como JSON UTF-8. Cada fila de `metricas_por_capacidad` corresponde a una capacidad de `malla_k`.

| Campo | Contenido |
| --- | --- |
| `configuracion`, `comando_argv`, `regimen_inicial`, `tolerancia_apagon_kwh` | Configuración con procedencia, comando y argumentos usados. |
| `tiempo_segundos` | Tiempo de la única réplica, incluyendo generación, balance y agregación para toda la malla. La escritura del reporte queda fuera de esta medición. |
| `lcg`, `auditoria_por_replica` | Constantes `m`, `a` y `c`, estados inicial y final, extracciones consumidas, presupuesto asignado y huella SHA-256 de la generación y demanda comunes. |
| `metricas_por_capacidad` | `capacity_kwh`, `replicas`, `mean_unserved_kwh`, `outage_probability`, `outage_standard_error`, `total_cost_usd` y los componentes de inversión y penalización en `cost`. En el piloto, `outage_probability` toma el valor del indicador de la réplica y `outage_standard_error` es `null`. |
| `minimo_de_la_malla` | Capacidad del mínimo, posición desde 1 y bandera `upper_edge_requires_expansion`. Los empates se resuelven por la menor capacidad. Si gana el borde superior, se guarda el reporte y el comando sale con código 1 para pedir la ampliación. |

Para las gráficas por capacidad, usa `capacity_kwh` en el eje horizontal y `mean_unserved_kwh` y `total_cost_usd` en gráficas separadas. Los componentes de `cost` permiten mostrar por separado la inversión y la penalización por ENS. Para comparar escenarios, conserva el identificador y la configuración de cada corrida y utiliza la misma malla para la referencia determinística, el escenario estocástico base y el de rachas nubladas más largas. El valor de `regimenes.nublado.p` de este último requiere procedencia aprobada.

## Precisión planificada (no ejecutada aquí)

- `n > 0,25/0,005² = 10.000`, es decir `n = 10.001` réplicas independientes por capacidad.
- Unidad de análisis: la réplica completa de 7.300 días, no el día.
- Según el [diagnóstico del issue #7](../../diagnostico-lcg.md), el piloto usa LCG y la corrida de precisión usa PCG64. `rng.flujos_pcg64` deriva un flujo por réplica con `SeedSequence.spawn` y `rng.fuente_pcg64` lo adapta a los mismos muestreadores. Los tramos del LCG pertenecen a una sola secuencia y su separación no garantiza independencia estadística.
- La semilla maestra de precisión sigue pendiente. Al aprobarla, se registrarán la configuración, el orden de asignación de los flujos, el número de réplicas ejecutadas y el error estándar por capacidad. Dentro de cada réplica se reutilizará la trayectoria para toda la malla.
- Si el tiempo no alcanza, se reportan las réplicas efectivamente ejecutadas y la precisión obtenida, sin presentarla como si fuera la planificada.
- El criterio estadístico para comparar los modelos sigue pendiente. La adopción del indicador adicional de fracción de días con ENS sigue en discusión en el [issue #12](https://github.com/Jaimewww/simulacion-parque-solar/issues/12).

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
python -m pip check
git diff --check
python -m solar_sim.montecarlo --config config/experimento/piloto.json
```

Con la plantilla pendiente, el último comando termina con código 2 y lista las entradas pendientes antes de muestrear. La prueba sintética de la CLI verifica la escritura del reporte y el tratamiento del borde superior.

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
