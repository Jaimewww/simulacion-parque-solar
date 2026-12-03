# Configuración y diccionario de datos

Todo parámetro que usa el simulador se declara aquí: nombre, símbolo, unidad, rango válido, valor de referencia y procedencia. La regla es dura: **un parámetro sin procedencia declarada no llega al código**. Hoy no existe configuración final ni configuración experimental aprobada; lo único definido son los parámetros sintéticos de verificación de la Tabla II.

## Ruta rápida

1. Si vas a implementar o probar: usa los parámetros de verificación de este documento y los datos de `tests/fixtures/`.
2. Si vas a preparar una corrida experimental: espera el archivo de configuración del issue 03; no copies valores de prueba a un experimento.
3. Si agregas un parámetro: agrégalo a la tabla con unidad, rango y procedencia en el mismo pull request.

## Dos tipos de configuración

| Tipo | Para qué | Valores | Estado |
| --- | --- | --- | --- |
| **Configuración de prueba** | Verificar la implementación matemática contra cálculos manuales | Sintéticos, pequeños, fijos: Tabla II y trayectorias de las Tablas III–V | Definidos en [`../docs/modelo.md`](../docs/modelo.md) y en el issue 01 |
| **Configuración de experimento** | Ejecutar el piloto, la corrida de precisión y las gráficas | Parámetros declarados con procedencia, semilla maestra, malla de `K`, número de réplicas | **No existe todavía**; se crea en el issue 03 y se aprueba antes de la fase 5 |

Mezclar ambas es el error más caro de este proyecto: un valor de prueba en un experimento produce resultados sin sentido y difíciles de detectar.

## Diccionario de datos

| Parámetro | Símbolo | Unidad | Rango o valor de prueba | Procedencia |
| --- | --- | --- | --- | --- |
| Horizonte de simulación | `T` | días | 7.300 (20 años) | Decisión del modelo, [`../docs/modelo.md`](../docs/modelo.md) |
| Malla de capacidades | `𝒦` | kWh | Incluye `K = 0`; valores exactos pendientes | Issue 05 |
| Capacidad de referencia (prueba) | `K` | kWh | 100 | Tabla II, sintético |
| Fracción inicial de carga | `s₀` | adimensional | `0 ≤ s₀ ≤ 1`; prueba `0,50` | Tabla II, sintético |
| Energía inicial | `B₀ = s₀K` | kWh | Prueba `50` con `K = 100` | Derivado de la Tabla II |
| Eficiencia de carga | `ηc` | adimensional | `0 < ηc ≤ 1`; prueba `0,90` | Tabla II, sintético |
| Eficiencia de descarga | `ηd` | adimensional | `0 < ηd ≤ 1`; prueba `0,80` | Tabla II, sintético |
| Generación máxima de referencia | `Gₘₐₓ` | kWh | Prueba `200`; configuración de medias `180` | Tabla II y caso 3, sintéticos |
| Costo unitario de inversión | `cK` | USD/kWh | Prueba `100` | Tabla II, sintético |
| Penalización unitaria | `cENS` | USD/kWh | Prueba `200` | Tabla II, sintético |
| Parámetros Beta, régimen despejado | `αd`, `βd` | adimensional | `> 1`; configuración de medias `4`, `2` | Caso 3, sintético |
| Parámetros Beta, régimen nublado | `αn`, `βn` | adimensional | `> 1`; configuración de medias `2`, `4` | Caso 3, sintético |
| Probabilidad de fin de racha despejada | `pd` | adimensional | `0 < pd ≤ 1`; configuración de medias `0,25` | Caso 3, sintético |
| Probabilidad de fin de racha nublada | `pn` | adimensional | `0 < pn ≤ 1`; configuración de medias `0,50` | Caso 3, sintético |
| Media de demanda | `μ` | kWh | Configuración de medias `100` | Caso 3, sintético |
| Desviación de demanda | `σ` | kWh | `> 0`; configuración de medias `10` | Caso 3, sintético |
| Límites de truncamiento de demanda | `Dₘᵢₙ`, `Dₘₐₓ` | kWh | `0 ≤ Dₘᵢₙ < Dₘₐₓ`; configuración de medias `[80, 120]` | Caso 3, sintético |
| Semilla maestra | — | entero | Pendiente | Issue 03 (reproducibilidad) |
| Número de réplicas | `n` | adimensional | 1 en pruebas; `10.001` en la corrida de precisión | [`../docs/modelo.md`](../docs/modelo.md) |
| Constantes del LCG | `m`, `a`, `c` | adimensional | `2³²`, `1.664.525`, `1.013.904.223` | Configuración didáctica del modelo |
| Tolerancia de prueba | — | unidad de la magnitud | `1e-9` absoluta | Criterio de verificación |
| Tolerancia experimental | — | — | **Pendiente de definición** | Se fija con la corrida de precisión |

