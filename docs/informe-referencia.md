## **Dimensionamiento de un parque solar con baterías**

AMENAZA: CRÍTICA ★★★★★

### **Contexto real**

Una empresa energética construye un parque solar para abastecer una planta. La batería cuesta por kWh de capacidad: muy pequeña → apagones y penalizaciones; muy grande → inversión desperdiciada. La irradiancia varía por día, con rachas de días nublados seguidos, el peor enemigo del sistema.

### **Protocolo de ejecución**

1. Irradiancia diaria \~Beta(α, β) (perfecta porque vive en \[0,1\]): genera por `aceptación–rechazo`.
2. Rachas de días nublados \~Erlang/Geométrica; demanda \~Normal truncada por rechazo sobre la envolvente Normal.
3. Modelo de batería: estado de carga diario con eficiencia de carga/descarga y capacidad K.
4. Monte Carlo: 20 años (7.300 días) por réplica, para cada K en una malla → costo total esperado \= inversión(K) \+ penalización·E\[energía no servida\] → encuentra K\*.
5. Pregunta de rigor: ¿cuántas réplicas necesitas para estimar P(apagón) con error \< 0,5%? (usa el error estándar del estimador).

LCGMonte Carlo T. InversaAceptación–RechazoBetaNormalErlang

# Dimensionamiento de un parque solar con baterías

> Copia de referencia para el repositorio público, sin datos de autoría o afiliación.

***Resumen—***

***Palabras clave—***

1. #  Introducción

La transición global hacia fuentes de energía sostenibles ha impulsado una adopción acelerada de la generación solar fotovoltaica para abastecer procesos industriales intensivos \[1\]. Sin embargo, la naturaleza intermitente y estocástica del recurso solar representa un desafío para la estabilidad operativa y económica de los sistemas eléctricos aislados o dedicados \[2\], \[3\]. En una planta industrial, la discontinuidad en el suministro energético puede desencadenar paradas no programadas, pérdidas de producción y severas penalizaciones financieras contractualmente establecidas \[1\]. Para mitigar este riesgo, la integración de Sistemas de Almacenamiento de Energía mediante Baterías (BESS, por sus siglas en inglés) resulta indispensable, pues permite gestionar la variabilidad diaria y actuar como respaldo estratégico durante períodos desfavorables \[4\], \[5\].

El dimensionamiento óptimo de la capacidad de almacenamiento *K* (medida en kWh) constituye un dilema de decisión crítico con un margen de error calificado de amenaza máxima. Por un lado, la instalación de un banco de baterías excesivamente pequeño resulta en una incapacidad recurrente para cubrir la demanda, derivando en apagones sistemáticos y altos costos de penalización por energía no servida (ENS) \[6\]. Por otro lado, la selección de una capacidad desproporcionada implica un desembolso inicial de capital (CAPEX) desperdiciado que compromete la viabilidad financiera del proyecto \[4\]. La principal amenaza operativa de este sistema radica en la presencia de rachas de días nublados consecutivos, donde la irradiancia solar cae drásticamente durante varios días seguidos, agotando la reserva de la batería y poniendo a prueba los límites de confiabilidad de la instalación.

Los estudios previos han aplicado Monte Carlo al dimensionamiento fotovoltaico y al análisis de la confiabilidad con almacenamiento \[1\]–\[3\], \[5\]–\[8\]. También han incorporado el costo de instalación y el valor de la carga perdida en las decisiones de capacidad \[4\]. Para el caso de una planta aislada interesa cuantificar el efecto de las rachas nubladas sobre el estado de carga y el costo total.

El estudio comparará un modelo determinístico con una simulación Monte Carlo secuencial de 7.300 días por réplica. Se evaluarán varias capacidades de batería mediante la energía no servida, la probabilidad de registrar al menos un día con déficit en ese horizonte y el costo total esperado.

# **Trabajos relacionados**

Singh y Fernandez \[2\] dimensionan baterías para un sistema fotovoltaico remoto mediante Monte Carlo y una meta de probabilidad de pérdida de carga. Bashir y Sadeh \[3\] incorporan la incertidumbre de los recursos en el dimensionamiento de un sistema híbrido eólico, solar y con baterías. El presente estudio retoma la simulación probabilística en un sistema fotovoltaico aislado con potencia solar instalada fija y un barrido de la capacidad de batería.

Kebede et al. \[1\] estudian el dimensionamiento fotovoltaico para mejorar la confiabilidad frente a interrupciones de la red. Klansupar y Chaitusaney \[4\] relacionan el costo de instalar baterías con el valor de la carga perdida. Estos antecedentes respaldan el análisis conjunto de inversión y déficit energético. Aquí se aplica una penalización en USD por kWh no servido.

