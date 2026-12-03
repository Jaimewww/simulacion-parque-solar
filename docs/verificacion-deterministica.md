# Verificación de la referencia determinística — Issue 02

Implementación de las ecuaciones (13)–(16) de `docs/informe-referencia.md` y de la [especificación del issue 02](issues/primera-ronda/02-referencia-deterministica.md). Todos los valores son sintéticos y sirven para verificar aritmética y comportamiento, no para dimensionar una planta ni presentar resultados experimentales.

## Alcance y dependencia

El módulo `src/solar_sim/deterministico.py` calcula las medias teóricas y una trayectoria de generación y demanda constantes. Reutiliza `solar_sim.balance.balance_trajectory` y devuelve su mismo `TrajectoryBalance`. No duplica ecuaciones de batería, no consume números pseudoaleatorios ni tramos del LCG, y no agrega dependencias de ejecución.

El PR #6 fue integrado por Jaime el 2 de diciembre de 2026 mediante el commit de merge `2e2c5dd6b90447b246ecdfec0566c130ed20256c`, cuyos padres son `3db9fa1` y el commit aprobado `ca4fad6`. La dependencia técnica está integrada; el issue 01 todavía figura abierto administrativamente y no se modificó su estado.

Se actualizó `main` local por fast-forward y se rebasaron exclusivamente los dos commits del issue 02 sobre ese merge. Antes se creó la referencia local `backup/2-referencia-deterministica-before-main-3b11e8b`, que conserva íntegros los commits originales. `git range-diff` confirmó igualdad de ambos parches: `dabb5e8` pasó a `2ea0e3c` (pruebas) y `3b11e8b` a `1fedc8b` (implementación). El rebase no produjo conflictos ni cambió el árbol de archivos. Un commit posterior de documentación registra esta actualización y la propuesta de coordinación.

La rama está basada en `main` y su diff contiene exclusivamente la contribución del issue 02 y la extracción matemática que Ivett nos asignó. La confirmación final de Ivett permite preparar el PR #10 para revisión con `Closes #2`: la semilla y el orden están acordados, y las verificaciones de su rama se realizarán en el issue 04 después de integrar el #10. No se cierra manualmente el issue ni se afirma que esas verificaciones posteriores ya se hayan ejecutado.

## Fórmulas e interfaces

| Función | Entradas y restricciones | Retorno y fundamento |
| --- | --- | --- |
| `stationary_weights(pd, pn)` | Probabilidades finitas adimensionales en `(0,1]` | `(wd, wn)`, adimensionales; duraciones medias `1/p`, equivalentes a `wd=pn/(pd+pn)`, `wn=pd/(pd+pn)` |
| `beta_mean(alpha, beta)` | Formas finitas adimensionales `>1`, según el modelo | Esperanza adimensional `alpha/(alpha+beta)`; se escala el cociente para evitar desbordamiento |
| `mean_irradiance(...)` | Formas y probabilidades por régimen; media nublada estrictamente menor que despejada | `Ī=wd·E[Id]+wn·E[In]`, adimensional |
| `deterministic_generation(Gmax, irradiance)` | `Gmax>=0` finito en kWh; irradiancia adimensional en `[0,1]` | `Gdet=Gmax·Ī`, energía diaria en kWh |
| `standard_normal_pdf(z)` | Valor estandarizado adimensional real, incluidos límites `±∞`; excluye NaN | `φ(z)=exp(−z²/2)/√(2π)`, adimensional |
| `standard_normal_cdf(z)` | Mismo dominio que `φ` | `Φ(z)`, probabilidad en `[0,1]`, mediante `erf`/`erfc` |
| `truncated_normal_mean(mu, sigma, lower, upper)` | Todas en kWh; `mu` finita, `sigma>0` finita, `lower>=0` finito y `upper>lower`; `+∞` solo como límite superior analítico | `Ddet=mu+sigma·[φ(a)−φ(b)]/[Φ(b)−Φ(a)]`, en kWh, con `a=(lower−mu)/sigma`, `b=(upper−mu)/sigma` |
| `deterministic_trajectory(Gdet, Ddet, ...)` | Energías finitas no negativas en kWh; horizonte entero positivo en días; `K>=0`, `s0∈[0,1]`, eficiencias en `(0,1]`, tarifas finitas no negativas USD/kWh y tolerancia explícita no negativa kWh | Balance compartido: flujos y ENS en kWh, apagón booleano y costos USD. Reinicia `B0=s0·K` y repite las constantes durante `T` días |
| `analytical_unserved_energy(Gdet, Ddet, ...)` | Mismas condiciones de horizonte, generación, demanda, capacidad, `s0` y eficiencia de descarga | `Edet=max[T·(Ddet−Gdet)−eta_d·B0,0]`, en kWh; solo para generación y demanda constantes |