Los valores de la tabla de verificación son sintéticos y sirven solo para comprobar la implementación. No son parámetros de la planta ni una recomendación de dimensionamiento.

Los casos adicionales del issue 02 también son **verificación sintética**: sus entradas y procedencia matemática están en [`tests/fixtures/deterministic_cases.json`](../tests/fixtures/deterministic_cases.json) y en la [verificación determinística](../docs/verificacion-deterministica.md). Incluyen truncamiento asimétrico, colas de la Normal y límites numéricos. La [verificación del módulo compartido](../docs/distribuciones-compartidas.md) añade polinomios Beta de formas enteras y normalizaciones factoriales. No agregan campos al esquema ni valores experimentales. Ivett aceptó casos, tamaño de muestra y Hoeffding solo para PCG64 bajo independencia; [confirmó `20261202`](https://github.com/Jaimewww/simulacion-parque-solar/issues/2#issuecomment-7378839787) exclusivamente para los cuatro casos del contraste estadístico, no como semilla del experimento. La referencia determinística no recibe semilla ni consume números aleatorios. El contraste queda a cargo del issue 04 y no se ejecutó en el issue 02.

## Procedencia de parámetros

Cada valor experimental necesita, como mínimo, cuatro datos:

| Campo | Contenido | Ejemplo de forma |
| --- | --- | --- |
| Fuente | Documento, tabla, medición o supuesto | «Tabla II del informe de referencia», «supuesto sintético del equipo» |
| Unidad | Unidad física del valor | `kWh`, `USD/kWh`, `adimensional` |
| Rango o justificación | Por qué ese valor es plausible | «Racha nublada más larga que la media: `pn` reducido» |
| Estado | Vigente, pendiente o descartado | `pendiente de aprobación` |

Reglas:

- Sin fuente declarada, el parámetro no entra. No se rellena un hueco con un número plausible.
- Los supuestos sintéticos se declaran como tales, con su justificación y su efecto esperado.
- Nada de datos reales de la planta, mediciones privadas ni documentos internos compartidos: el repositorio es público.
- Si un parámetro cambia, se actualiza su fila y se anota el valor anterior como histórico, no se borra la traza.

## Tolerancias

| Tolerancia | Valor | Uso | Estado |
| --- | --- | --- | --- |
| Tolerancia de prueba | `1e-9` absoluta | Comparar cálculos manuales con la implementación | Definida |
| Tolerancia experimental | — | Aceptar diferencias entre corridas y modelos | **Pendiente**; no se puede fijar antes de tener réplicas y error estándar |

La tolerancia de prueba no se reutiliza como tolerancia experimental. Una prueba con `1e-9` verifica aritmética; un experimento con réplicas necesita un criterio estadístico, no absoluto.

## Convenciones de archivos

| Ruta | Contenido | Estado |
| --- | --- | --- |
| `config/` | Un archivo por tipo de corrida: prueba, piloto, precisión | Las rutas y el formato se deciden en el issue 03 |
| `tests/fixtures/` | Datos numéricos versionados de los casos de verificación, sin aserciones | `balance_cases.json` con las Tablas III–V |
| `results/` | Salidas de ejecuciones (CSV, figuras, resúmenes) | Ignorado por Git; no se versiona |

El archivo de fixtures contiene solo datos esperados. Las aserciones viven en las pruebas, no en el fixture.

## Antes de aprobar una configuración

- [ ] Todo parámetro tiene unidad y rango válido.
- [ ] Todo parámetro tiene procedencia declarada en esta tabla.
- [ ] La configuración de prueba y la de experimento están en archivos distintos.
- [ ] La tolerancia usada corresponde al tipo de comparación.
- [ ] No hay datos privados ni resultados definitivos presentados como tales.

## Siguiente paso

El issue 03 define los archivos de configuración, el esquema y la tabla de procedencia: [`../docs/issues/primera-ronda/03-configuracion-procedencia.md`](../docs/issues/primera-ronda/03-configuracion-procedencia.md). El modelo completo está en [`../docs/modelo.md`](../docs/modelo.md).