Bera et al. \[5\] presentan ProGRESS para estudiar la confiabilidad con almacenamiento y la evolución de su estado de carga. Bera et al. \[6\], Quiñones et al. \[7\] y Li et al. \[8\] analizan la confiabilidad con almacenamiento en distintos sistemas renovables. El caso de estudio adopta un balance diario y representa explícitamente las rachas nubladas. La escala diaria permite comparar capacidades con un modelo reproducible y limita el análisis a déficits diarios.

2. #  Objetivos

   1. ## *Objetivo general*

Determinar la capacidad óptima de almacenamiento con baterías de un parque solar que abastece a una planta industrial, mediante simulación Monte Carlo en Python, para minimizar el costo total esperado de inversión y penalización por energía no servida.

2. ## *Objetivos específicos*

   ##

1. Implementar un modelo determinístico de referencia y un modelo estocástico de la operación diaria del parque solar, incorporando el estado de carga de la batería, la duración discreta de las rachas nubladas y las distribuciones continuas de irradiancia y demanda en el modelo estocástico.
2. Comparar el comportamiento de ambos modelos para las mismas capacidades de batería mediante gráficas de energía no servida y costo total. En el modelo estocástico, ejecutar múltiples réplicas Monte Carlo para identificar la capacidad que minimiza el costo total esperado y determinar analíticamente cuántas réplicas se requieren para que el error estándar de la probabilidad estimada de apagón sea inferior a 0,005.


3. #  Metodología

   1. ## *Enfoque*

La presente investigación se desarrollará bajo un enfoque cuantitativo, debido a que el dimensionamiento de un parque solar con almacenamiento de energía mediante baterías requiere el análisis de variables numéricas, modelos matemáticos y métodos probabilísticos. Se considerarán variables como la irradiancia solar diaria, la demanda energética de la planta industrial, la duración de las rachas de días nublados, el estado de carga y la capacidad de almacenamiento de la batería.

El estudio se fundamentará en la implementación computacional de un modelo determinístico de referencia y un modelo estocástico basado en la simulación de Monte Carlo, incorporando técnicas de generación de números pseudoaleatorios y de variables aleatorias, como la transformada inversa y el método de aceptación-rechazo. Mediante múltiples réplicas de simulación, con un horizonte temporal de 20 años (7.300 días) por réplica, se obtendrán datos cuantificables que permitirán estimar la probabilidad de apagón, la energía no servida, el costo total esperado y la precisión estadística de las estimaciones, proporcionando una base objetiva para determinar la capacidad óptima de almacenamiento.

2. ## *Tipo de estudio*

La investigación será de tipo aplicada, con un diseño experimental-computacional y un alcance comparativo. Su carácter aplicado responde a la necesidad de abordar un problema de dimensionamiento energético, orientado a determinar una capacidad de almacenamiento que permita minimizar los costos de inversión y las penalizaciones económicas asociadas a la energía no servida.

El componente experimental-computacional consistirá en la modificación controlada de la capacidad de almacenamiento de la batería y la ejecución de múltiples escenarios de simulación, considerando la incertidumbre de las condiciones climáticas y de la demanda energética. Estos experimentos permitirán evaluar la influencia de la capacidad de almacenamiento sobre la confiabilidad del suministro eléctrico y el costo total esperado del sistema, sin necesidad de intervenir en una instalación física.

Asimismo, el estudio tendrá un alcance comparativo, puesto que se analizará el comportamiento del modelo determinístico frente al modelo estocástico bajo condiciones equivalentes de operación y capacidad de almacenamiento. Esta comparación permitirá identificar las diferencias entre ambos modelos, evaluar la influencia de la incertidumbre sobre el dimensionamiento energético y establecer la capacidad de batería que minimice el costo total esperado dentro de las alternativas evaluadas.

3. ## *Herramientas y recursos*

Python 3.10+ será el entorno del proyecto. Se usará un entorno virtual, NumPy para cálculo y el generador de contraste, Matplotlib para gráficas y la biblioteca estándar para configuración, CSV y pruebas. GitHub alojará el código, los parámetros, los resultados de ejemplo y las instrucciones de ejecución.

ProGRESS se usará como antecedente metodológico. Es una herramienta de código abierto basada en Python. pvlib, pandas y SciPy pueden añadirse si el origen de los datos o un análisis posterior los requiere. La evaluación por malla de K prescinde de solvers, aprendizaje automático, viento y modelos de falla y reparación.