Para un déficit constante no hay recarga: la batería solo puede entregar `eta_d·B0` kWh, lo que justifica la expresión de `Edet`. Con equilibrio o excedente constante, no existe ENS y el resultado es cero. La eficiencia de carga no aparece en esta identidad porque no se alternan déficit y excedente.

Los argumentos numéricos nuevos rechazan NaN, infinitos salvo los límites normales documentados y valores booleanos en sus validaciones propias. El balance compartido valida las tarifas y los parámetros físicos que recibe. El horizonte es explícito: 7.300 días en el modelo, con horizontes menores en las verificaciones manuales. La tolerancia de apagón se transmite sin recortar ENS ni costos.

La probabilidad de truncamiento se evalúa con diferencias de `erfc` en colas del mismo signo para evitar restar dos CDF próximas a uno. La diferencia de densidades usa `expm1`. Si el intervalo estandarizado colapsa por redondeo, la probabilidad subdesborda a cero o el resultado no puede representarse finito dentro del intervalo, se informa `ValueError`; no se sustituye silenciosamente por `mu`. La biblioteca estándar no garantiza resolver intervalos arbitrariamente estrechos o colas extremas con una precisión absoluta uniforme.

## Casos y procedencia

Los datos de TC-01–TC-07 se leen de `tests/fixtures/deterministic_cases.json`; las aserciones están en `tests/test_deterministico.py` y usan tolerancia absoluta `1e-9` en cada unidad.

| Caso | Verificación y resultado esperado | Fuente |
| --- | --- | --- |
| TC-01 | `wd=2/3`, `wn=1/3` | Issue 02, duraciones `4` y `2` días |
| TC-02 | `Ī=5/9` | Medias Beta `2/3` y `1/3`, ponderadas por TC-01 |
| TC-03 | `Gdet=100 kWh` | `Gmax=180 kWh`, TC-02 |
| TC-04 | `Ddet=100 kWh` | `mu=100`, `sigma=10`, intervalo simétrico `[80,120] kWh` |
| TC-05 | `q=[20,20,0]`, `B=[25,0,0]`, `ENS=[0,0,20] kWh` | Tabla V: tres días, `Gdet=80`, `Ddet=100`, `K=100`, `s0=0,5`, `eta_c=0,9`, `eta_d=0,8` |
| TC-06 | Acumulado diario y `Edet(100)=20 kWh` | Ecuación (16), entradas de TC-05 |
| TC-07 | Durante 7.300 días: `B=50 kWh`, `ENS=0`, `A=False` | Equilibrio obtenido con las medias de TC-01–TC-04 |
| Truncamiento asimétrico | `mu=100`, `sigma=10`, `[90,120] kWh`: `102,29637179091329 kWh` | Integración independiente de momentos de la densidad, no se copia la implementación de CDF |
| Cola positiva | `mu=0`, `sigma=1`, `[8,9] kWh`: `8,121188992979796 kWh` | Simpson compuesto independiente con 20.000 paneles |
| Cola inferior despreciable | `mu=100`, `sigma=10`, `[0,1000] kWh`: diferencia con `mu` menor que `1e-9 kWh` | `lower` está diez desviaciones por debajo de la media |
| Límite solo inferior | `mu=0`, `sigma=1`, `[0,+∞) kWh`: `√(2/π) kWh` | Identidad de la media de una seminormal |

Para el caso asimétrico se calculó, antes de implementar el módulo:

```text
100 + 10 * integral(z*exp(-z²/2), z=-1..2)
           / integral(exp(-z²/2), z=-1..2)
= 102.29637179091328968615407780009094044184672171513647830531366250 kWh
```

El valor se obtuvo con `decimal`, precisión de 65 dígitos y 250 términos de la serie integrada de `exp(−z²/2)`. Se contrastó además con Simpson de 20.000 paneles. No se cambiaron los valores numéricos esperados para hacer pasar las pruebas.

El borde `lower=0`, `upper→∞` conserva el truncamiento inferior; no implica en general que la media sea `mu`. El acercamiento a `mu` se prueba con `mu/sigma=10`, y la seminormal comprueba que no se haya generalizado indebidamente esa aproximación.

