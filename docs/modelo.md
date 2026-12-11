# Modelo de simulación

Resumen operativo del modelo que el código debe reproducir: qué se simula, con qué ecuaciones, en qué unidades y qué condiciones deben cumplirse antes de experimentar. Es la referencia que se cita en los issues y en las revisiones.

**Alcance:** balance energético diario de un parque solar aislado con batería, horizonte de 20 años (7.300 días) por réplica, malla de capacidades `K` y dos modelos comparables: una referencia determinística y una simulación Monte Carlo. Los parámetros son sintéticos y declarados; no hay datos de una planta real.

## Ruta rápida

1. Lee el balance diario (`aₜ`, `dₜ`, `cₜ`, `qₜ`, `Bₜ`, `ENSₜ`) y las condiciones de borde `0 ≤ Bₜ ≤ K`.
2. Lee cómo se calculan las tres métricas: energía no servida acumulada, indicador de apagón y costo total esperado.
3. Lee la referencia determinística y su comprobación analítica `Edet(K)`.
4. Antes de experimentar, reproduce los casos de verificación del issue 01 en [`issues/primera-ronda/01-balance-diario.md`](issues/primera-ronda/01-balance-diario.md).

## Horizonte, variables y supuestos

`T = 20 × 365 = 7.300` días por réplica, con balance diario. Cada réplica reinicia el estado de almacenamiento en `B₀ = s₀K`.

Se mantienen constantes la capacidad de generación instalada, las eficiencias de carga y descarga, y los costos unitarios. No se modela degradación, autodescarga, reposición de baterías, límites de potencia instantánea ni respaldo energético externo.

| Símbolo | Descripción | Unidad |
| --- | --- | --- |
| `t`, `T` | Índice temporal y horizonte de simulación | día, días |
| `K`, `K*` | Capacidad de almacenamiento evaluada y capacidad óptima | kWh |
| `B₀`, `Bₜ` | Energía almacenada inicial y al cierre del día | kWh |
| `s₀` | Fracción inicial de carga | adimensional |
| `Sₜ` | Régimen climático diario (despejado, nublado) | categórica |
| `Iₜ` | Irradiancia normalizada | adimensional |
| `Gₘₐₓ`, `Gₜ` | Generación diaria máxima de referencia y efectiva | kWh |
| `Dₜ` | Demanda energética diaria | kWh |
| `ηc`, `ηd` | Eficiencias de carga y descarga | adimensional |
| `aₜ`, `dₜ` | Excedente y déficit energético diario | kWh |
| `cₜ`, `qₜ` | Energía almacenada y entregada por la batería | kWh |
| `ENSₜ` | Energía no servida diaria | kWh |
| `Eᵣ(K)` | Energía no servida acumulada por réplica | kWh |
| `Aᵣ(K)` | Indicador de apagón por réplica | binaria |
| `cK`, `cENS` | Costo unitario de inversión y penalización unitaria | USD/kWh |
| `Ĉ(K)` | Costo total esperado estimado | USD |
| `αₛ`, `βₛ` | Parámetros Beta de la irradiancia por régimen | adimensional |
| `μ`, `σ` | Media y desviación estándar de la Normal de demanda | kWh |
| `Dₘᵢₙ`, `Dₘₐₓ` | Límites de truncamiento de la demanda | kWh |
| `pₛ` | Probabilidad de terminar una racha climática | adimensional |
| `Lₛ` | Duración de una racha climática | días |
| `n`, `r` | Cantidad e índice de réplicas | adimensional |

Condiciones: `T = 7.300`, `B₀ = s₀K` con `0 ≤ s₀ ≤ 1`, `K ≥ 0`, `0 ≤ Bₜ ≤ K`, `0 < ηc ≤ 1`, `0 < ηd ≤ 1`.

## Irradiancia, clima y demanda

La irradiancia diaria depende del régimen climático y vive en `[0, 1]`:

```text
Iₜ | Sₜ = s ~ Beta(αₛ, βₛ),  s ∈ {despejado, nublado}
```

con `αₛ, βₛ > 1` y media del régimen nublado menor que la del despejado. La generación diaria es:

```text
Gₜ = Gₘₐₓ · Iₜ
```

La persistencia del clima se representa con rachas alternadas de duración geométrica:

```text
Lₛ ~ Geométrica(pₛ),  E[Lₛ] = 1/pₛ,  0 < pₛ ≤ 1
```

Un `pₛ` menor implica rachas más largas. La demanda es una Normal truncada e independiente del clima:

```text
Dₜ ~ Normal(μ, σ²) truncada en [Dₘᵢₙ, Dₘₐₓ],  0 ≤ Dₘᵢₙ < Dₘₐₓ, σ > 0
```

## Balance diario de la batería

El balance prioriza cubrir la demanda con la generación del día. El excedente y el déficit son:

```text
aₜ = máx(Gₜ − Dₜ, 0)
dₜ = máx(Dₜ − Gₜ, 0)
```

La energía que entra a la batería y la que se entrega a la planta son:

