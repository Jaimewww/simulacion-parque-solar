# 03 — Configuración declarativa y procedencia de parámetros

Definir cómo se declara, valida y documenta cada parámetro del simulador, separar la configuración de prueba de la configuración de experimento y dejar la tabla de procedencia lista para llenarse sin inventar valores. Ningún parámetro experimental definitivo entra en este issue: se define el esquema, no los resultados.

## Resumen

La configuración se declara en archivos por tipo de corrida (prueba, piloto, precisión), se lee con un cargador que valida tipos, rangos y campos obligatorios, y se acompaña de una tabla de procedencia con fuente, unidad, justificación y estado por parámetro. El cargador rechaza una configuración experimental incompleta en lugar de completarla con valores por defecto. Los parámetros sintéticos de verificación siguen siendo los únicos con valores numéricos aprobados.

## Alcance

- Archivos de configuración de prueba (`config/prueba/`) y de experimento (`config/experimento/`) con el mismo esquema.
- Cargador y validador `src/solar_sim/configuracion.py`, sin dependencias externas.
- Tabla de procedencia y diccionario de datos en `config/README.md`.
- Semilla maestra y su relación con los tramos del LCG (interfaz acordada con Ivett).
- Marca explícita de parámetro pendiente.

**Fuera de alcance:** elegir valores reales de la planta, ejecutar corridas, generar gráficas y aprobar la malla de capacidades (issue 05).

## Entregables

| Ruta | Contenido |
| --- | --- |
| `config/prueba/balance.json` | Configuración de verificación con los parámetros de la Tabla II |
| `config/experimento/piloto.json` | Esqueleto del experimento piloto, con valores pendientes declarados |
| `src/solar_sim/configuracion.py` | Carga, validación y errores explícitos |
| `tests/test_configuracion.py` | Casos TC-01 a TC-09 |
| `config/README.md` | Diccionario de datos y tabla de procedencia actualizados |

Formato declarativo texto plano con comentarios no permitidos: el archivo es datos, la explicación va en `config/README.md`. Si el equipo prefiere YAML, la restricción es la misma: sin dependencias nuevas para leerlo.

## Esquema mínimo

| Campo | Tipo | Validación |
| --- | --- | --- |
| `tipo` | texto | `prueba` o `experimento` |
| `horizonte_dias` | entero | `> 0` |
| `malla_k` | lista de números | creciente, incluye `0`, sin duplicados |
| `s0` | número | `0 ≤ s0 ≤ 1` |
| `eta_c`, `eta_d` | número | `0 < valor ≤ 1` |
| `g_max` | número | `> 0` |
| `c_k`, `c_ens` | número | `> 0` |
| `alpha`, `beta` por régimen | número | `> 1`; la media Beta nublada es menor que la despejada |
| `p` por régimen | número | `0 < p ≤ 1` |
| `mu`, `sigma` | número | `sigma > 0` |
| `d_min`, `d_max` | número | `0 ≤ d_min < d_max` |
| `semilla` | entero | requerido en `experimento`; opcional en `prueba` |
| `clima_inicial` | texto | `despejado` o `nublado`; requerido en `experimento`, opcional en `prueba` |
| `tolerancia` | número en kWh | finito, `>= 0`; requerido en `experimento`, opcional en `prueba`; solo afecta el indicador de apagón diario |
| `replicas` | entero | `> 0` |
| `procedencia` | objeto por parámetro | fuente, unidad, justificación, estado |

## Casos de prueba esperados

| Prueba | Entrada | Resultado esperado |
| --- | --- | --- |
| TC-01 | `config/prueba/balance.json` | Carga correcta y valores numéricos iguales a la Tabla II |
| TC-02 | Configuración con `eta_c = 1,2` | Error de validación con el nombre del campo y el rango admitido |
| TC-03 | Configuración con `eta_d = 0` | Error de validación |
| TC-04 | Configuración sin `0` en `malla_k` | Error: la malla debe incluir `K = 0` |
| TC-05 | Configuración con `d_min ≥ d_max` | Error de validación |
| TC-06 | Configuración con `p = 0` o `p > 1` | Error de validación |
| TC-07 | Configuración `experimento` sin `semilla` | Error: la semilla es obligatoria en experimentos |
| TC-08 | Configuración `experimento` con parámetros marcados `pendiente` | Carga el archivo pero se niega a ejecutar: informa qué falta |
| TC-09 | Configuración con un campo desconocido | Error que nombra el campo, sin ignorarlo en silencio |

Los mensajes de error son parte de la prueba: se comparan el tipo de error y el nombre del campo, no el texto completo libre.

## Procedencia

Cada parámetro lleva cuatro datos y no menos: fuente, unidad, justificación y estado (`vigente`, `pendiente`, `descartado`). Reglas:

- Sin fuente declarada, el parámetro no existe para el cargador.
- Los supuestos sintéticos se declaran como tales y con su efecto esperado.
- Los valores reales de la planta, mediciones privadas y documentos internos compartidos no entran: el repositorio es público.
- Los cambios de valor conservan el anterior como histórico en `config/README.md`.

## Criterios de aceptación

- [ ] Los casos TC-01 a TC-09 existen antes de la implementación y fallan por ausencia del cargador.
- [ ] `python -m unittest discover -s tests` termina en verde.
- [ ] `config/README.md` contiene la tabla de procedencia completa y un estado por parámetro.
- [ ] La configuración de prueba y la de experimento son archivos distintos y no se mezclan valores.
- [ ] El cargador no aplica valores por defecto silenciosos a campos faltantes.
- [ ] Los parámetros pendientes son explícitos: el archivo experimental se carga y se rechaza su ejecución con la lista de faltantes.
- [ ] La semilla maestra y su reparto por réplica quedan documentados y acordados con Ivett.
- [ ] El cargador usa solo biblioteca estándar; sin dependencias nuevas.

## Verificación

```bash
python -m pip install -e .
python -m unittest discover -s tests -v
```

## Dueño y revisión

| Rol | Persona | Qué verifica |
| --- | --- | --- |
| Dueño | Doménica | Esquema, diccionario, procedencia y validaciones |
| Revisor | Víctor | Que el esquema cubra exactamente las variables del modelo, sin campos sobrantes ni faltantes |

## Dependencias

- **Ninguna.** Puede avanzar en paralelo con `01` y `02`.
- Habilita `04` (semilla y parámetros de muestreo) y `05` (malla, réplicas y archivo experimental).

## Notas

- Este issue no aprueba parámetros experimentales: deja el lugar y las reglas para llenarlos.
- Un archivo experimental con valores pendientes es válido como plantilla y no válido como corrida.