Otros datos sintéticos de robustez: `p=1`, probabilidades iguales `1e-310` y formas Beta iguales `1e308`; comprueban límites y estabilidad algebraica, no regímenes experimentales. La cuadrícula unitaria de trayectorias usa `K∈{0;0,1;100;1000} kWh`, `s0∈{0;0,5;1}`, `eta_d∈{0,1;0,8;1}`, `Gdet∈{0;80;100;120} kWh`, `Ddet=100 kWh` y `T∈{1;3;365}` días. Todas las combinaciones se comparan con `Edet` y los límites físicos.

## Evidencia TDD y verificación ejecutada

Entorno observado: Python 3.13.14 en `.venv`, paquete instalado en modo editable. No se ejecutaron otras versiones de Python.

1. Antes de crear `deterministico.py`, se escribieron el fixture y 31 métodos de prueba, incluidos TC-01–TC-07. Se verificó que el archivo de pruebas tenía sintaxis válida y que el módulo de implementación no existía.
2. Se ejecutó `.\.venv\Scripts\python.exe -m unittest discover -s tests -v` desde la raíz. Las 17 pruebas originales pasaron; el nuevo módulo de pruebas no pudo importarse: `ModuleNotFoundError: No module named 'solar_sim.deterministico'`. `unittest` contabilizó 18 entradas, con un error de importación y salida 1. No significa que se hubieran ejecutado los 31 métodos nuevos.
3. Se conservó esa fase en el commit independiente `dabb5e8`, `test: define deterministic reference acceptance cases`, sin implementación. Su mensaje registra el fallo observado y la asistencia de IA.
4. Después se implementó el módulo y la suite pasó: **48 pruebas, 0 fallos, 0 errores**, incluidas las 17 originales y las 31 nuevas. La nueva prueba de preservación recorre los fixtures originales antes y después de una ejecución determinística, comprobando también los costos.

Después del rebase se reprodujo el rojo desde una copia aislada del commit de pruebas `2ea0e3c`, con `PYTHONPATH` apuntando a esa copia y Python con `-S` para excluir la instalación editable actual. Se observaron nuevamente 17 pruebas originales aprobadas y un error de importación por ausencia de `solar_sim.deterministico` (18 entradas, salida 1). El resultado está en `.venv/issue2-red-rebased.txt`. La suite de la rama actual volvió a pasar: **48 pruebas, 0 fallos y 0 errores**; el merge de `main` no añadió pruebas adicionales a las 17 originales. También pasaron `pip check`, `git diff --check` y `git diff --check main...HEAD`. El log posterior a la actualización está en `.venv/issue2-green-after-main.txt`.

