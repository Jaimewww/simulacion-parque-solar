# 02 — Referencia determinística: medias estacionarias, demanda truncada y comprobación analítica

Implementar el modelo determinístico de referencia: proporciones estacionarias de cada régimen climático, irradiancia media ponderada, generación media, demanda media de la Normal truncada, trayectoria determinística completa y la comprobación analítica de la energía no servida acumulada. Es la cota contra la cual se lee el aporte de la variabilidad del modelo estocástico.

## Resumen

Con las duraciones esperadas de las rachas se obtienen las proporciones estacionarias `wd` y `wn`; con ellas, la irradiancia media ponderada `Ī` y la generación diaria `Gdet`; la demanda se reduce a la esperanza de la Normal truncada `Ddet`. Esas dos constantes alimentan el mismo paso diario del issue 01 durante todo el horizonte. El resultado se contrasta con `Edet(K) = máx[T · (Ddet − Gdet) − ηd · B₀, 0]`, que debe coincidir con la suma diaria.

## Alcance

- `wd = L̄d/(L̄d + L̄n)`, `wn = L̄n/(L̄d + L̄n)` con `L̄d = 1/pd`, `L̄n = 1/pn`.
- `Ī = wd · αd/(αd + βd) + wn · αn/(αn + βn)` y `Gdet = Gₘₐₓ · Ī`.
- `Ddet = μ + σ · [φ(zₐ) − φ(zb)]/[Φ(zb) − Φ(zₐ)]`, con `zₐ = (Dₘᵢₙ − μ)/σ`, `zb = (Dₘₐₓ − μ)/σ`.
- Trayectoria determinística de `T` días reutilizando el paso diario del issue 01.
- Comprobación analítica `Edet(K)` y su comparación con el acumulado diario.

**Fuera de alcance:** generación aleatoria, escenarios por réplica, malla experimental, gráficas y resultados definitivos.

## Entregables

| Ruta | Contenido |
| --- | --- |
| `src/solar_sim/deterministico.py` | Medias estacionarias, `Ī`, `Gdet`, `Ddet`, trayectoria y `Edet(K)` |
| `tests/test_deterministico.py` | Casos TC-01 a TC-07 |
| `tests/fixtures/deterministic_cases.json` | Datos de entrada y valores esperados, sin aserciones |
| `docs/modelo.md` | Ajuste si alguna fórmula o unidad cambia respecto de lo publicado |

`φ` y `Φ` se implementan con `math` de la biblioteca estándar (`exp`, `sqrt`, `erf`); no se agregan dependencias.

## Casos de prueba esperados

Configuración sintética de medias, independiente de la configuración de la Tabla II: `αd = 4`, `βd = 2`, `pd = 0,25`; `αn = 2`, `βn = 4`, `pn = 0,50`; `Gₘₐₓ = 180 kWh`; `μ = 100 kWh`, `σ = 10 kWh`, truncada en `[80, 120] kWh`. Tolerancia absoluta `1e-9`.

| Prueba | Qué se calcula | Valor esperado |
| --- | --- | --- |
| TC-01 | `wd`, `wn` | `2/3`, `1/3` |
| TC-02 | `Ī` | `5/9` |
| TC-03 | `Gdet = Gₘₐₓ · Ī` | 100 kWh |
| TC-04 | `Ddet` truncada | 100 kWh |
| TC-05 | Trayectoria de 3 días con `K = 100`, `s₀ = 0,50`, `ηc = 0,90`, `ηd = 0,80`: `Gdet = 80`, `Ddet = 100` | `qₜ = [20, 20, 0]`, `Bₜ = [25, 0, 0]`, `ENSₜ = [0, 0, 20]` |
| TC-06 | `Edet(100) = máx[3 × (100 − 80) − 0,80 × 50, 0]` | 20 kWh, igual al acumulado de TC-05 |
| TC-07 | Equilibrio `Gdet = Ddet = 100`, `K = 100`, `B₀ = 50`: estado y energía no servida en todo el horizonte | `Bₜ` constante en 50 kWh, `ENSₜ = 0`, `A = 0` |

Casos de borde que también son prueba:

- `p = 1` en ambos regímenes: `wd = wn = 0,5` y `Ī` es el promedio simple de las dos medias Beta.
- `Dₘᵢₙ = 0` y `Dₘₐₓ → ∞` lógicos (truncamiento sólo inferior o ninguno): `Ddet` debe acercarse a `μ`; se prueba con `Dₘₐₓ` grande y tolerancia documentada en la prueba.
- `Gdet = Ddet`: `Edet(K) = máx[−ηd · B₀, 0] = 0`.

## Decisiones compartidas con Ivett

Estas decisiones no las cierra el dueño solo; se acuerdan en el issue y quedan escritas en el pull request.

| Decisión | Quién decide | Por qué no es unilateral |
| --- | --- | --- |
| Las medias determinísticas (`Ī`, `Ddet`) son exactamente las medias teóricas de los muestreadores del issue 04 | Víctor con Ivett | Si difieren, la comparación entre modelos mezcla error de implementación con diferencia de modelo |
| Tolerancia y tamaño de muestra para contrastar media muestral contra media teórica | Ivett con Víctor | Es una decisión estadística, no aritmética |
| `φ`/`Φ` y la función de densidad Beta se comparten entre el cálculo analítico y los muestreadores | Víctor con Ivett | Una segunda implementación numérica produciría discrepancias sin causa real |
| El modelo determinístico no consume números aleatorios ni tramos del LCG | Ivett | Debe quedar explícito para no descontar presupuesto de secuencia inexistente |

## Criterios de aceptación

- [ ] Las pruebas TC-01 a TC-07 existen antes de la implementación y fallan por ausencia de función.
- [ ] `python -m unittest discover -s tests` termina en verde.
- [ ] `Ddet` se calcula con la fórmula truncada, no con `μ` ni con una media aritmética de muestras.
- [ ] `Edet(K)` coincide con el acumulado diario de la trayectoria determinística con tolerancia `1e-9`.
- [ ] La trayectoria determinística reutiliza el paso diario del issue 01; no duplica el balance.
- [ ] Cada función declara unidades y rangos válidos en el docstring.
- [ ] Las decisiones compartidas con Ivett quedan registradas en el pull request, con el acuerdo explícito.
- [ ] Se agrega una prueba de preservación del balance del issue 01, porque este cambio reutiliza su paso diario.

## Verificación

```bash
python -m pip install -e .
python -m unittest discover -s tests -v
```

## Dueño y revisión

| Rol | Persona | Qué verifica |
| --- | --- | --- |
| Dueño | Víctor | Ecuaciones 13–16, unidades, coherencia con el balance |
| Revisor | Ivett | Correspondencia de las medias con los muestreadores y ausencia de consumo del LCG |

## Dependencias

- Depende de `01` (paso diario del balance).
- Habilita la comparación de `05` entre modelo determinístico y Monte Carlo.

## Notas

- Los valores de TC-01 a TC-07 son de verificación, no resultados del estudio.
- El modelo determinístico no reproduce rachas nubladas; su diferencia con el estocástico es justamente lo que el estudio mide.
