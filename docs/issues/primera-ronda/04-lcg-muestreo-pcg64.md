# 04 — LCG, muestreadores y diagnóstico frente a PCG64

Implementar el generador congruencial lineal, la transformada inversa para rachas climáticas, el muestreador Beta por aceptación-rechazo y la demanda normal truncada, con contabilidad explícita del consumo de la secuencia y contraste contra PCG64. El diagnóstico completo de calidad puede diferirse, pero no puede declararse probado sin evidencia.

## Resumen

El LCG se implementa con las constantes didácticas del modelo y una interfaz que expone estado, semilla y presupuesto de extracciones por tramo. Los muestreadores reciben una fuente uniforme inyectable, lo que los hace verificables con casos determinísticos y, además, medibles estadísticamente. El contraste con PCG64 usa `SeedSequence.spawn` para flujos independientes. El issue entrega el arnés de diagnóstico y su primera corrida; si el diagnóstico completo no se ejecuta, queda registrado como pendiente con su criterio de cierre.

## Alcance

- LCG `Xₙ₊₁ = (aXₙ + c) mod m`, `Uₙ = (Xₙ + 0,5)/m`, con `m = 2³²`, `a = 1.664.525`, `c = 1.013.904.223`.
- Tramos por avance de estado, con auditoría de extracciones y error si una réplica excede su presupuesto.
- Transformada inversa para duración de racha: `L = 1 + ⌊ln(1 − U)/ln(1 − p)⌋`.
- Beta por aceptación-rechazo con `M = fBeta((α − 1)/(α + β − 2))`.
- Normal truncada por rechazo de propuestas Box–Muller en `[Dₘᵢₙ, Dₘₐₓ]`.
- Contraste con PCG64 y arnés de diagnóstico de calidad.

**Fuera de alcance:** el escenario completo por día, la trayectoria común entre capacidades, la malla y la corrida de precisión (issue 05).

## Entregables

| Ruta | Contenido |
| --- | --- |
| `src/solar_sim/rng.py` | LCG, tramos, presupuesto y contraste con PCG64 |
| `src/solar_sim/muestreo.py` | Transformada inversa, Beta, normal truncada, tasas de aceptación |
| `tests/test_rng.py` | Casos TC-01 a TC-05 y TC-12 |
| `tests/test_muestreo.py` | Casos TC-06 a TC-11 |
| `results/diagnostico/` | Salidas del diagnóstico; ignoradas por Git, no versionadas |

NumPy aparece recién aquí, como generador de contraste. Se declara como dependencia de ejecución solo cuando este módulo la importe, no antes.

## Casos de prueba esperados

Los muestreadores reciben la fuente uniforme explícitamente, de modo que los casos con valores inyectados son determinísticos.

| Prueba | Qué se comprueba | Resultado esperado |
| --- | --- | --- |
| TC-01 | Reproducibilidad del LCG | Misma semilla produce la misma secuencia; semillas distintas, secuencias distintas |
| TC-02 | Recurrencia del LCG | Para estados inyectados, `Xₙ₊₁` coincide con la recurrencia módulo `m` |
| TC-03 | Uniformidad básica | `Uₙ ∈ (0, 1)` y valor absoluto de (media − 0,5) ≤ 0,01 con 100.000 extracciones |
| TC-04 | Presupuesto por réplica | Consumo exacto auditado; exceder el tramo asignado produce error, no truncamiento silencioso |
| TC-05 | Independencia de tramos | Dos réplicas no comparten índices de extracción y sus secuencias no son idénticas |
| TC-06 | Transformada inversa, casos inyectados | `p = 0,50`, `U = 0,90` → `L = 4`; `p = 1` → `L = 1`; `p = 0,25`, `U = 0,50` → `L = 3` |
| TC-07 | Transformada inversa, media | Media muestral cercana a `1/p` con 100.000 extracciones; se registra la diferencia observada |
| TC-08 | Beta, aceptación determinística | Con secuencia inyectada, las decisiones de aceptación coinciden con `V ≤ fBeta(x)/M`; `M` es la densidad en la moda |
| TC-09 | Beta, rango y media | Todos los valores aceptados en `(0, 1)`; con `α = β = 2` la media observada queda cerca de `0,5`; se reporta la tasa de aceptación |
| TC-10 | Normal truncada | Con propuestas inyectadas, `130` se rechaza y `95` se acepta con `[80, 120]`; todas las salidas caen en el intervalo; la media ronda `100` por truncamiento simétrico |
| TC-11 | Diagnóstico de calidad | El arnés produce media, χ² (o histograma), dispersión de pares sucesivos y autocorrelación de rezago 1, con los valores observados registrados |
| TC-12 | Sin estado global | Dos corridas con la misma semilla producen lo mismo aunque se intercalen otras llamadas |
| TC-13 | Contraste con PCG64 | `SeedSequence.spawn` produce flujos distintos entre réplicas; las métricas de un escenario pequeño se comparan con las del LCG y la diferencia se documenta |