Comandos de verificación desde PowerShell:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m pip check
git diff --check
```

`pip check` informó `No broken requirements found.` y `git diff --check` terminó sin errores. Los logs completos de trabajo se conservan localmente en `.venv/issue2-red.txt` y `.venv/issue2-green-first.txt`, ignorados por Git. No se versionan artefactos temporales ni resultados de experimentos.

Se ejecutó además un script local independiente, `.venv/issue2_independent_checks.py`, con biblioteca estándar:

| Comprobación | Casos y resultado observado |
| --- | --- |
| Media asimétrica | Coincide con el valor de la serie Decimal redondeado a `float` |
| Normal truncada por integración | 40 intervalos, comparando Simpson con 16.384 y 32.768 paneles; cambio máximo al refinar aproximadamente `1,46e-11 kWh`; diferencia máxima con la implementación aproximadamente `1,02e-12 kWh` |
| Proporciones y medias climáticas racionales | 64 casos; error máximo aproximadamente `1,11e-16`, adimensional |
| ENS contra aritmética racional exacta | 540 trayectorias, incluyendo 7.300 días; error máximo aproximadamente `2,07e-11 kWh` y estados físicos válidos |
| Inspección del módulo | Todas las funciones tienen docstring; no importa generadores ni fuentes de números aleatorios |

La primera resolución de Simpson (4.096/8.192 paneles) no convergía por debajo de `1e-9 kWh` en el intervalo estandarizado `[8,18]`; se aumentó a 16.384/32.768 antes de usar ese cálculo como referencia. No se relajó la tolerancia ni se cambió el resultado esperado del fixture. Las cifras anteriores describen verificación sintética de la implementación, no calidad de muestreadores ni precisión Monte Carlo.

## Acuerdos confirmados y criterios de aceptación

Ivett, cuenta **`ivecanahi`**, [aceptó oficialmente los cuatro puntos con ajustes](https://github.com/Jaimewww/simulacion-parque-solar/issues/2#issuecomment-7365686805) y [confirmó el 3 de diciembre de 2026](https://github.com/Jaimewww/simulacion-parque-solar/issues/2#issuecomment-7378839787) la semilla `20261202`, las cuatro firmas y el orden PR #10 → PR #8. Se conserva la [propuesta original](propuesta-acuerdos-issue-02.md) como antecedente y se documentan los [acuerdos exactos, interfaces y responsabilidades posteriores](distribuciones-compartidas.md). La semilla se aplica exclusivamente a los cuatro casos de contraste estadístico (100.000 aceptados cada uno), no al experimento ni a la referencia determinística. No se ejecutó ese contraste desde el issue 02.

| Decisión compartida | Acuerdo confirmado y responsabilidad |
| --- | --- |
| Misma media teórica que los muestreadores del issue 04 | Aceptado explícitamente, incluidos soportes, unidades, truncamiento y valores de verificación |
| Tolerancia y tamaño de muestra para contrastar medias | Aceptados cuatro casos, `n=100000` aceptados por caso, `m=4`, `alpha=0,01` familiar y semilla de verificación `20261202`; Hoeffding solo para PCG64 bajo independencia. LCG solo descriptivo. Ejecución posterior a cargo del issue 04 |
| Compartir `φ`, `Φ` y densidad Beta | Extracción asignada a Víctor e implementada en `distribuciones`, con las cuatro firmas aceptadas y 69 pruebas propias en verde. Orden confirmado: PR #10 antes que PR #8. Ivett hará el adaptador y ejecutará su suite después de rebasar sobre `main` con el #10 integrado |
| Ausencia de consumo del LCG | Confirmada por Ivett: cero uniformes, propuestas y extracciones. Prueba con contador en `tests/test_rng.py` a cargo del issue 04 |

| Criterio del issue 02 | Estado |
| --- | --- |
| TC-01–TC-07 anteriores a implementación y fallo por ausencia | Cumplido; commit rojo separado y ejecución real documentada |
| Suite en verde | Cumplido; 69/69 después de la extracción (48 anteriores y 21 nuevas) |
| Demanda con fórmula truncada | Cumplido; caso simétrico, asimétrico y colas |
| `Edet` igual al acumulado con tolerancia `1e-9` | Cumplido en las verificaciones ejecutadas |
| Reutilización del balance del issue 01 | Cumplido; delegación en `balance_trajectory`, comprobada con espía |
| Unidades y rangos en docstrings | Cumplido |
| Acuerdos explícitos con Ivett registrados en el PR | Cumplido; aceptación inicial y confirmación final enlazadas en el PR #10, con semilla, orden, cuatro firmas y separación explícita de las verificaciones futuras del issue 04 |
| Prueba de preservación del issue 01 | Cumplido; prueba nueva y 17 originales en verde |

La dependencia del PR #6 ya está integrada y los ocho criterios propios del issue 02 están satisfechos. Se prepara el PR #10 **listo para revisión**, con `Closes #2` y solicitud a `ivecanahi`, tras repetir sus controles finales. Esto no aprueba ni fusiona el PR. No se implementan configuración, muestreadores, escenarios, malla ni experimentos de los issues 03–05.

Ivett realizará en el issue 04 el adaptador `muestreo.densidad_beta(x, alpha, beta)`, la nueva prueba de `tests/test_muestreo.py` preservando TC-07/TC-09/TC-10, la prueba de integración `consumo`/`estado` de `GeneradorLCG` en `tests/test_rng.py`, el contraste de 400.000 aceptados y la comprobación de compatibilidad de sus muestreadores con `alpha>1` y `beta>1`. Se rechazan valores menores o iguales a 1 en el módulo común; la compatibilidad de la rama adaptada será comprobada por ella después de integrar el #10. No se declara ejecutada ninguna de esas verificaciones posteriores.

## Extracción de distribuciones: nueva evidencia TDD

