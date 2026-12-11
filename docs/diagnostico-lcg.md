# Diagnóstico del LCG frente a PCG64 (issue #7)

Cierra el diagnóstico diferido en el issue #4 y fija qué generador usa cada corrida. Los resultados se regeneran con:

```bash
python -m pip install -e .
python -m solar_sim.diagnostico
```

El comando escribe `results/diagnostico/diagnostico_completo.json` (no versionado) en unos 8 s. Código: [`src/solar_sim/diagnostico.py`](../src/solar_sim/diagnostico.py); pruebas: [`tests/test_diagnostico.py`](../tests/test_diagnostico.py).

## 1. Calidad del generador

Cinco semillas, `n = 1.000.000` uniformes por semilla y por generador. El flujo PCG64 de cada semilla se obtiene con `flujos_pcg64(semilla, 1)`. χ² con 10 clases (9 gl) y valor crítico `16,92` (α = 0,05).

| Semilla | Generador | Media | χ² | ¿Rechaza? | Corr. pares sucesivos | Autocorr. lag-1 |
| --- | --- | --- | --- | --- | --- | --- |
| 2024 | LCG | 0,500234 | 12,961 | No | +0,001386 | +0,001386 |
| 2024 | PCG64 | 0,499948 | 9,639 | No | +0,000667 | +0,000667 |
| 20261202 | LCG | 0,499938 | 8,657 | No | −0,000728 | −0,000728 |
| 20261202 | PCG64 | 0,499725 | 8,020 | No | −0,000131 | −0,000131 |
| 20261209 | LCG | 0,500014 | 12,862 | No | +0,000379 | +0,000379 |
| 20261209 | PCG64 | 0,500281 | 7,957 | No | +0,000360 | +0,000360 |
| 1 | LCG | 0,500280 | 2,470 | No | +0,000895 | +0,000895 |
| 1 | PCG64 | 0,499523 | 14,893 | No | +0,001622 | +0,001622 |
| 123456789 | LCG | 0,499552 | 7,803 | No | −0,000120 | −0,000120 |
| 123456789 | PCG64 | 0,499611 | 7,093 | No | −0,001337 | −0,001337 |

**Veredicto χ²:** ninguna semilla rechaza la uniformidad, ni con el LCG (0/5) ni con PCG64 (0/5).

**Autocorrelaciones:** la mayor |autocorrelación lag-1| es `0,001386` para el LCG y `0,001622` para PCG64. Ambas están por debajo de la banda aproximada `1,96/√n ≈ 0,00196` esperada para una secuencia independiente con `n = 10⁶`. Ninguno de los dos generadores muestra dependencia de rezago 1 detectable a este tamaño de muestra. La correlación de pares sucesivos coincide con la autocorrelación lag-1 en las seis cifras reportadas, como se espera con `n` grande.

Estas pruebas son de baja dimensión: no detectan la estructura en retículo de un LCG en dimensiones altas ni la debilidad de sus bits bajos. No se presentan como prueba de independencia.

## 2. Consumo de una réplica (piloto)

Se mide con `consumo_replica` sobre una réplica de 7.300 días, semilla LCG `20261209` y clima inicial despejado. Los parámetros son los **sintéticos propuestos, pendientes de aprobación**: Beta(4, 2) con `p = 0,25` (despejado), Beta(2, 4) con `p = 0,5` (nublado) y demanda Normal(100, 10²) truncada en `[80, 120]` kWh. La medición solo usa los muestreadores del issue #4; no es el escenario del simulador del issue #5.

| Medida | Observado | Teórico |
| --- | --- | --- |
| Uniformes por réplica | 48.297 (igual al consumo auditado del LCG) | — |
| Uniformes por día | 6,616 | 6,647 |
| Tasa de aceptación Beta | 0,4774 | 1/M = 0,4741 |
| Tasa de aceptación normal truncada | 0,9552 | Φ(2) − Φ(−2) = 0,9545 |
| Rachas | 2.431 | 7.300 · 2/6 ≈ 2.433 |

El valor teórico por día es `Σ wₛ · 2/(1/Mₛ) + 2/P(D ∈ [Dₘᵢₙ, Dₘₐₓ]) + 2/Σₛ(1/pₛ)`: dos uniformes por intento Beta, dos por propuesta Box–Muller y una por racha. Las tasas observadas coinciden con las del PR #8 (0,4749, 0,4755 y 0,9546).

## 3. Extrapolación del consumo a 10.001 réplicas

`48.297 × 10.001 ≈ 4,83·10⁸` uniformes, es decir **≈11,25 %** del período `2³² ≈ 4,29·10⁹`.

Esta cifra es una **extrapolación** del consumo de una sola réplica sintética del LCG. No es un presupuesto garantizado: el consumo real varía entre réplicas y depende de los parámetros que se aprueben. Tampoco es una medición de la corrida de precisión, que usa PCG64. Solo indica que, con estos parámetros, el LCG no estaría cerca de agotar su período.

La tasa teórica de la normal truncada (`tasa_teorica_normal`) calcula la diferencia en la cola con `erfc` cuando el intervalo cae entero en una cola. Así, por ejemplo, `[9, 10]` para la Normal estándar da ≈ `1,13·10⁻¹⁹` y no `0`. Si la probabilidad redondea a `0` en precisión doble, `uniformes_esperadas_por_dia` lanza `ValueError` en lugar de dividir por cero.

## 4. Decisión

| Corrida | Generador | Justificación |
| --- | --- | --- |
| Piloto (1 réplica) | LCG del enunciado | Lo exige el protocolo. Consumo auditado: 48.297 uniformes, una fracción mínima del período. |
| Precisión (10.001 réplicas) | PCG64, un flujo por réplica con `SeedSequence.spawn` | `SE(p̂)` supone réplicas independientes. Los tramos de un mismo LCG no se solapan, pero siguen siendo una sola secuencia y no garantizan esa independencia. |

La decisión coincide con la Metodología del informe y no se debe a que el LCG haya fallado el diagnóstico: lo pasó. Ambos generadores alimentan las mismas funciones de muestreo; PCG64 lo hace a través de `rng.fuente_pcg64`, que descarta un `0,0` exacto para mantener `U ∈ (0, 1)`.
