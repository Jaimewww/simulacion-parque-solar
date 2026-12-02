# 01 — Balance diario de la batería con las Tablas III, IV y V como pruebas

Implementar el balance energético diario del parque solar y demostrar, con pruebas automáticas, que reproduce los resultados manuales de las Tablas III, IV y V del informe de referencia. Es el primer pull request del proyecto y la base de todo lo demás.

## Resumen

Un paso diario recibe generación, demanda, capacidad, eficiencias y estado previo de la batería, y devuelve excedente, déficit, energía cargada, energía entregada, estado final y energía no servida. Sobre ese paso se acumulan la energía no servida por réplica, el indicador de apagón y el costo total. Las pruebas usan los valores numéricos ya calculados a mano: las tres tablas son los casos de aceptación, con tolerancia absoluta `1e-9`.

## Alcance

- Paso diario del balance con las ecuaciones 6–8 de `docs/modelo.md`.
- Acumulado de energía no servida por réplica, indicador de apagón `A` y costo total `Ĉ(K)`.
- Restricciones `0 ≤ Bₜ ≤ K`, `ENSₜ ≥ 0`, saturación de carga y agotamiento de batería.
- Caso `K = 0`.
- Carga de los datos de verificación desde `tests/fixtures/balance_cases.json`.

**Fuera de alcance:** generadores pseudoaleatorios, distribuciones, escenarios, réplicas Monte Carlo, malla de capacidades, configuración experimental y gráficas. Nada de esto entra en este pull request.

## Entregables

| Ruta | Contenido |
| --- | --- |
| `src/solar_sim/balance.py` | Paso diario y acumulados, con unidades en el docstring |
| `tests/fixtures/balance_cases.json` | Datos versionados de las Tablas III, IV y V (sin aserciones) |
| `tests/test_balance.py` | Pruebas de los casos TC-01 a TC-13 |
| `pyproject.toml` | Solo si el andamiaje aún no existe: paquete `src/solar_sim`, instalación editable con setuptools, sin dependencias de ejecución |

El fixture contiene únicamente los datos de entrada y los valores esperados. Las aserciones viven en las pruebas.

## Parámetros de verificación

Sintéticos, tomados de la Tabla II del informe de referencia. No son parámetros de la planta ni de un experimento.

| Parámetro | Valor |
| --- | --- |
| `K` | 100 kWh |
| `s₀` | 0,50 |
| `B₀` | 50 kWh |
| `ηc` | 0,90 |
| `ηd` | 0,80 |
| `Gₘₐₓ` | 200 kWh |
| `cK` | 100 USD/kWh |
| `cENS` | 200 USD/kWh |

## Casos de prueba esperados

Cada caso es una prueba con nombre propio. Los valores están en kWh salvo los costos, en USD. Tolerancia absoluta `1e-9`.

**Tabla III — balance de cinco días** (una prueba por día más el acumulado):

| Prueba | `Gₜ` | `Dₜ` | `Bₜ₋₁` | `aₜ` | `dₜ` | `cₜ` | `qₜ` | `Bₜ` | `ENSₜ` |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| TC-01 | 140 | 100 | 50 | 40 | 0 | 36 | 0 | 86 | 0 |
| TC-02 | 130 | 100 | 86 | 30 | 0 | 14 | 0 | 100 | 0 |
| TC-03 | 40 | 100 | 100 | 0 | 60 | 0 | 60 | 25 | 0 |
| TC-04 | 60 | 100 | 25 | 0 | 40 | 0 | 20 | 0 | 20 |
| TC-05 | 100 | 100 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| TC-06 | Energía no servida acumulada = 20; indicador de apagón `A = 1` | | | | | | | | |

TC-02 comprueba la saturación: `ηc · a₂ = 27` pero solo caben `K − B₁ = 14`, por lo que `c₂ = 14`. TC-04 comprueba el agotamiento: `q₄ = mín(40, 0,80 × 25) = 20` y la batería termina en `0`.