Antes de crear `src/solar_sim/distribuciones.py` se escribieron 21 métodos nuevos en `tests/test_distribuciones.py` y se verificó su sintaxis. La suite aprobó las 48 pruebas anteriores y falló al importar `solar_sim.distribuciones` por ausencia del módulo: 49 entradas, un error de importación, salida 1. El commit **`4fffd8f`** conserva esta fase sin implementación; el log local es `.venv/issue2-distributions-red.txt`.

Se extrajeron `standard_normal_pdf`, `standard_normal_cdf` y `beta_mean`, junto con su validación numérica interna, y se agregó `beta_pdf` con normalización logarítmica. `deterministico` importa y vuelve a exponer las mismas tres funciones, sin una segunda implementación. La demanda truncada permanece en ese módulo por su contrato energético y utiliza las funciones comunes.

Durante la revisión se detectó pérdida de resolución de `lgamma` para formas extremas: una Beta simétrica con formas `1e100` devolvía cero en el centro. Se extendió primero la prueba, que falló con `ValueError not raised` (21 pruebas, un fallo), y luego se añadió un error explícito por resolución logarítmica insuficiente. Ese rojo adicional está en `.venv/issue2-distributions-extreme-red.txt`; no se ocultó ajustando valores esperados.

La suite final aprobó **69 pruebas, 0 fallos y 0 errores**, incluidas las 17 del balance, las 31 determinísticas y las 21 del módulo compartido. También pasaron `pip check` y `git diff --check`. Las medias guardadas y los hashes de tres trayectorias (déficit, equilibrio de 7.300 días y excedente) coincidieron exactamente antes y después de la extracción. Las comprobaciones independientes adicionales se detallan en [distribuciones-compartidas.md](distribuciones-compartidas.md). Estas verificaciones son determinísticas; no se ejecutó la nueva corrida de muestreo, que tiene semilla confirmada y corresponde posteriormente al issue 04.

## Verificación final tras la confirmación de acuerdos

El 3 de diciembre de 2026 se volvió a consultar la confirmación oficial, la identidad de Git y la sesión `vicfer-nando`. `git fetch origin` confirmó que `main` local y remoto seguían en `2e2c5dd`, sin cambios nuevos que rebasar; los cinco commits propios existentes se conservan íntegros. En esta actualización solo se editaron seis documentos, sin cambios en fuentes, pruebas, fixtures o dependencias.

Se repitió `.\.venv\Scripts\python.exe -m unittest discover -s tests -v`: **69 aprobadas, 0 fallos y 0 errores** (17 del balance, 31 determinísticas y 21 del módulo compartido). `pip check` informó `No broken requirements found.`; `git diff --check` y `git diff --check origin/main...HEAD` terminaron sin errores. La comprobación independiente se repitió: 40 intervalos Normal (diferencia máxima `1,0242917625191694e-12 kWh`), 64 casos climáticos (`1,1102230246251565e-16`) y 540 trayectorias con referencia racional exacta (`2,0747847884194925e-11 kWh`). Todos quedan bajo `1e-9` en las magnitudes comprobadas. No se consumieron muestras PCG64/LCG ni se ejecutaron las pruebas futuras del issue 04.

## Ejemplo reproducible

Desde la raíz, con la instalación editable ya disponible:

```python
import json
from pathlib import Path
from solar_sim import deterministico as det

data = json.loads(Path("tests/fixtures/deterministic_cases.json").read_text(encoding="utf-8"))
irradiance = det.mean_irradiance(**data["climate"])
generation = det.deterministic_generation(data["max_generation_kwh"], irradiance)
demand = det.truncated_normal_mean(**data["demand"])
trajectory = det.deterministic_trajectory(
    generation, demand,
    horizon_days=data["equilibrium"]["horizon_days"],
    outage_tolerance_kwh=data["absolute_test_tolerance"],
    **data["battery"],
)
print(generation, demand, trajectory.total_unserved_kwh, trajectory.outage)
# 100.0 100.0 0.0 False
```

## Declaración de asistencia de IA

Por instrucción de Víctor, Codex asistió en la lectura de requisitos, revisión de dependencias y acuerdos registrados, cálculo independiente de valores, escritura de pruebas antes de implementar, programación, documentación y ejecución de verificaciones y operaciones autorizadas de Git/GitHub. Los commits conservan la identidad de Víctor y distinguen las fases roja y verde. Los acuerdos de Ivett se sustentan en sus comentarios enlazados; esta declaración no acredita una revisión humana independiente del PR completo ni pruebas de su rama pendientes de ejecución. No se agregan fuentes bibliográficas ni resultados experimentales inventados.
