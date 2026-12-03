# Propuesta de acuerdos entre los issues 02 y 04

**Documento histórico de la propuesta original.** Ivett (`ivecanahi`) [aceptó los cuatro puntos con ajustes](https://github.com/Jaimewww/simulacion-parque-solar/issues/2#issuecomment-7365686805) y [confirmó el 3 de diciembre de 2026](https://github.com/Jaimewww/simulacion-parque-solar/issues/2#issuecomment-7378839787) la semilla `20261202` solo para el contraste, las cuatro firmas y el orden PR #10 → PR #8. También asumió la adaptación y las verificaciones posteriores del issue 04. El texto original se conserva debajo, incluidas sus solicitudes y estados de entonces; no describe pendientes actuales. El estado vigente, los ajustes y las interfaces definitivas figuran en [distribuciones-compartidas.md](distribuciones-compartidas.md). La [propuesta posterior de semilla y orden](https://github.com/Jaimewww/simulacion-parque-solar/issues/2#issuecomment-7366333777) quedó confirmada mediante esa respuesta explícita, no por silencio.

Ivett, propongo confirmar las siguientes cuatro decisiones para que la referencia determinística y los muestreadores representen exactamente el mismo modelo. Necesito tu respuesta explícita en el issue 02 y después trasladaremos el acuerdo al PR; el silencio no contará como aceptación.

## 1. Medias teóricas y parámetros comunes

Propongo utilizar una única definición matemática, con los mismos parámetros declarados y sin parámetros experimentales por defecto:

- Rachas geométricas con soporte `{1,2,...}`: `E[Ls]=1/ps`. Las fracciones temporales de regímenes alternados son `wd=(1/pd)/(1/pd+1/pn)=pn/(pd+pn)` y `wn=pd/(pd+pn)`.
- Irradiancia por régimen: `E[Is]=alpha_s/(alpha_s+beta_s)` y `Var(Is)=alpha_s*beta_s/[(alpha_s+beta_s)^2*(alpha_s+beta_s+1)]`; parámetros finitos `alpha_s,beta_s>1`, con media nublada menor que despejada. La referencia usa `I_media=wd*E[Id]+wn*E[In]` y `Gdet=Gmax*I_media`, en kWh.
- La propuesta Normal de Box–Muller tiene media original `mu` y desviación `sigma`, en kWh; se acepta exclusivamente dentro de `[d_min,d_max]`. Por tanto, su media teórica aceptada debe ser `mu+sigma*[phi(a)-phi(b)]/[Phi(b)-Phi(a)]`, no `mu`, con `a=(d_min-mu)/sigma`, `b=(d_max-mu)/sigma`.
- El borde `d_min=0`, `d_max` grande se aproxima a `mu` solo si la cola bajo cero es despreciable. Para `mu=0`, `sigma=1 kWh`, el límite superior infinito produce `sqrt(2/pi) kWh`. Evitaremos convertir esa aproximación en una regla general del muestreador.

Justificación: usar la misma distribución y el mismo truncamiento evita atribuir a la variabilidad una diferencia que en realidad provenga de modelos distintos. Las proporciones temporales no se obtienen promediando las probabilidades de finalizar rachas.

Propongo mantener como verificaciones aritméticas comunes `wd=2/3`, `wn=1/3`, `I_media=5/9`, `Gdet=100 kWh` y `Ddet=100 kWh` para los parámetros oficiales del issue 02. Para detectar la sustitución incorrecta por `mu`, propongo además el caso sintético `mu=100`, `sigma=10`, intervalo `[90,120] kWh`, cuya media independiente es `102,29637179091329 kWh`. Sus datos y procedencia están en `tests/fixtures/deterministic_cases.json`.

Confirmación requerida: mismos soportes, parámetros, unidades, truncamiento y medias teóricas en ambos issues. No se presupone que los valores de verificación sean la configuración del experimento.

## 2. Tamaño de muestra y tolerancia para contrastar medias

Propongo distinguir la tolerancia aritmética **ya especificada**, `1e-9` en cada unidad, de una nueva prueba estadística **aún no aprobada ni ejecutada** en el issue 04.

Propuesta concreta de validación de muestreadores: cuatro casos independientes, con **100.000 valores aceptados por caso**, usando flujos PCG64 separados mediante `SeedSequence.spawn` y una semilla de verificación declarada antes de la corrida. La semilla debe acordarse; no se altera la configuración experimental ni se asigna aquí una semilla definitiva. Los cuatro casos propuestos son:

| Caso | Distribución y parámetros sintéticos | Media teórica | Rango para la cota |
| --- | --- | --- | --- |
| Beta despejada | `Beta(4,2)` | `2/3`, adimensional | `[0,1]` |
| Beta nublada | `Beta(2,4)` | `1/3`, adimensional | `[0,1]` |
| Demanda simétrica | `Normal(100,10²)` truncada en `[80,120] kWh` | `100 kWh` | `[80,120] kWh` |
| Demanda asimétrica | Misma Normal truncada en `[90,120] kWh` | `102,29637179091329 kWh` | `[90,120] kWh` |

Propongo controlar un error familiar de `alpha=0,01` para los cuatro contrastes, bajo la hipótesis de muestras i.i.d. acotadas. Por Hoeffding y la cota de la unión:

```text
P(|media_muestral - media_teorica| >= epsilon_j)
    <= 2*exp[-2*n*epsilon_j²/(b_j-a_j)²]

epsilon_j = (b_j-a_j)*sqrt[ln(2*m/alpha)/(2*n)]
m=4; n=100000; alpha=0.01
```

Así, el riesgo de que cualquiera de los cuatro contrastes exceda su cota es como máximo `0,01`, bajo esa hipótesis. Las tolerancias propuestas, calculadas analíticamente, son aproximadamente `0,005781268` para cada media Beta, `0,231250716 kWh` para la Normal simétrica y `0,173438037 kWh` para la asimétrica. Son límites conservadores de verificación de medias, no errores estándar del estudio energético ni resultados observados de muestreo.

Justificación: ambas familias de variables aceptadas están acotadas. Esta regla evita seleccionar un umbral después de mirar los resultados y no depende de aproximar la distribución de la media por una Normal. `n` cuenta valores aceptados; se registrarán aparte intentos, tasas de aceptación y consumo real de uniformes.

No aplicaremos esa garantía de confianza a un LCG por asumir independencia a partir de tramos no solapados. Propongo repetir los casos con el LCG para diagnóstico y contraste, registrando diferencias y limitaciones, sin presentar su cobertura como demostrada. Tampoco usaremos días correlacionados por rachas como si fueran muestras i.i.d. de irradiancia: estas cuatro pruebas validan muestreadores aislados, no escenarios completos.

Esta propuesta no reemplaza los umbrales ya descritos en el PR #8 ni modifica sus pruebas. Antes de adoptarla deben acordarse casos, semilla, alcance y criterio de integración. No se ejecutó esta nueva corrida de 400.000 valores aceptados; los resultados reales del issue 02 siguen siendo los de su suite determinística.

Confirmación requerida: aceptar o ajustar, antes de ejecutar, los cuatro casos, `n`, control familiar, fórmula de tolerancias y fuente de contraste. Si se propone otro criterio, dejar su justificación y valores por escrito antes de observar los resultados.

## 3. Funciones numéricas compartidas e interfaz

Propongo acordar un módulo neutral `solar_sim.distribuciones`, limitado a funciones matemáticas sin importaciones de RNG, NumPy, configuración ni balance. La dirección de dependencias sería desde `deterministico` y `muestreo` hacia ese módulo, nunca desde la referencia hacia el generador o el muestreador.

Interfaces propuestas:

| Función canónica | Contrato |
| --- | --- |
| `standard_normal_pdf(z)` | `phi(z)` adimensional; admite `+/-inf` como límites, rechaza NaN |
| `standard_normal_cdf(z)` | `Phi(z)` adimensional; `erf`/`erfc` de `math`, incluyendo límites 0 y 1 |
| `beta_mean(alpha, beta)` | Esperanza adimensional; formas finitas `>1` según el modelo |
| `beta_pdf(x, alpha, beta)` | Densidad adimensional normalizada; formas finitas `>1`; `x` real finito, valor cero fuera de `(0,1)`, y cálculo interior mediante `lgamma`, `log` y `log1p` |

Propongo trasladar, con pruebas y por un cambio coordinado, las funciones Normal y la media Beta actuales del issue 02 y la densidad Beta del PR #8 a esa fuente común. Para conservar compatibilidad, `deterministico` seguiría exponiendo sus funciones públicas y `muestreo.densidad_beta(x, alpha, beta)` sería un adaptador a la función canónica, sin cambiar su firma pública. No se crearía una segunda densidad Beta en el módulo determinístico.

Justificación: una fuente numérica común facilita verificar que la integral y la media de la densidad coincidan con los valores teóricos. Box–Muller no necesita evaluar `phi` o `Phi` para generar propuestas; no se lo reemplazaría artificialmente por otro algoritmo. Las funciones comunes se usarían donde son necesarias para cálculo y verificación.

Esto es una propuesta de arquitectura, **no una modificación ya implementada ni acordada**. Actualmente las funciones Normal están en `deterministico.py` y la densidad Beta propuesta por Ivett está en el PR #8. Antes de integrar ambos issues, debemos decidir responsable y commit para la extracción, preservar las interfaces y ejecutar las suites de ambos cambios. No se modificó el código de Ivett para anticipar su decisión.

Confirmación requerida: módulo y nombres canónicos, validaciones, adaptadores de compatibilidad, responsable del cambio compartido y verificación de ambas suites antes de declarar el acuerdo satisfecho.

## 4. Consumo nulo de números pseudoaleatorios

Propongo adoptar como contrato que toda la referencia determinística consume **cero uniformes, cero propuestas y cero extracciones del LCG o de PCG64**, independientemente de `T`, `K` o del orden de llamadas. No recibe semilla ni fuente aleatoria y no se le reserva un tramo del generador.

Justificación: los promedios son esperanzas analíticas y la trayectoria repite constantes. Asignarle consumo modificaría las trayectorias estocásticas comparadas sin fundamento matemático y desperdiciaría presupuesto del LCG.

Propongo comprobar en la integración que el contador y el estado de un generador no cambien al intercalar una ejecución determinística entre extracciones, y que el resultado determinístico sea idéntico al repetir la misma entrada. El issue 02 ya tiene prueba de repetibilidad y preservación del estado de `random`; el contraste con el contador concreto del LCG se coordinaría con las interfaces del issue 04. La ausencia de importaciones de generadores se inspeccionó en el módulo.

Confirmación requerida de Ivett: consumo y reserva de secuencia iguales a cero, y ubicación de la prueba de integración con el contador del LCG.

## Cierre de la coordinación

Estas cuatro propuestas requieren una respuesta explícita y los cambios coordinados que se acuerden. Después se registrarán los enlaces a esa evidencia en la descripción del PR del issue 02 y se volverán a ejecutar las pruebas afectadas. Solo entonces se marcará el criterio de acuerdos como cumplido y se podrá publicar el PR completo. No se cierra el issue ni se atribuye una aprobación a Ivett por preparar esta propuesta.

Declaración de asistencia de IA: por instrucción de Víctor, Codex asistió en la preparación de las propuestas, la derivación y cálculo de las cotas y la revisión de la evidencia existente. Las decisiones del equipo y su aceptación permanecen pendientes.