Los umbrales estadísticos de TC-03, TC-07 y TC-09 se fijan en el pull request con el valor observado; si se ajustan después de ver el resultado, se justifica y se registra.

## Diferimiento admitido

El diagnóstico completo con 10⁶ o más extracciones, la prueba χ² por intervalos y la comparación de autocorrelaciones pueden diferirse a un issue de seguimiento. Condiciones para diferir:

- [ ] El arnés de diagnóstico existe, corre y produce las cuatro medidas.
- [ ] Hay al menos una corrida parcial registrada, con tamaño de muestra y resultados.
- [ ] El pull request declara explícitamente qué se ejecutó y qué queda pendiente, sin afirmar que la calidad está probada.
- [ ] El issue de seguimiento queda creado con el criterio de cierre: valores de las cuatro medidas y decisión sobre usar LCG o PCG64 en la corrida de precisión.

## Criterios de aceptación

- [ ] Los casos de prueba existen antes de la implementación y fallan por ausencia de las funciones.
- [ ] `python -m unittest discover -s tests` termina en verde.
- [ ] Constantes, semilla, período teórico y consumo quedan registrados y legibles en la salida del diagnóstico.
- [ ] El consumo por réplica nunca excede su tramo, y el exceso es un error visible.
- [ ] Los muestreadores no leen una fuente uniforme global; la reciben como argumento.
- [ ] Las tasas de aceptación de Beta y de la normal truncada se registran y se comparan con lo esperado.
- [ ] El contraste con PCG64 reporta las diferencias de métricas, no solo un «coincide».
- [ ] Sin estado global mutable entre pruebas: cada prueba crea su propio generador.

## Verificación

```bash
python -m pip install -e .
python -m unittest discover -s tests -v
```

## Dueño y revisión

| Rol | Persona | Qué verifica |
| --- | --- | --- |
| Dueño | Ivett | Implementación, contabilidad de consumo, diagnóstico y contraste |
| Revisor | Jaime | Integración con el simulador, presupuesto por réplica y reproducibilidad |

## Dependencias

- Depende de `03` para semilla maestra y parámetros de muestreo de la configuración.
- Habilita `05`: sin consumo auditado y sin muestreadores verificados no se ejecuta el piloto.
- Las decisiones de medias teóricas compartidas con `02` se acuerdan en ese issue.

## Notas

- Los tramos no solapados de un mismo LCG siguen siendo una sola secuencia: no se declaran independientes por el hecho de no solaparse.
- Si el LCG no soporta el presupuesto de la corrida de precisión, la decisión de usar PCG64 se toma aquí y se reporta en el informe.
- El contraste PCG64 acepta semillas enteras de ambos signos. Las no negativas conservan `SeedSequence(semilla)`; las negativas usan `SeedSequence(abs(semilla), spawn_key=(1,))` antes de repartir las réplicas con `spawn`.
