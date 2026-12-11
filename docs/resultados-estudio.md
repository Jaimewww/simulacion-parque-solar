# Resultados del estudio sintético base

Escenario aprobado por el equipo, ejecutado con `config/experimento/escenario-sintetico-base.json` y semilla maestra `20261212`. Los valores de entrada son supuestos sintéticos declarados: **no son mediciones de una planta real**. Todas las conclusiones se limitan a este escenario y a la malla evaluada.

| Parámetro | Valor |
|---|---|
| Horizonte por réplica | 7.300 días (20 años de 365 días) |
| Generación máxima | 200 kWh/día |
| Demanda | Normal(100, 10²) truncada a [80, 120] kWh/día; `Ddet = 100` |
| Clima | inicia despejado; despejado Beta(4, 2) con `p = 0,25`; nublado Beta(2, 4) con `p = 0,50` |
| Batería | `s₀ = 0,50`, `ηc = ηd = 0,90` (eficiencia de ciclo 81 %) |
| Costos | `cK = 100 USD/kWh`, `cENS = 200 USD/kWh` |
| Umbral de apagón | `ε = 10⁻⁶ kWh` por día |
| Réplicas de precisión | 10.001 flujos PCG64 independientes |

## Resumen

Se comparó un modelo determinístico de referencia con una simulación Monte Carlo de paso diario para dimensionar la batería de un parque solar aislado que abastece una demanda industrial constante en media. Se evaluaron las cinco capacidades iniciales de la metodología y se amplió la malla hasta nueve puntos porque el costo mínimo cayó en el borde superior de la malla inicial.

En el modelo estocástico, el costo total esperado se minimizó en **K = 1.185,19 kWh**, con **USD 159.518,03**, probabilidad estimada de apagón **p̂ = 0,6400** (error estándar 0,0048) y una fracción media de días con energía no servida de **0,083 %**. La cota conservadora del error estándar de `p̂` fue **0,0049998 < 0,005**, por lo que se alcanzó la precisión planificada con las 10.001 réplicas.

El modelo determinístico, en cambio, no registra energía no servida en ninguna capacidad, porque su generación media iguala exactamente la demanda media (100 kWh/día). Su costo se reduce entonces a la inversión y su mínimo está en **K = 0**. La diferencia entre ambos modelos es el resultado central del estudio: **la variabilidad de la irradiancia y de la demanda, no la media, es lo que determina la necesidad de almacenamiento**.

## Resultados

### Objetivo específico 1: comparación de ambos modelos en las mismas capacidades

La Tabla 1 resume las nueve capacidades evaluadas. La energía no servida determinística es cero en todas: con `Gdet = Ddet = 100 kWh/día` y `s₀ = 0,5`, el balance determinístico nunca presenta déficit, de modo que su costo es solo la inversión. El modelo estocástico, con la misma media pero con días nublados consecutivos y dispersión de demanda, sí acumula energía no servida en todas las capacidades salvo las más grandes.

**Tabla 1.** Resultados por capacidad para el escenario sintético base (10.001 réplicas).

| K (kWh) | ENS media (kWh) | Costo estocástico (USD) | p̂ | SE(p̂) | F̄ | SE(F̄) |
|---:|---:|---:|---:|---:|---:|---:|
| 0,00 | 113.294,8 | 22.658.962 | 1,0000 | 0,0000 | 0,397402 | 6,41 × 10⁻⁵ |
| 37,04 | 72.523,0 | 14.508.303 | 1,0000 | 0,0000 | 0,287451 | 6,98 × 10⁻⁵ |
| 74,07 | 49.506,3 | 9.908.665 | 1,0000 | 0,0000 | 0,203740 | 7,10 × 10⁻⁵ |
| 111,11 | 36.207,1 | 7.252.523 | 1,0000 | 0,0000 | 0,145683 | 6,94 × 10⁻⁵ |
| 148,15 | 27.568,6 | 5.528.530 | 1,0000 | 0,0000 | 0,111678 | 6,76 × 10⁻⁵ |
| 296,30 | 11.270,6 | 2.283.742 | 1,0000 | 0,0000 | 0,045599 | 5,68 × 10⁻⁵ |
| 592,59 | 2.670,7 | 593.396 | 1,0000 | 0,0000 | 0,010811 | 3,47 × 10⁻⁵ |
| **1.185,19** | **205,0** | **159.518** | **0,6400** | **0,0048** | **0,000832** | **1,11 × 10⁻⁵** |
| 2.370,37 | 2,4 | 237.511 | 0,0110 | 0,0010 | 0,000010 | 1,21 × 10⁻⁶ |

Costo determinístico en la misma malla: USD 0; 3.704; 7.407; 11.111; 14.815; 29.630; 59.259; 118.519; 237.037, en el mismo orden de capacidades. Energía no servida determinística: 0 kWh en todos los casos.