**Tabla IV — sin almacenamiento, costos e indicador de apagón** (misma trayectoria de generación y demanda):

| Prueba | Condición | Valor esperado |
| --- | --- | --- |
| TC-07 | `K = 0`: `ENSₜ` por día | `[0, 0, 60, 40, 0]` |
| TC-08 | `K = 0`: energía no servida acumulada | 100 kWh |
| TC-09 | `K = 0`: estado de la batería en todos los días | 0 kWh |
| TC-10 | `K = 0`: inversión, penalización, costo total, `A` | 0 USD, 20.000 USD, 20.000 USD, `A = 1` |
| TC-11 | `K = 100`: energía no servida acumulada, inversión, penalización, costo total, `A` | 20 kWh, 10.000 USD, 4.000 USD, 14.000 USD, `A = 1` |

**Tabla V — modelo determinístico** (`Gdet = 80`, `Ddet = 100`, `K = 100`, `s₀ = 0,50`, tres días):

| Prueba | Día | `qₜ` | `Bₜ` | `ENSₜ` |
| --- | --- | --- | --- | --- |
| TC-12 | 1 | 20 | 25 | 0 |
| TC-12 | 2 | 20 | 0 | 0 |
| TC-12 | 3 | 0 | 0 | 20 |
| TC-13 | Acumulado y comprobación analítica | `Edet(100) = máx[3 × (100 − 80) − 0,80 × 50, 0] = 20 kWh`, igual a la suma de `ENSₜ` | | |

**Invariantes** (prueba propia, aplicada a todas las trayectorias anteriores y a una trayectoria generada con valores de borde):

- `0 ≤ Bₜ ≤ K` en todos los días.
- `ENSₜ ≥ 0` y `aₜ · dₜ = 0` en todos los días.
- Con `K = 0`, `ENSₜ = dₜ`.
- `Bₜ` y `ENSₜ` calculados con eficiencias cruzadas: `cₜ` usa `ηc`, `qₜ` usa `ηd`, y el egreso de la batería es `qₜ/ηd`.

## Criterios de aceptación

- [ ] Las pruebas TC-01 a TC-13 existían antes de la implementación y fallaban por ausencia de la función, no por error de sintaxis.
- [ ] `python -m unittest discover -s tests` termina en verde después de la implementación.
- [ ] Los datos de las tablas se leen desde `tests/fixtures/balance_cases.json`, no están duplicados en el código de la prueba.
- [ ] Las tres tablas se reproducen con tolerancia absoluta `1e-9` en la unidad de cada magnitud.
- [ ] El docstring del módulo declara unidades de cada argumento y valor de retorno.
- [ ] No se agregó configuración experimental, ni generación aleatoria, ni dependencias de ejecución.
- [ ] La energía no servida acumulada y el indicador de apagón son funciones separadas del paso diario, reutilizables por la referencia determinística.
- [ ] No hay comportamiento previo que preservar: el andamiaje no contiene lógica del modelo, así que esta ronda no requiere prueba de preservación.

## Verificación

```bash
python -m pip install -e .
python -m unittest discover -s tests -v
```

El pull request incluye la salida de ambos comandos y el mapeo prueba → fila de tabla.

## Dueño y revisión

| Rol | Persona | Qué verifica |
| --- | --- | --- |
| Dueño | Jaime | Implementación, pruebas y comando reproducible |
| Revisor | Víctor | Correspondencia con las ecuaciones 6–8, unidades y criterio de apagón |

## Dependencias

- **Ninguna.** Es el primer pull request; requiere solo el andamiaje mínimo (instalación editable y carpeta `tests/`).
- Habilita el issue `02` (referencia determinística), que reutiliza el mismo paso diario.

## Notas

- Los valores de las tablas son de verificación matemática. No son resultados experimentales ni un dimensionamiento recomendado.
- La tolerancia experimental no se define aquí: `1e-9` es tolerancia de prueba.
- Si al comparar aparece una diferencia, se documenta la causa en el pull request; no se ajusta el valor esperado para que la prueba pase.
