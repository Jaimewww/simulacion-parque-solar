# Configuración y diccionario de datos

Todo parámetro que usa el simulador se declara aquí: nombre, símbolo, unidad, rango válido, valor de referencia y procedencia. La regla es dura: **un parámetro sin procedencia declarada no llega al código**. Hoy no existe configuración final ni configuración experimental aprobada; lo único definido son los parámetros sintéticos de verificación de la Tabla II.

## Ruta rápida

1. Si vas a implementar o probar: usa `config/prueba/balance.json`, los parámetros de este documento y los datos de `tests/fixtures/`.
2. Si vas a preparar una corrida experimental: completa `config/experimento/piloto.json` con fuentes aprobadas; no copies valores de prueba a un experimento.
3. Si agregas un parámetro: agrégalo al esquema, a ambas configuraciones y a la tabla con unidad, rango y procedencia en el mismo pull request.

## Dos tipos de configuración

| Tipo | Para qué | Valores | Estado |
| --- | --- | --- | --- |
| **Configuración de prueba** | Verificar la implementación matemática contra cálculos manuales | Sintéticos, pequeños, fijos: Tabla II y trayectorias de las Tablas III–V | Definidos en [`../docs/modelo.md`](../docs/modelo.md) y en el issue 01 |
| **Configuración de experimento** | Ejecutar el piloto, la corrida de precisión y las gráficas | Parámetros declarados con procedencia, semilla maestra, malla de `K`, número de réplicas | `config/experimento/piloto.json` existe como plantilla; **todos sus valores están pendientes y no puede ejecutarse** |

Mezclar ambas es el error más caro de este proyecto: un valor de prueba en un experimento produce resultados sin sentido y difíciles de detectar.

[`experimento/escenario-sintetico-base.json`](experimento/escenario-sintetico-base.json) registra el escenario sintético aprobado, con unidades y procedencia por parámetro. No reemplaza la plantilla incompleta ni la configuración de verificación, y no contiene mediciones de planta.

## Esquema, carga y ejecución

Los archivos son JSON plano, sin comentarios y sin dependencias externas de lectura. El cargador está en `src/solar_sim/configuracion.py` y no aplica defaults: todo campo faltante o desconocido produce `ErrorConfiguracion` con el atributo `campo`. Cuando corresponde, también expone `rango`. Las claves duplicadas se rechazan en cualquier nivel del JSON para evitar que un valor sustituya silenciosamente a otro; las estructuras inválidas y los números no representables también se informan mediante `ErrorConfiguracion`.

| Campo | Contenido y validación |
| --- | --- |
| `tipo` | `prueba` o `experimento` |
| `horizonte_dias` | Entero `> 0`, en días |
| `malla_k` | Lista de números no negativos, estrictamente creciente, sin duplicados y con `0` |
| `s0` | Número en `[0, 1]` |
| `eta_c`, `eta_d` | Números en `(0, 1]` |
| `g_max` | Número `> 0`, en kWh |
| `c_k`, `c_ens` | Números `> 0`, en USD/kWh |
| `regimenes.despejado` y `regimenes.nublado` | Objetos con `alpha > 1`, `beta > 1` y `0 < p <= 1`. La media Beta nublada debe ser menor que la despejada. |
| `mu` | Número finito, en kWh |
| `sigma` | Número `> 0`, en kWh |
| `d_min`, `d_max` | Números en kWh con `0 <= d_min < d_max` |
| `semilla` | Entero; opcional en `prueba` y obligatorio en `experimento` |
| `clima_inicial` | `despejado` o `nublado`; opcional en `prueba` y obligatorio en `experimento` |
| `tolerancia` | Número finito `>= 0` en kWh; opcional en `prueba` y obligatorio en `experimento` |
| `replicas` | Entero `> 0` |
| `procedencia` | Una entrada por cada parámetro presente |

Para ejecutar un estudio experimental, `horizonte_dias` debe ser `7300` y `malla_k` debe registrar las cinco capacidades calculadas con `Kref` (o `Ddet` si `Kref = 0`). La ampliación conserva esa malla inicial y se informa en los resultados. Las configuraciones `prueba` pueden conservar la malla de un caso manual; el flujo del estudio usa la malla calculada.

Cada entrada de `procedencia` contiene exactamente `fuente`, `unidad`, `justificacion` y `estado`. Los parámetros de los regímenes usan rutas como `regimenes.despejado.alpha`. Los estados admitidos son `vigente`, `pendiente` y `descartado`.

La API separa dos operaciones:

```python
from solar_sim.configuracion import cargar_configuracion, validar_para_ejecucion

configuracion = cargar_configuracion("config/prueba/balance.json")
validar_para_ejecucion(configuracion)
```