```text
cₜ = mín(ηc · aₜ, K − Bₜ₋₁)
qₜ = mín(dₜ, ηd · Bₜ₋₁)
```

El estado al cierre del día y la energía no servida:

```text
Bₜ = Bₜ₋₁ + cₜ − qₜ/ηd
ENSₜ = dₜ − qₜ
```

Los excedentes que no caben en la batería se descartan. Si la energía almacenada no alcanza, se registra `ENSₜ > 0`. Con `K = 0`, la energía no servida coincide con el déficit diario.

## Métricas, costo y capacidad óptima

La energía no servida acumulada de una réplica y el indicador de apagón son:

```text
Eᵣ(K) = Σₜ₌₁ᵀ ENSᵣ,ₜ(K)
Aᵣ(K) = 1 si Eᵣ(K) > 0;  0 si Eᵣ(K) = 0
```

Apagón significa al menos un día con energía no servida en el horizonte de la réplica; no se mide por corte dentro del día. En `solar_sim.balance`, se cuenta cuando al menos un `ENSₜ` supera estrictamente la tolerancia explícita en kWh. La tolerancia no recorta la ENS ni altera el costo. El valor para el experimento sigue pendiente.

El costo total esperado sobre `n` réplicas y la capacidad óptima:

```text
Ĉ(K) = cK · K + cENS · (1/n) Σᵣ₌₁ⁿ Eᵣ(K)
K* = arg mín_{K ∈ 𝒦} Ĉ(K)
```

`𝒦` es la malla de capacidades evaluadas e incluye `K = 0`. El costo cubre el horizonte completo de 20 años, sin descuento financiero ni reposición de baterías. `K*` es el mínimo dentro de las capacidades evaluadas; si cae en el borde superior de la malla, la malla se amplía antes de reportarlo.

## Referencia determinística

Con las duraciones esperadas `L̄d = 1/pd` y `L̄n = 1/pn`, las proporciones estacionarias de cada régimen son:

```text
wd = L̄d/(L̄d + L̄n)
wn = L̄n/(L̄d + L̄n)
```

La irradiancia media ponderada y la generación determinística diaria:

```text
Ī = wd · αd/(αd + βd) + wn · αn/(αn + βn)
Gdet = Gₘₐₓ · Ī
```

La demanda determinística es la esperanza de la Normal truncada, con `φ` y `Φ` la densidad y la distribución acumulada de la Normal estándar:

```text
zₐ = (Dₘᵢₙ − μ)/σ
zb = (Dₘₐₓ − μ)/σ
Ddet = μ + σ · [φ(zₐ) − φ(zb)] / [Φ(zb) − Φ(zₐ)]
```

El modelo determinístico usa `Gₜ = Gdet` y `Dₜ = Ddet` todos los días, con las mismas ecuaciones de balance, capacidades, eficiencias, condición inicial y costos. Su energía no servida acumulada admite una comprobación analítica directa:

```text
Edet(K) = máx[T · (Ddet − Gdet) − ηd · B₀, 0]
```

Con la configuración sintética de medias del issue 02 (`αd = 4`, `βd = 2`, `pd = 0,25`; `αn = 2`, `βn = 4`, `pn = 0,50`; `Gₘₐₓ = 180 kWh`; `μ = 100 kWh`, `σ = 10 kWh`, truncada en `[80, 120] kWh`) se obtiene `wd = 2/3`, `wn = 1/3`, `Ī = 5/9`, `Gdet = 100 kWh` y `Ddet = 100 kWh`. Como hay equilibrio entre generación y demanda, el estado de la batería permanece constante y `ENS = 0` durante toda la corrida, con `A = 0`.

La implementación en `solar_sim.deterministico` evalúa estas expresiones con la biblioteca estándar, reutiliza `solar_sim.balance.balance_trajectory` y reinicia `B₀ = s₀K` en cada llamada. Las unidades, validaciones, ejemplo reproducible, evidencia TDD, acuerdos confirmados del issue 02 y verificaciones posteriores del issue 04 se detallan en [`verificacion-deterministica.md`](verificacion-deterministica.md). No consume números pseudoaleatorios ni presupuesto del LCG.

Las funciones canónicas `φ`, `Φ`, la media Beta y su densidad normalizada se implementan una sola vez en `solar_sim.distribuciones`. La densidad interior es `exp[lgamma(α+β)−lgamma(α)−lgamma(β)+(α−1)·ln(x)+(β−1)·ln(1−x)]`, adimensional, con `α,β>1`; se calcula `ln(1−x)` mediante `log1p(−x)` y se devuelve cero fuera de `(0,1)` para argumentos finitos. Las interfaces anteriores de `deterministico` permanecen disponibles. La extracción y separación de responsabilidades están [documentadas con el acuerdo de Ivett](distribuciones-compartidas.md); no se cambia el algoritmo de sus muestreadores ni se implementan aquí pruebas estadísticas del issue 04.

