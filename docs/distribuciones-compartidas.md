# Módulo compartido y acuerdos entre los issues 02 y 04

Las fuentes del acuerdo son la [respuesta inicial de Ivett](https://github.com/Jaimewww/simulacion-parque-solar/issues/2#issuecomment-7365686805) y su [confirmación del 3 de diciembre de 2026](https://github.com/Jaimewww/simulacion-parque-solar/issues/2#issuecomment-7378839787), ambas bajo `ivecanahi`. Aceptó los cuatro puntos de la [propuesta histórica](propuesta-acuerdos-issue-02.md), con ajustes de ejecución y responsabilidades. El módulo matemático está implementado y sus cuatro firmas fueron aceptadas explícitamente. La coordinación propia del issue 02 está confirmada; las verificaciones experimentales asignadas al issue 04 se realizarán después de integrar el PR #10.

## Acuerdos confirmados y ajustes

| Punto | Confirmación de Ivett y alcance |
| --- | --- |
| Medias comunes | Mismos soportes, parámetros, unidades y truncamiento; medias Beta `alpha/(alpha+beta)` y Normal truncada con `phi/Phi`. Confirmó los valores oficiales y el caso asimétrico `102,29637179091329 kWh` |
| Contraste de medias | Cuatro casos, `100000` valores aceptados por caso, `m=4`, error familiar `alpha=0,01`, cota de Hoeffding con unión. Solo PCG64 mediante `SeedSequence.spawn`, bajo la hipótesis de independencia; para LCG únicamente diferencias descriptivas, sin cobertura garantizada |
| Fuente numérica común | Módulo `solar_sim.distribuciones` sin RNG, NumPy, configuración ni balance. Firmas canónicas: `standard_normal_pdf`, `standard_normal_cdf`, `beta_mean`, `beta_pdf`. Víctor realiza la extracción; Ivett conserva `muestreo.densidad_beta(x, alpha, beta)` mediante un adaptador posterior |
| Consumo de aleatoriedad | Confirmó cero uniformes, propuestas y extracciones del LCG/PCG64; sin semilla ni reserva de tramo para la referencia determinística |

La respuesta incluye condiciones adicionales que no se omiten:

- **Ajuste A:** fijar la semilla por acuerdo en el hilo antes de ejecutar y registrarla en el PR. Ivett confirmó **`20261202` para los cuatro casos de 100.000 valores aceptados cada uno**. Es exclusivamente una semilla de verificación del contraste; no define la semilla maestra del experimento ni se usa en la referencia determinística.
- **Ajuste B:** las cotas de Hoeffding corresponden únicamente al contraste PCG64 bajo independencia; el LCG no adquiere garantías estadísticas por usar tramos no solapados.
- **Ajuste C:** Ivett agrega una prueba nueva en `tests/test_muestreo.py`, sin reemplazar TC-07, TC-09 ni TC-10. Si 400.000 aceptados resultan demasiado costosos para la suite, documentará el script en `results/diagnostico/`. Los resultados observados, casos, semilla y `n` se registrarán al ejecutar esa verificación del issue 04; no se atribuyen al issue 02.
- La respuesta inicial pedía coordinar el orden de merge y comprobar las suites de ambas ramas. La confirmación posterior establece la secuencia exacta: **primero PR #10 (issue 02), después PR #8 (issue 04)**. Ivett rebasará el #8 cuando el #10 esté en `main`, implementará su adaptador y ejecutará la suite completa de su rama. Esa ejecución posterior no se presenta como realizada ni como condición previa al merge del #10.

La [propuesta de Víctor de semilla y orden](https://github.com/Jaimewww/simulacion-parque-solar/issues/2#issuecomment-7366333777) quedó confirmada en el comentario final enlazado. El PR #10 puede pasar a revisión con `Closes #2` una vez repetidos sus controles propios. No se ejecutó la corrida estadística de los cuatro casos ni se afirma haber verificado la rama adaptada de Ivett.

## Responsabilidades posteriores del issue 04

Ivett conserva en su rama, después de integrar el PR #10:

- El adaptador `muestreo.densidad_beta(x, alpha, beta)` a `beta_pdf`, sin cambiar su firma pública.
- La prueba estadística nueva en `tests/test_muestreo.py`, preservando TC-07, TC-09 y TC-10.
- La prueba en `tests/test_rng.py` que intercala la referencia determinística y comprueba `consumo` y `estado` de `GeneradorLCG`, además de repetibilidad.
- El contraste de los cuatro casos (400.000 valores aceptados), con la semilla acordada; Hoeffding solo para PCG64 bajo las hipótesis de independencia y acotación correspondientes. Las diferencias del LCG son descriptivas y no acreditan garantías de cobertura.
- La comprobación de compatibilidad con `alpha>1` y `beta>1`. `beta_pdf` rechaza valores menores o iguales a 1 mediante `ValueError`; Ivett indicó que sus muestreadores ya exigen `>1`, pero verificará y reportará el efecto al ejecutar su suite adaptada.

Estas tareas y el rebase del PR #8 corresponden a Ivett. No se implementan desde el issue 02 ni se modifican sus archivos o su rama. Su verificación posterior no es un resultado de las 69 pruebas propias del PR #10.

## Interfaces implementadas

```python
standard_normal_pdf(z: float) -> float
standard_normal_cdf(z: float) -> float
beta_mean(alpha: float, beta: float) -> float
beta_pdf(x: float, alpha: float, beta: float) -> float
```

Todas las entradas y retornos son **adimensionales**. Se rechazan booleanos, NaN y argumentos no reales mediante `ValueError`.

| Función | Dominio y retorno |
| --- | --- |
| `standard_normal_pdf` | `z` real, incluidos `±inf`; `exp(-z*z/2)/sqrt(2*pi)`. Ambos límites infinitos devuelven cero; puede haber subdesbordamiento en colas |
| `standard_normal_cdf` | Mismo dominio; retorna probabilidad en `[0,1]`, con límites 0 y 1. Usa `erfc` en la cola negativa y `erf` para el resto; la cola positiva lejana puede redondear a 1 |
| `beta_mean` | Formas finitas `alpha,beta>1`, según el modelo. Calcula `alpha/(alpha+beta)` con escalado para evitar desbordamiento de la suma |
| `beta_pdf` | `x` real finito, formas finitas `>1`, validadas incluso fuera del soporte. Retorna cero fuera de `(0,1)`, incluidos los extremos, donde la densidad es cero para estas formas. La densidad interior puede superar 1 y no se recorta |

`beta_pdf` evalúa `lgamma(alpha+beta)-lgamma(alpha)-lgamma(beta)+(alpha-1)*log(x)+(beta-1)*log1p(-x)` y exponencia la suma. Se permite subdesbordamiento de la densidad a cero, pero se informa `ValueError` si la suma de formas, normalización o densidad no es representable. También se rechazan formas extremas cuando la suma de resoluciones `ulp` de los términos logarítmicos alcanza una unidad: esa pérdida puede alterar la densidad por un factor de `e`, y no se debe devolver un cero espurio en una moda alta. No se garantiza precisión absoluta uniforme para formas arbitrariamente grandes; las cotas de verificación pertenecen a los casos sintéticos ejecutados.

El validador privado `_check_real` se comparte internamente con `deterministico`; no agrega una firma pública acordada ni cambia sus unidades. La media de demanda truncada, los pesos climáticos y el balance permanecen en `deterministico`, porque su contrato incluye energía, regímenes o trayectorias. Usan las funciones canónicas importadas y no duplican sus implementaciones.

Los imports anteriores siguen funcionando y apuntan a los mismos objetos:

```python
from solar_sim.deterministico import beta_mean, standard_normal_pdf, standard_normal_cdf
from solar_sim.distribuciones import beta_pdf
```

No se modificó la rama de Ivett ni se creó un segundo muestreador. El módulo está disponible para que ella cambie su función `densidad_beta` por el adaptador preservando la firma aceptada. El contraste conjunto y la prueba del contador son verificaciones posteriores de su issue; la disponibilidad de su código en el PR #8 no equivale a que su rama adaptada esté validada.

## Verificación real y TDD

- Commit rojo **`4fffd8f`**: 21 pruebas nuevas escritas antes de crear el módulo. Las 48 anteriores pasaron; el módulo nuevo falló al importar por ausencia de `solar_sim.distribuciones`. `unittest`: 49 entradas, un error, salida 1. No se ejecutaron aún los 21 métodos nuevos en esa fase.
- Fase verde final: **69 aprobadas, 0 fallidas y 0 errores** con Python 3.13.14; no se modificaron las 48 pruebas anteriores. Los 21 casos nuevos cubren firmas, aliases, límites, dominios, polinomios Beta exactos, normalización, primer momento, formas grandes, neutralidad de imports y estado aleatorio.
- Se añadió antes de corregirlo un caso de pérdida de resolución para `alpha=beta=1e100`: falló por no emitir `ValueError` y luego pasó con la validación numérica. El registro local está en `.venv/issue2-distributions-extreme-red.txt`.
- Las medias y los hashes de tres trayectorias completas coincidieron exactamente antes/después de extraer. Se conservaron los casos de déficit, equilibrio de 7.300 días y excedente.
- Comprobación independiente: **1.215** valores Beta con formas enteras `2..10` y puntos racionales `i/16`, contrastados con normalizaciones factoriales exactas; error máximo observado aproximadamente `1,91e-14`.
- Se verificaron tres densidades de formas semienteras contra identidades con `pi` y **11** valores CDF Normal contra integración Simpson de su densidad; diferencia máxima aproximada `2,22e-16`.
- El caso `Beta(1000,1000)` en `x=0,5` se contrastó con normalización entera exacta calculada con `Decimal` a 65 dígitos: `35,678022291708641460476134476414928769369840105161656269177787932`. Las formas polinómicas unitarias `(2,2)`, `(4,2)`, `(2,4)`, `(3,3)` y `(3,4)` provienen de factoriales, no de valores ajustados a la implementación.
- Se preservaron las comprobaciones anteriores de 40 intervalos Normal, 64 casos climáticos y 540 trayectorias; los errores siguen bajo `1e-9` en las magnitudes verificadas. `pip check` y `git diff --check` pasaron.

Todos estos son cálculos y pruebas **determinísticos**, sin ejecutar la nueva prueba estadística ni consumir muestras PCG64/LCG. Los logs completos y las instantáneas de trabajo permanecen en `.venv`, ignorado por Git. No se versionan resultados experimentales.

## Declaración de asistencia de IA

Por instrucción de Víctor, Codex asistió en consultar las respuestas oficiales, redactar la solicitud de confirmación de semilla/orden, crear primero las pruebas, extraer las funciones, revisar estabilidad, verificar valores independientemente y documentar los resultados y acuerdos confirmados. Los commits se realizan con la identidad de Víctor. Esta declaración no atribuye a Ivett resultados de su rama que aún no se observaron ni acredita una revisión humana independiente del PR completo.