Las figuras [`ens-por-capacidad.svg`](graficas/ens-por-capacidad.svg) y [`costo-por-capacidad.svg`](graficas/costo-por-capacidad.svg) muestran ambas curvas superpuestas para las mismas capacidades.

### Lectura de las gráficas

Todas las figuras de [`graficas/`](graficas/) se regeneran con `python tools/graficos.py config/experimento/escenario-sintetico-base.json docs/graficas`; los valores salen del mismo muestreador y del mismo balance que el estudio, no de una transcripción manual.

**Energía no servida por réplica en la capacidad de menor costo.** [`hist-ens-replica.svg`](graficas/hist-ens-replica.svg) muestra una distribución marcadamente bimodal: **3.600 de las 10.001 réplicas (36 %) no registran energía no servida**, y el resto se reparte en una cola larga que llega hasta 2.400 kWh, con mediana de 235 kWh entre las que sí fallan. Esa bimodalidad explica por qué `p̂ = 0,64`: el sistema no falla poco en todas las réplicas, falla mucho en algunas y nada en otras. Un promedio de ENS, sin esta gráfica, ocultaría el fenómeno.

**Fracción de días con déficit por réplica.** [`hist-fraccion-dias.svg`](graficas/hist-fraccion-dias.svg) confirma lo anterior en otra escala: incluso entre las réplicas que fallan, la mayoría lo hace en un porcentaje muy pequeño de los 7.300 días. La media de 0,083 % convive con una cola de réplicas en las que el déficit se extiende a más días.

**Duración de las rachas climáticas.** [`hist-rachas.svg`](graficas/hist-rachas.svg) resume 97.683 rachas simuladas: la mayoría dura uno o dos días, pero la cola alcanza **48 días consecutivos** en el mismo régimen. Esa cola es el mecanismo que produce los apagones: no es la irradiancia media de un día nublado, sino la persistencia de muchos días nublados seguidos lo que agota la batería.

**Irradiancia por régimen.** [`hist-irradiancia.svg`](graficas/hist-irradiancia.svg) muestra las dos distribuciones Beta claramente separadas, con la nublada desplazada hacia valores bajos. La superposición parcial es la que permite que algunos días nublados se cubran con batería y otros no.

**Demanda diaria.** [`hist-demanda.svg`](graficas/hist-demanda.svg) verifica la forma truncada de la demanda en [80, 120] kWh: los extremos se cortan en lugar de acumularse en los límites, porque el muestreo rechaza las propuestas fuera del intervalo en vez de recortarlas.

### Objetivo específico 2: capacidad de costo mínimo y réplicas necesarias

El mínimo de costo esperado dentro de la malla evaluada es **K = 1.185,19 kWh**. Su costo se compone de USD 118.518,52 de inversión y USD 41.000 de penalización por energía no servida.

El número de réplicas se determinó analíticamente: para que el error estándar de `p̂` sea estrictamente menor que 0,005 en el peor caso `p = 0,5`, se necesita `n > 0,25/0,005² = 10.000`, es decir, **n = 10.001**. Con ese `n` la cota conservadora es `0,5/√10.001 = 0,00499975`. La corrida se ejecutó con **10.001 réplicas independientes**, un flujo PCG64 por réplica derivado de la semilla maestra con `SeedSequence.spawn`. El número efectivo de réplicas coincide con el solicitado y **la precisión objetivo se alcanzó**.

La probabilidad estimada de apagón en el óptimo, `p̂ = 0,6400`, significa que cerca de **6 de cada 10 réplicas de 20 años registrarían al menos un día con energía no servida** en esa capacidad. El error estándar puntual es 0,0048 y la cota conservadora 0,0050.

## Análisis de resultados

**La media no basta para dimensionar.** El modelo determinístico recomienda no instalar batería: su generación media cubre exactamente la demanda media y, sin variabilidad, nunca hay déficit. El modelo estocástico con los mismos valores medios muestra que esa conclusión es frágil: con `K = 0`, todas las réplicas presentan apagón y la energía no servida media acumulada supera los 113.000 kWh en 20 años. La diferencia entre ambos modelos no proviene de los parámetros, sino de la estructura temporal: rachas nubladas de varios días y dispersión de la demanda.

**El óptimo es interior, y por poco.** El mínimo en 1.185,19 kWh no está en el borde, de modo que la malla es suficiente. Aun así, la cercanía entre el costo del óptimo (USD 159.518) y el de la capacidad siguiente evaluada (USD 237.511) indica que la curva es muy plana del lado seguro y muy empinada del lado riesgoso. Duplicar la capacidad respecto del óptimo multiplica la inversión y reduce la energía no servida media a 2,4 kWh, sin compensar económicamente.