Para el caso de borde `Dₘᵢₙ = 0`, hacer `Dₘₐₓ → ∞` conserva el truncamiento inferior: la media límite es `μ + σ·φ(−μ/σ)/(1−Φ(−μ/σ))`, no necesariamente `μ`. Se aproxima a `μ` cuando la cola bajo cero es despreciable, como en la prueba con `μ/σ = 10`. Con `μ = 0` y `σ = 1 kWh`, el límite es `√(2/π) kWh`. Esta precisión no cambia la ecuación de la Normal truncada ni fija una tolerancia experimental.

La diferencia entre ambos modelos es lo que mide el aporte del estudio: la variabilidad climática y las rachas de baja generación no pueden reproducirse con valores promedio constantes.

## Muestreo y generadores

El generador congruencial lineal se implementa de forma explícita:

```text
Xₙ₊₁ = (a Xₙ + c) mod m
Uₙ = (Xₙ + 0,5)/m
m = 2³²,  a = 1.664.525,  c = 1.013.904.223
```

Se registran constantes, semilla, período teórico y consumo de la secuencia. A cada réplica se le asigna un tramo por avance de estado, y el presupuesto de extracciones de la réplica no puede exceder su tramo. Los tramos no solapados de un mismo LCG siguen siendo una sola secuencia: no garantizan independencia estadística por sí solos.

Las rachas se generan por transformada inversa:

```text
L = 1 + ⌊ln(1 − U)/ln(1 − p)⌋,  0 < p < 1
```

Con `p = 1`, la duración es un día. La irradiancia Beta se genera por aceptación-rechazo con dos uniformes independientes `x` y `V` en `(0, 1)`:

```text
aceptar si V ≤ fBeta(x)/M,  M = fBeta((α − 1)/(α + β − 2))
```

La demanda se propone con Box–Muller o un procedimiento documentado equivalente y se repite hasta caer en `[Dₘᵢₙ, Dₘₐₓ]`. Se registran las tasas de aceptación y se comparan las medias muestrales con las teóricas.

Contraste obligatorio: repetir la generación con PCG64 de NumPy usando `SeedSequence.spawn`, comparar `K*` y las métricas, y documentar la calidad del LCG (media cercana a `0,5`, histograma o prueba χ², dispersión de pares sucesivos, autocorrelación de rezago 1).

## Precisión estadística

La unidad de análisis es una réplica completa de 20 años. La probabilidad estimada de apagón y su error estándar son:

```text
p̂(K) = (1/n) Σᵣ₌₁ⁿ Aᵣ(K)
SE(p̂) = √[p(1 − p)/n]
```

Con el caso conservador `p = 0,5` y error estándar menor a `0,005`, `n > 0,25/0,005² = 10.000`, por lo que se requieren `n = 10.001` réplicas. Si el LCG no soporta ese presupuesto de secuencia o no alcanza la calidad necesaria, la corrida de precisión se ejecuta con PCG64 y flujos separados por réplica, declarándolo en el informe.

**Decisión (issue #7):** el piloto usa el LCG y la corrida de precisión usa PCG64 con un flujo por réplica derivado mediante `SeedSequence.spawn`; ambos alimentan las mismas funciones de muestreo (`rng.fuente_pcg64`). El LCG pasa el diagnóstico y, según una extrapolación del consumo de una réplica sintética, usaría ≈11,25 % de su período (no es un presupuesto garantizado), pero sus tramos son una sola secuencia y no garantizan la independencia entre réplicas que exige `SE(p̂)`. Evidencia en [`diagnostico-lcg.md`](diagnostico-lcg.md).

## Verificación antes de experimentar

Antes de cualquier corrida experimental se reproducen los casos manuales del issue 01:

| Caso | Qué comprueba |
| --- | --- |
| Tabla III | Balance de cinco días con carga, saturación, descarga, agotamiento y equilibrio |
| Tabla IV | Sin almacenamiento (`K = 0`), función de costo e indicador de apagón |
| Tabla V | Modelo determinístico de tres días y comprobación `Edet(100) = 20 kWh` |

Criterios que deben cumplirse siempre: `0 ≤ Bₜ ≤ K`, `ENSₜ ≥ 0`, eficiencias aplicadas en el sentido correcto, reinicio de `B₀` en cada réplica y coincidencia de la función de costo con el cálculo analítico.

**Tolerancias.** Las comparaciones de verificación usan tolerancia numérica absoluta de `1e-9` en la unidad de cada magnitud. La tolerancia experimental todavía no está definida: se fijará cuando exista una corrida con réplicas, junto con el criterio de precisión estadística.

Estos casos comprueban la implementación matemática del simulador. No constituyen una validación empírica de una instalación fotovoltaica real ni resultados experimentales del horizonte de 20 años.

## Documentos relacionados

- Procedencia, diccionario de datos y separación entre configuración de prueba y de experimento: [`../config/README.md`](../config/README.md).
- Fases, dependencias y puertas de control: [`roadmap.md`](roadmap.md).
- Casos de verificación numerados y criterios de aceptación: [`issues/primera-ronda/01-balance-diario.md`](issues/primera-ronda/01-balance-diario.md).
- Informe de referencia público: [`informe-referencia.md`](informe-referencia.md).