- `cargar_configuracion(ruta)` lee y valida el esquema. Solo una plantilla `experimento` puede cargar valores o procedencias `pendiente`.
- `validar_para_ejecucion(configuracion)` exige valores concretos y procedencia `vigente`. Si faltan valores, produce `ConfiguracionPendienteError` y expone sus rutas en el atributo `faltantes`; un parámetro `descartado` tampoco puede ejecutarse.

### Semilla y reparto por réplica

La semilla maestra es un entero explícito: el cargador no genera una ni sustituye una semilla ausente. El contrato compartido con el issue 04 es que cada réplica recibe un tramo no solapado del LCG, obtenido por avance de estado, con consumo auditado y presupuesto propio. Exceder ese presupuesto es un error; los tramos no solapados no se declaran independientes solo por no compartir índices. Si se usa PCG64, los flujos por réplica se crean con `SeedSequence.spawn`.

Ivett (`ivecanahi`) [confirmó en el issue 02](https://github.com/Jaimewww/simulacion-parque-solar/issues/2#issuecomment-7378839787) la semilla `20261202` **exclusivamente para los cuatro contrastes de muestreadores**, junto con el uso de `SeedSequence.spawn` para PCG64 y la separación entre ese contraste y la referencia determinística. Esa semilla no es la semilla maestra del experimento y no se copia al piloto. Los antecedentes y alcances están en [`../docs/distribuciones-compartidas.md`](../docs/distribuciones-compartidas.md).

Para el issue 03, Doménica transmitió la respuesta de Ivett: **«Sí, entero obligatorio. Usa esa semilla para pruebas, no pasa nada»**. Ese «sí» respondió a la interfaz descrita arriba y autoriza incorporar `20261202` únicamente a `config/prueba/balance.json`. La semilla numérica del piloto y el presupuesto de cada tramo del experimento siguen pendientes; la plantilla experimental conserva sus marcadores `pendiente`.

## Diccionario de datos

| Parámetro | Símbolo | Unidad | Rango o valor de prueba | Fuente | Justificación | Estado |
| --- | --- | --- | --- | --- | --- | --- |
| Horizonte de simulación | `T` | días | 7.300 (20 años) | Decisión del modelo, [`../docs/modelo.md`](../docs/modelo.md) | Horizonte definido para el experimento | `vigente` |
| Malla de capacidades | `𝒦` | kWh | Incluye `K = 0`; valores exactos pendientes | Issue 05 | Debe cubrir el mínimo sin quedar en el borde | `pendiente` |
| Capacidad de referencia (prueba) | `K` | kWh | 100 | Tabla II, sintético | Permite reproducir los cálculos manuales | `vigente` |
| Fracción inicial de carga | `s₀` | adimensional | `0 ≤ s₀ ≤ 1`; prueba `0,50` | Tabla II, sintético | Inicia la batería a media carga para verificar descarga y agotamiento | `vigente` |
| Energía inicial | `B₀ = s₀K` | kWh | Prueba `50` con `K = 100` | Derivado de la Tabla II | Resulta de aplicar `s₀` a la capacidad de prueba | `vigente` |
| Eficiencia de carga | `ηc` | adimensional | `0 < ηc ≤ 1`; prueba `0,90` | Tabla II, sintético | Verifica la pérdida al almacenar el excedente | `vigente` |
| Eficiencia de descarga | `ηd` | adimensional | `0 < ηd ≤ 1`; prueba `0,80` | Tabla II, sintético | Verifica la pérdida al entregar energía de la batería | `vigente` |
| Generación máxima de referencia | `Gₘₐₓ` | kWh | Prueba `200`; configuración de medias `180` | Tabla II y caso 3, sintéticos | Fija una escala de generación con resultados manuales conocidos | `vigente` |
| Costo unitario de inversión | `cK` | USD/kWh | Prueba `100` | Tabla II, sintético | Permite verificar el costo sin representar una cotización | `vigente` |
| Penalización unitaria | `cENS` | USD/kWh | Prueba `200` | Tabla II, sintético | Permite verificar la penalización sin asignar un costo real | `vigente` |
| Parámetros Beta, régimen despejado | `αd`, `βd` | adimensional | `> 1`; configuración de medias `4`, `2` | Caso 3, sintético | Producen una media Beta teórica conocida | `vigente` |
| Parámetros Beta, régimen nublado | `αn`, `βn` | adimensional | `> 1`; configuración de medias `2`, `4` | Caso 3, sintético | Producen una media Beta teórica conocida | `vigente` |
| Probabilidad de fin de racha despejada | `pd` | adimensional | `0 < pd ≤ 1`; configuración de medias `0,25` | Caso 3, sintético | Fija una duración esperada de racha verificable | `vigente` |
| Probabilidad de fin de racha nublada | `pn` | adimensional | `0 < pn ≤ 1`; configuración de medias `0,50` | Caso 3, sintético | Fija una duración esperada de racha verificable | `vigente` |
| Media de demanda | `μ` | kWh | Configuración de medias `100` | Caso 3, sintético | Centra la demanda en el intervalo de truncamiento | `vigente` |
| Desviación de demanda | `σ` | kWh | `> 0`; configuración de medias `10` | Caso 3, sintético | Permite verificar la Normal truncada | `vigente` |
| Límites de truncamiento de demanda | `Dₘᵢₙ`, `Dₘₐₓ` | kWh | `0 ≤ Dₘᵢₙ < Dₘₐₓ`; configuración de medias `[80, 120]` | Caso 3, sintético | Dan un truncamiento simétrico con media conocida | `vigente` |
| Semilla maestra | — | entero | Pendiente | Issue 03 (reproducibilidad) | Debe registrarse para reproducir cada corrida | `pendiente` |
| Semilla de verificación | — | entero | `20261202` | Confirmación de Ivett transmitida por Doménica | Reproduce las pruebas; no se usa como semilla maestra del experimento | `vigente` |
| Número de réplicas | `n` | adimensional | 1 en pruebas; `10.001` en la corrida de precisión | [`../docs/modelo.md`](../docs/modelo.md) | Una réplica verifica el piloto; la cota define la precisión planificada | `vigente` |
| Constantes del LCG | `m`, `a`, `c` | adimensional | `2³²`, `1.664.525`, `1.013.904.223` | Configuración didáctica del modelo | Fijan la recurrencia que debe reproducir el generador | `vigente` |
| Tolerancia de prueba | — | unidad de la magnitud | `1e-9` absoluta | Criterio de verificación | Compara cálculos determinísticos con resultados manuales | `vigente` |
| Tolerancia experimental | — | — | **Pendiente de definición** | Se fija con la corrida de precisión | Requiere réplicas y error estándar; no equivale a la tolerancia de prueba | `pendiente` |

Los valores de la tabla de verificación son sintéticos y sirven solo para comprobar la implementación. No son parámetros de la planta ni una recomendación de dimensionamiento.

Los casos adicionales del issue 02 también son **verificación sintética**: sus entradas y procedencia matemática están en [`tests/fixtures/deterministic_cases.json`](../tests/fixtures/deterministic_cases.json) y en la [verificación determinística](../docs/verificacion-deterministica.md). Incluyen truncamiento asimétrico, colas de la Normal y límites numéricos. La [verificación del módulo compartido](../docs/distribuciones-compartidas.md) añade polinomios Beta de formas enteras y normalizaciones factoriales. No agregan campos al esquema ni valores experimentales. Ivett aceptó casos, tamaño de muestra y Hoeffding solo para PCG64 bajo independencia; [confirmó `20261202`](https://github.com/Jaimewww/simulacion-parque-solar/issues/2#issuecomment-7378839787) exclusivamente para los cuatro casos del contraste estadístico, no como semilla del experimento. La referencia determinística no recibe semilla ni consume números aleatorios. El contraste queda a cargo del issue 04 y no se ejecutó en el issue 02.

## Procedencia de parámetros

Cada valor experimental necesita, como mínimo, cuatro datos:

| Campo | Contenido | Ejemplo de forma |
| --- | --- | --- |
| Fuente | Documento, tabla, medición o supuesto | «Tabla II del informe de referencia», «supuesto sintético del equipo» |
| Unidad | Unidad física del valor | `kWh`, `USD/kWh`, `adimensional` |
| Justificación | Por qué ese valor es plausible | «Racha nublada más larga que la media: `pn` reducido» |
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

El campo JSON `tolerancia` es el umbral de apagón diario: se aplica solo al indicador, no a la ENS ni al costo. Es distinto de `1e-9`, que comprueba aritmética en las pruebas, y del criterio estadístico para comparar los modelos.

## Convenciones de archivos

| Ruta | Contenido | Estado |
| --- | --- | --- |
| `config/` | Un archivo por tipo de corrida: prueba, piloto, precisión | JSON con el esquema de este documento; existen `prueba/balance.json` y la plantilla `experimento/piloto.json` |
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

La configuración de prueba puede cargarse y validarse. Antes de ejecutar el piloto hay que sustituir cada `pendiente` de `config/experimento/piloto.json` por un valor con fuente aprobada, registrar la semilla y confirmar con Ivett el reparto por réplica. La especificación permanece en [`../docs/issues/primera-ronda/03-configuracion-procedencia.md`](../docs/issues/primera-ronda/03-configuracion-procedencia.md) y el modelo completo está en [`../docs/modelo.md`](../docs/modelo.md).