**La confiabilidad cambia de régimen entre 592,59 y 1.185,19 kWh.** En 592,59 kWh todas las réplicas presentan apagón; en 1.185,19 kWh baja a 64 %, y en 2.370,37 kWh a 1,1 %. La fracción de días con déficit acompaña esa caída (1,08 % → 0,083 % → 0,001 %). Es un salto de régimen, no una mejora gradual, y explica por qué el costo mínimo aparece justo después del primer punto donde el apagón deja de ser universal.

**La fracción de días con déficit aporta información que `p̂` oculta.** En 1.185,19 kWh, `p̂ = 64 %` sugiere un riesgo alto, mientras que la fracción media de días afectados es apenas 0,083 %: el apagón ocurre en pocos días por réplica, no de forma sostenida. Ambas métricas describen el mismo fenómeno desde escalas distintas y deben reportarse juntas.

**Costo y confiabilidad se separan en los extremos.** Con `K = 0` el costo lo domina la penalización (USD 22,7 millones). Con `K = 2.370,37 kWh` lo domina la inversión (USD 237,5 mil) y la penalización es despreciable. El óptimo económico se ubica donde ambas componentes se equilibran, no donde la confiabilidad es máxima. Si la operación exigiera una probabilidad de apagón baja en términos absolutos, la decisión óptima en costo sería insuficiente.

## Conclusiones

1. Para el escenario sintético aprobado, la capacidad de batería que minimiza el costo total esperado es **1.185,19 kWh**, con un costo esperado de **USD 159.518** por réplica de 20 años y `p̂ = 0,6400` (SE 0,0048).
2. El modelo determinístico de referencia, con las mismas entradas medias, **no requiere almacenamiento** y selecciona `K = 0`. La diferencia entre modelos cuantifica el efecto de la variabilidad: el dimensionamiento no puede basarse en valores medios.
3. La precisión planificada se cumplió: con **10.001 réplicas independientes**, la cota conservadora del error estándar de `p̂` es **0,00499975 < 0,005**.
4. La curva de costo esperado es plana del lado seguro y empinada del lado riesgoso: la capacidad óptima en costo **no garantiza** una probabilidad de apagón baja, por lo que la decisión final debe considerar el apetito de riesgo del operador.
5. El indicador de fracción de días con energía no servida revela que, en el óptimo, el apagón afecta cerca de **0,083 % de los días**, muy por debajo de lo que sugiere la probabilidad de apagón por réplica.

## Recomendaciones

1. **Reportar siempre ambas métricas**, `p̂` y la fracción de días con energía no servida, porque describen riesgos de distinta escala y ninguna sustituye a la otra.
2. **No dimensionar con el modelo determinístico** ni con una sola réplica. El óptimo determinístico (`K = 0`) contradice el comportamiento estocástico del mismo escenario.
3. **Sustituir los supuestos sintéticos por datos de la planta** antes de cualquier decisión de inversión: generación real, perfil de demanda, precios de batería y costo de la energía no servida. `cENS` es el parámetro con mayor efecto sobre el óptimo y hoy es un supuesto.
4. **Analizar sensibilidad de `cK`, `cENS` y `ε`**, y repetir la corrida con la malla centrada alrededor del nuevo óptimo, verificando que quede interior.
5. **Conservar la reproducibilidad**: registrar commit, configuración, comando, semilla y versión de Python y NumPy junto a los resultados. Los artefactos se generan con `python -m solar_sim precision --config config/experimento/escenario-sintetico-base.json --output results/precision`.
6. **Documentar la limitación de la ampliación de malla**: cada ampliación recalcula todas las réplicas, así que conviene fijar la malla con un piloto antes de la corrida de precisión.

## Alcance y límites

- Los resultados describen **solo el escenario sintético** documentado; no son un dimensionamiento para una planta real.
- El paso es **diario**: el modelo no identifica cortes intradiarios ni potencia instantánea de carga y descarga.
- El costo **no incluye** descuento financiero, reposición de baterías ni degradación.
- El costo determinístico se anula en energía no servida porque `Gdet = Ddet` exactamente; es una propiedad del escenario sintético, no un resultado general.
- La corrida de precisión se paralelizó por réplicas para cumplir el plazo. Cada réplica usa el mismo flujo PCG64 que en la corrida secuencial (`SeedSequence(seed, spawn_key=(i,))`, equivalente a `SeedSequence.spawn`); la equivalencia se verificó comparando 60 réplicas por ambos caminos, con diferencias solo en el orden de las sumas en coma flotante (≈10⁻⁹ relativo).
- El umbral `ε = 10⁻⁶ kWh` es numérico; solo afecta a los indicadores de apagón y de días con déficit, no a la energía no servida ni al costo.