Documentación de [ProGRESS](https://github.com/sandialabs/snl-progress).

## **Modelo matemático**

#### **A. Supuestos, variables y condiciones iniciales**

El modelo representa la operación de un parque solar fotovoltaico aislado que abastece a una planta industrial mediante almacenamiento con baterías. Su formulación se fundamenta en estudios de dimensionamiento energético, confiabilidad y simulación probabilística de sistemas fotovoltaicos \[2\], \[3\], \[5\], \[6\].

Se establece un horizonte de simulación de 20 años, equivalente a 7.300 días, con un balance energético diario. Se consideran constantes la capacidad de generación instalada y las eficiencias de carga y descarga. No se contempla degradación, autodescarga, reposición de baterías, límites de potencia instantánea ni respaldo energético externo.

Las condiciones iniciales y restricciones del sistema son:

T \= 20 × 365 \= 7.300 días.

B₀ \= s₀K, 0 ≤ s₀ ≤ 1\.

K ≥ 0, 0 ≤ Bₜ ≤ K.

0 \< ηc ≤ 1, 0 \< ηd ≤ 1. (1)

Cada réplica reinicia el estado de almacenamiento mediante B₀ \= s₀K. Las condiciones iniciales y los parámetros económicos serán comunes a los modelos determinístico y estocástico. El régimen climático inicial se establecerá explícitamente en la configuración.

**TABLA I. VARIABLES Y PARÁMETROS DEL MODELO**

| Símbolo | Descripción | Unidad |
| --- | --- | --- |
| t, T | Índice temporal y horizonte de simulación | Día, días |
| K, K\* | Capacidad de almacenamiento y capacidad óptima | kWh |
| B₀, Bₜ | Energía almacenada inicial y al cierre del día | kWh |
| s₀ | Fracción inicial de carga | Adimensional |
| Sₜ | Régimen climático diario | Categórica |
| Iₜ | Irradiancia normalizada | Adimensional |
| Gₘₐₓ, Gₜ | Generación diaria máxima de referencia y efectiva | kWh |
| Dₜ | Demanda energética diaria | kWh |
| ηc, ηd | Eficiencias de carga y descarga | Adimensional |
| aₜ, dₜ | Excedente y déficit energético | kWh |
| cₜ, qₜ | Energía almacenada y entregada por la batería | kWh |
| ENSₜ | Energía no servida diaria | kWh |
| Eᵣ(K) | Energía no servida acumulada por réplica | kWh |
| Aᵣ(K) | Indicador de apagón por réplica | Binaria |
| cK, cENS | Costos unitarios de inversión y penalización | USD/kWh |
| Ĉ(K) | Costo total esperado estimado | USD |
| αₛ, βₛ | Parámetros de la distribución Beta | Adimensional |
| μ, σ | Media y desviación estándar de la Normal original | kWh |
| Dₘᵢₙ, Dₘₐₓ | Límites de truncamiento de la demanda | kWh |
| pₛ | Probabilidad de finalizar una racha climática | Adimensional |
| Lₛ | Duración de una racha climática | Días |
| r, n | Índice y cantidad de réplicas | Adimensional |

Fuente: Elaboración propia.

#### **B. Irradiancia, generación y demanda energética**

La distribución Beta permite representar la incertidumbre de la irradiancia solar en modelos estocásticos de dimensionamiento fotovoltaico \[9\]. Para el presente estudio, la irradiancia diaria depende del régimen climático:

Iₜ \| Sₜ \= s ∼ Beta(αₛ, βₛ), s ∈ {despejado, nublado}. (2)

Se establece que αₛ, βₛ \> 1, que 0 ≤ Iₜ ≤ 1 y que la irradiancia media del régimen nublado sea inferior a la del régimen despejado.

La generación energética diaria se calcula mediante:

Gₜ \= Gₘₐₓ · Iₜ. (3)

Para representar la persistencia temporal de las condiciones climáticas, se alternan rachas despejadas y nubladas con duraciones geométricas, tomando como fundamento el modelado probabilístico de dos estados climáticos descrito en \[10\].

Lₛ ∼ Geométrica(pₛ), E\[Lₛ\] \= 1/pₛ. (4)

Donde 0 \< pₛ ≤ 1\. Un menor valor de pₛ implica una mayor duración esperada de la racha correspondiente.

La demanda energética se representa mediante una distribución Normal truncada:

Dₜ ∼ Normal(μ, σ²) truncada en \[Dₘᵢₙ, Dₘₐₓ\]. (5)

Se cumple que 0 ≤ Dₘᵢₙ \< Dₘₐₓ y σ \> 0\. El truncamiento restringe los valores de demanda a un intervalo físicamente admisible \[11\]. Como supuesto del modelo, la demanda se considera independiente del régimen climático.

#### **C. Balance energético diario de la batería**

El balance energético prioriza la satisfacción directa de la demanda mediante la generación fotovoltaica. Los excedentes se almacenan y los déficits se compensan mediante la energía disponible en la batería, considerando sus restricciones de capacidad y eficiencia \[2\], \[5\], \[9\].

El excedente y el déficit energético diario se definen como:

aₜ \= máx(Gₜ − Dₜ, 0).

dₜ \= máx(Dₜ − Gₜ, 0). (6)

La energía incorporada a la batería y la energía suministrada a la planta se calculan mediante:

cₜ \= mín(ηc · aₜ, K − Bₜ₋₁).

qₜ \= mín(dₜ, ηd · Bₜ₋₁). (7)

El estado de almacenamiento al finalizar el día y la energía no servida corresponden a:

Bₜ \= Bₜ₋₁ \+ cₜ − qₜ/ηd.

ENSₜ \= dₜ − qₜ. (8)

La eficiencia de carga determina la cantidad de energía efectivamente almacenada, mientras que la eficiencia de descarga relaciona la energía extraída de la batería con aquella entregada a la planta.

Cuando la batería alcanza su capacidad máxima, los excedentes adicionales se descartan. Si la energía almacenada resulta insuficiente, se registra ENSₜ \> 0\. Para K \= 0, la energía no servida coincide directamente con el déficit diario.

#### **D. Energía no servida, probabilidad de apagón y función objetivo**

La energía no servida y los indicadores de pérdida de carga permiten evaluar la confiabilidad de sistemas energéticos con almacenamiento \[2\], \[6\]–\[8\].

La energía no servida acumulada durante la réplica r se calcula mediante:

Eᵣ(K) \= Σₜ₌₁ᵀ ENSᵣ,ₜ(K). (9)

Para el presente estudio, se define un apagón como la ocurrencia de al menos un día con energía no servida durante el horizonte simulado. El indicador correspondiente es:

Aᵣ(K) \= 1, si Eᵣ(K) \> 0\.

Aᵣ(K) \= 0, si Eᵣ(K) \= 0. (10)

La implementación documentará una tolerancia numérica para evitar falsos déficits producidos por errores de redondeo.

La función objetivo considera el costo de inversión y las penalizaciones económicas por energía no servida, siguiendo los principios de dimensionamiento económico del almacenamiento planteados en \[4\] y \[9\].

Ĉ(K) \= cK · K \+ cENS · (1/n)Σᵣ₌₁ⁿ Eᵣ(K). (11)

La capacidad óptima se determina mediante:

K\* \= arg mínₖ ∈ 𝒦 Ĉ(K). (12)

Donde 𝒦 representa la malla de capacidades evaluadas, incluyendo K \= 0\. El costo total corresponde al horizonte de 20 años, sin descuento financiero ni reposición de baterías. La solución obtenida representa el mínimo dentro de las capacidades evaluadas.

#### **E. Modelo determinístico de referencia**

El modelo determinístico permite evaluar la influencia de la incertidumbre sobre el dimensionamiento energético mediante su comparación con el modelo estocástico \[3\], \[9\].

Para establecer condiciones promedio de generación, se calculan las duraciones esperadas de los regímenes despejado y nublado:

L̄d \= 1/pd, L̄n \= 1/pn.

Sus proporciones estacionarias se obtienen mediante:

wd \= L̄d/(L̄d \+ L̄n).

wn \= L̄n/(L̄d \+ L̄n). (13)

La irradiancia media ponderada y la generación determinística diaria corresponden a:

Ī \= wd · αd/(αd \+ βd) \+ wn · αn/(αn \+ βn).

Gdet \= Gₘₐₓ · Ī. (14)

Para la demanda se emplea la esperanza matemática de la distribución Normal truncada, fundamentada en \[11\]:

zₐ \= (Dₘᵢₙ − μ)/σ.

zb \= (Dₘₐₓ − μ)/σ.

Ddet \= μ \+ σ · \[φ(zₐ) − φ(zb)\]/\[Φ(zb) − Φ(zₐ)\]. (15)

Donde φ y Φ representan, respectivamente, la función de densidad y la función de distribución acumulada de la Normal estándar.

El modelo determinístico utiliza Gₜ \= Gdet y Dₜ \= Ddet durante todo el horizonte de simulación, conservando las mismas ecuaciones de balance, capacidades, eficiencias, condiciones iniciales y costos del modelo estocástico.

Como comprobación analítica adicional, su energía no servida acumulada puede obtenerse directamente mediante:

Edet(K) \= máx\[T · (Ddet − Gdet) − ηd · B₀, 0\]. (16)

Esta referencia permite identificar las diferencias producidas por la variabilidad climática y las rachas consecutivas de baja generación, características que no pueden reproducirse mediante valores promedio constantes.

### **Procedimiento**

**1\. Configuración de entradas.** Establecer Gₘₐₓ, eficiencias, s₀, costos, malla de capacidades incluyendo K \= 0, parámetros climáticos y de demanda, horizonte temporal y semilla maestra. Documentar la procedencia y las unidades de cada parámetro. En ausencia de datos reales de la planta, utilizar parámetros sintéticos declarados y evaluar escenarios con rachas nubladas más prolongadas.

**2\. Generación y evaluación de números pseudoaleatorios.** Implementar el generador congruencial lineal (LCG) mediante:

Xₙ₊₁ \= (aXₙ \+ c) mod m.

Uₙ \= (Xₙ \+ 0,5)/m. (17)

Se utilizará la configuración didáctica:

m \= 2³², a \= 1.664.525, c \= 1.013.904.223.

Registrar las constantes, semilla, período teórico y consumo de la secuencia. Asignar tramos separados mediante avance de estado, verificando que el presupuesto de extracciones de cada réplica no exceda el tramo asignado.

Evaluar la repetibilidad, media cercana a 0,5, histograma o prueba χ², dispersión de pares sucesivos y autocorrelación de rezago 1\. Comparar K\* y las métricas obtenidas con PCG64 de NumPy mediante SeedSequence.spawn. Los tramos no solapados del LCG continúan perteneciendo a una misma secuencia y no garantizan por sí solos independencia estadística.

**3\. Generación de escenarios.** Alternar rachas despejadas y nubladas con duraciones geométricas, aplicando la transformada inversa:

L \= 1 \+ ⌊ln(1 − U)/ln(1 − p)⌋, 0 \< p \< 1. (18)

Cuando p \= 1, la duración corresponde a un día.

Para generar la irradiancia Beta, obtener dos uniformes independientes x y V en (0, 1), aplicando el criterio de aceptación-rechazo:

V ≤ fBeta(x)/M.

M \= fBeta((α − 1)/(α \+ β − 2)). (19)

Para la demanda, generar una propuesta Normal mediante Box–Muller u otro procedimiento documentado y repetir hasta obtener un valor dentro de \[Dₘᵢₙ, Dₘₐₓ\]. Registrar las tasas de aceptación y comparar las medias muestrales con las teóricas.

**4\. Simulación y verificación del balance.** Ejecutar los casos manuales de verificación, incluyendo K \= 0, y comprobar que la implementación reproduzca los resultados esperados. Para la referencia determinística, utilizar la generación media ponderada y la demanda media truncada, conservando el mismo balance energético, horizonte temporal y malla de capacidades.

**5\. Ejecución de Monte Carlo.** Realizar una corrida piloto para determinar el tiempo de ejecución y consumo del generador. Procesar las réplicas por lotes y compartir la misma trayectoria de generación y demanda entre las capacidades evaluadas dentro de cada réplica. Conservar los resultados agregados por capacidad y un conjunto reducido de trayectorias representativas. Si el mínimo se encuentra en el límite superior de la malla, ampliarla antes de reportar K\*.

**6\. Evaluación de resultados y precisión estadística.** Calcular el costo total esperado, la energía no servida acumulada media y la probabilidad de apagón. La unidad de análisis corresponde a una réplica completa de 20 años.

Para n réplicas independientes, la probabilidad estimada de apagón y su error estándar se calculan mediante:

p̂(K) \= (1/n)Σᵣ₌₁ⁿ Aᵣ(K).

SE(p̂) \= √\[p(1 − p)/n\]. (20)

El error estándar puede estimarse sustituyendo p por p̂. Para garantizar un error estándar estrictamente inferior a 0,005 bajo el caso conservador p \= 0,5, se requiere:

n \> 0,25/0,005² \= 10.000.

Por tanto:

nₘᵢₙ \= 10.001 réplicas.

Si el LCG presenta limitaciones de calidad o presupuesto de secuencia, la corrida de precisión podrá ejecutarse con PCG64 y flujos separados por réplica. Si se analiza adicionalmente la proporción de días con déficit, deberá calcularse por réplica y estimar su error estándar a partir de la variación entre réplicas.

### **Verificación del modelo matemático**

La verificación del modelo computacional consiste en comprobar que su implementación reproduce correctamente las relaciones matemáticas y las condiciones establecidas durante su formulación \[12\]. Para ello, se diseñaron casos de prueba controlados que permiten comparar los resultados calculados manualmente con las salidas esperadas del simulador.

Los siguientes parámetros son sintéticos y se utilizan exclusivamente para la verificación matemática.

**TABLA II. PARÁMETROS DE VERIFICACIÓN**

| Parámetro | Valor |
| --- | --- |
| Capacidad de almacenamiento (K) | 100 kWh |
| Fracción inicial de carga (s₀) | 0,50 |
| Energía inicial almacenada (B₀) | 50 kWh |
| Eficiencia de carga (ηc) | 0,90 |
| Eficiencia de descarga (ηd) | 0,80 |
| Generación máxima (Gₘₐₓ) | 200 kWh |
| Costo unitario de inversión (cK) | 100 USD/kWh |
| Penalización unitaria (cENS) | 200 USD/kWh |

Fuente: Elaboración propia.

#### **A. Caso 1: verificación del balance energético**

Se establece una trayectoria de cinco días consecutivos que comprende condiciones de carga, saturación, descarga, agotamiento y equilibrio energético.

**TABLA III. RESULTADOS ESPERADOS DEL BALANCE DIARIO**

| Día | Gₜ | Dₜ | Bₜ₋₁ | aₜ | dₜ | cₜ | qₜ | Bₜ | ENSₜ |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 140 | 100 | 50 | 40 | 0 | 36 | 0 | 86 | 0 |
| 2 | 130 | 100 | 86 | 30 | 0 | 14 | 0 | 100 | 0 |
| 3 | 40 | 100 | 100 | 0 | 60 | 0 | 60 | 25 | 0 |
| 4 | 60 | 100 | 25 | 0 | 40 | 0 | 20 | 0 | 20 |
| 5 | 100 | 100 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

Nota: Todas las magnitudes energéticas se expresan en kWh.

Fuente: Elaboración propia mediante las ecuaciones (6)–(8).

Como ejemplo del cálculo manual, durante el cuarto día se presenta un déficit energético de 40 kWh y la batería dispone únicamente de 25 kWh:

d₄ \= máx(100 − 60, 0\) \= 40 kWh.

q₄ \= mín(40, 0,80 × 25\) \= 20 kWh.

B₄ \= 25 − 20/0,80 \= 0 kWh.

ENS₄ \= 40 − 20 \= 20 kWh.

La energía no servida acumulada durante los cinco días corresponde a 20 kWh, por lo que el indicador de apagón es A \= 1\.

Esta prueba permite verificar que la batería respete sus límites físicos, considere correctamente las eficiencias y registre los déficits energéticos cuando se agote el almacenamiento.

#### **B. Caso 2: verificación sin almacenamiento y función de costo**

Se utiliza la misma trayectoria de generación y demanda del caso anterior, estableciendo K \= 0\. Bajo esta condición, la energía no servida corresponde directamente al déficit energético diario.

ENS \= 0 \+ 0 \+ 60 \+ 40 \+ 0 \= 100 kWh.

Aplicando la función de costo establecida en la ecuación (11), se obtienen los siguientes resultados:

**TABLA IV. COMPARACIÓN ENERGÉTICA Y ECONÓMICA**

| Indicador | K \= 0 kWh | K \= 100 kWh |
| --- | --- | --- |
| ENS acumulada (kWh) | 100 | 20 |
| Inversión (USD) | 0 | 10.000 |
| Penalización (USD) | 20.000 | 4.000 |
| Costo total (USD) | 20.000 | 14.000 |
| Indicador de apagón | 1 | 1 |

Fuente: Elaboración propia.

Bajo las condiciones controladas de esta prueba, el almacenamiento reduce la energía no servida en un 80 % y el costo total en un 30 %. Sin embargo, ambas configuraciones registran al menos un apagón.

Estos resultados permiten comprobar la implementación del cálculo de ENS, la función objetivo y el indicador de apagón. No constituyen resultados experimentales definitivos del horizonte de 20 años.

#### **C. Caso 3: verificación del modelo determinístico**

Para comprobar la referencia determinística, se establece una generación constante de 80 kWh y una demanda de 100 kWh durante tres días consecutivos, conservando una capacidad de almacenamiento de 100 kWh y una carga inicial de 50 kWh.

**TABLA V. RESULTADOS ESPERADOS DEL MODELO DETERMINÍSTICO**

| Día | Gdet | Ddet | qₜ | Bₜ | ENSₜ |
| --- | --- | --- | --- | --- | --- |
| 1 | 80 | 100 | 20 | 25 | 0 |
| 2 | 80 | 100 | 20 | 0 | 0 |
| 3 | 80 | 100 | 0 | 0 | 20 |

Nota: Todas las magnitudes energéticas se expresan en kWh.

Fuente: Elaboración propia.

Aplicando la expresión analítica de la ecuación (16):

Edet(100) \= máx\[3 × (100 − 80\) − 0,80 × 50, 0\].

Edet(100) \= 20 kWh.

Adicionalmente, para verificar el cálculo de los valores medios determinísticos, se propone una configuración sintética independiente con:

* Régimen despejado: αd \= 4, βd \= 2, pd \= 0,25.
* Régimen nublado: αn \= 2, βn \= 4, pn \= 0,50.
* Generación máxima: Gₘₐₓ \= 180 kWh.
* Demanda: μ \= 100 kWh, σ \= 10 kWh, truncada en \[80, 120\] kWh.

Al aplicar las ecuaciones (13)–(15), los resultados esperados son:

wd \= 2/3, wn \= 1/3.

Ī \= 5/9.

Gdet \= 100 kWh, Ddet \= 100 kWh.

Al existir equilibrio entre generación y demanda, el estado inicial de la batería deberá permanecer constante y la energía no servida será igual a cero durante toda la simulación. Por consiguiente, A \= 0\.

#### **D. Criterios de aceptación**

La implementación computacional deberá reproducir los resultados de las Tablas III, IV y V, así como los valores medios del modelo determinístico. Además, deberá garantizar que:

* El almacenamiento permanezca dentro del intervalo 0 ≤ Bₜ ≤ K.
* La energía no servida sea no negativa.
* Las eficiencias de carga y descarga se apliquen correctamente.
* El estado inicial de almacenamiento se reinicie en cada réplica.
* La función de costo y el indicador de apagón coincidan con los resultados analíticos.

Para las pruebas controladas se propone una tolerancia numérica absoluta de 10⁻⁹ en las unidades correspondientes a cada magnitud.

La comparación entre los resultados manuales y computacionales deberá realizarse antes de ejecutar las simulaciones experimentales, siguiendo los principios de verificación de modelos establecidos en \[12\]. El cumplimiento de estas pruebas permitirá comprobar la implementación matemática, sin que ello implique una validación empírica de una instalación fotovoltaica real.

## **Viabilidad y evaluación**

La versión universitaria es viable como simulación diaria con parámetros transparentes. El caso no estima cortes dentro del día, degradación, potencia máxima de carga/descarga ni reemplazos. La corrida completa de 10.001 réplicas suma aproximadamente 73 millones de días por capacidad y su tiempo se confirmará en el piloto. Si el mismo plazo impide alcanzarla, se reportarán las réplicas ejecutadas y la precisión obtenida. Las evidencias serán curvas de costo y ENS para ambos modelos, probabilidad de apagón por capacidad, K\* y comparación LCG–PCG64.

## **Responsabilidades y entrega**

Doménica — Antecedentes y datos de simulación. Verifica las referencias de NotebookLM, documenta la procedencia de los parámetros y entrega la configuración en config/ y el diccionario de datos.

Víctor — Modelo matemático y verificación. Define el balance, las unidades, las condiciones iniciales y la referencia determinística. Entrega la especificación y los casos manuales que el código debe reproducir.

Martina — Experimentos y análisis. Diseña la malla y los escenarios, ejecuta el piloto y la corrida final, calcula la precisión y prepara las tablas, las gráficas y las diapositivas.

Jaime — Programación del simulador y GitHub. Implementa el balance, la ejecución Monte Carlo y la exportación. Integra las contribuciones y deja un comando reproducible con configuración, dependencias y semilla.

Ivett — Programación y evaluación del muestreo. Implementa el LCG, la inversa y el rechazo, ejecuta el contraste con PCG64 y añade pruebas del generador y de las distribuciones. Entrega los resultados del diagnóstico.

Cada tarea de código se trabaja mediante un issue y una rama. El agente recibe las ecuaciones, las unidades y el criterio de aceptación. Cada pull request incluye el comando ejecutado, las pruebas y un ejemplo reproducible, y lo revisa otra persona. Víctor valida la correspondencia del código con el modelo. El informe, el README y las diapositivas deben mostrar explícitamente las mismas ecuaciones de generación, batería, ENS y costo, junto con la definición de apagón. La declaración de IA registrará tareas realizadas por agentes y la revisión del equipo.

4. #  Resultados

   1. ## *Resultados del objetivo específico 1*

   2. ## *Resultados del objetivo específico 2*

5. #  Discusión

6. #  Conclusiones

7. #  Recomendaciones

# Declaratoria de uso de Inteligencia Artificial

# Bibliografía

\[1\] F. S. Kebede, S. Bouyguet, and J.-C. Olivier, “Photovoltaic System Sizing for Reliability Improvement in an unreliable Power Distribution System,” in *2020 Fifteenth International Conference on Ecological Vehicles and Renewable Energies (EVER)*, 2020, pp. 1–8, doi: 10.1109/EVER48776.2020.9243063.

\[2\] S. S. Singh and E. Fernandez, “Method for evaluating battery size based on loss of load probability concept for a remote PV system,” in *2014 6th IEEE Power India International Conference (PIICON)*, 2014, pp. 1–5, doi: 10.1109/34084POWERI.2014.7117729.

\[3\] M. Bashir and J. Sadeh, “Optimal sizing of hybrid wind/photovoltaic/battery considering the uncertainty of wind and photovoltaic power using Monte Carlo,” in *2012 11th International Conference on Environment and Electrical Engineering (EEEIC)*, 2012, pp. 1081–1086, doi: 10.1109/EEEIC.2012.6221541.

\[4\] C. Klansupar and S. Chaitusaney, “Optimal Sizing of Utility-scaled Battery with Consideration of Battery Installtion Cost and System Power Generation Cost,” in *2020 17th International Conference on Electrical Engineering/Electronics, Computer, Telecommunications and Information Technology (ECTI-CON)*, 2020, pp. 498–501, doi: 10.1109/ECTI-CON49241.2020.9158074.

\[5\] A. Bera, C. J. Newlun, A. Lopez, Y.-J. Pomeroy, T. Nguyen, and R. Byrne, “Probabilistic Grid Reliability Analysis with Energy Storage System (ProGRESS): An Open-Source Tool for Assessing the Reliability of Power Systems,” in *2025 IEEE Electrical Energy Storage Applications and Technologies Conference (EESAT)*, 2025, pp. 1–5, doi: 10.1109/EESAT62935.2025.10891214.

\[6\] A. Bera, A. Benson, and T. Nguyen, “Reliability-based Sizing of Energy Storage for Systems with Very High Renewable Penetration,” in *2023 IEEE Power & Energy Society General Meeting (PESGM)*, 2023, pp. 1–5, doi: 10.1109/PESGM52003.2023.10252211.

\[7\] A. B. Quiñones, N. E. Silava, and R. A. Aguirre, “Reliability Analysis of an Archipelagic Region With a Grid-Connected Solar PV and Battery Energy Storage System Using Monte Carlo Simulation,” in *2025 7th Global Power, Energy and Communication Conference (GPECOM)*, 2025, pp. 464–469, doi: 10.1109/GPECOM65896.2025.11061973.

\[8\] Y. Li, Z. Liu, Q. Tian, and Y. Zeng, “Reliability Evaluation of Photovoltaic Grid-Connected System with Electrochemical Energy Storage,” in *2025 International Conference on Applied Electrical Engineering and Technology (AEET)*, 2025, pp. 469–474, doi: 10.1109/AEET66561.2025.11307068.

\[9\] M. Rezaeimozafar, E. Barrett, R. F. D. Monaghan, and M. Duffy, “A stochastic method for behind-the-meter PV-battery energy storage systems sizing with degradation minimization by limiting battery cycling,” *Journal of Energy Storage*, vol. 86, pt. A, Art. no. 111199, May 2024, doi: 10.1016/j.est.2024.111199.

\[10\] J. Munkhammar and J. Widén, “A Markov-chain probability distribution mixture approach to the clear-sky index,” *Solar Energy*, vol. 170, pp. 174–183, 2018, doi: 10.1016/j.solener.2018.05.055.

\[11\] B. G. Manjunath and S. Wilhelm, “Moments calculation for the doubly truncated multivariate normal density,” *Journal of Behavioral Data Science*, vol. 1, no. 1, pp. 17–33, May 2021, doi: 10.35566/jbds/v1n1/p2.

\[12\] R. G. Sargent, “Verification and validation of simulation models,” *Journal of Simulation*, vol. 7, no. 1, pp. 12–24, 2013, doi: 10.1057/jos.2012.20.
