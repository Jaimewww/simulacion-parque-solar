# Cómo contribuir

Este repositorio se trabaja con un issue por tarea, una rama por issue y un pull request revisado por otra persona del equipo. La regla central es simple: **primero se escribe la prueba que debe fallar, después la implementación mínima que la hace pasar, y al final se confirma que lo que ya funcionaba sigue funcionando.**

## Ruta rápida

1. Elige un issue de [`docs/issues/primera-ronda/`](docs/issues/primera-ronda/) (o el issue publicado equivalente en GitHub) y confirma que sus dependencias estén cerradas.
2. Crea la rama: `git switch -c feat/<id>-<descripcion-corta>`.
3. Escribe las pruebas con los valores esperados del issue y ejecútalas para ver el fallo: `python -m unittest discover -s tests`.
4. Implementa lo mínimo necesario hasta que pasen, y añade la prueba de preservación de lo ya existente que toca tu cambio.
5. Abre el pull request con el comando ejecutado, las pruebas y un ejemplo reproducible; pide revisión a la persona indicada en el issue.

## Flujo de trabajo

| Paso | Qué se hace | Evidencia que queda |
| --- | --- | --- |
| 1. Issue | Se acuerda alcance, rutas objetivo, criterios de aceptación, dueño, revisor y dependencias | Issue con criterios verificables |
| 2. Rama | Una rama por issue, desde la rama principal actualizada | Nombre `feat/<id>-...` |
| 3. Pruebas primero | Se escriben las pruebas con los valores esperados y se observa el fallo | Salida de la suite fallando por la razón correcta |
| 4. Implementación | Cambio mínimo que hace pasar las pruebas | Suites enfocadas en verde |
| 5. Pull request | Descripción con alcance, fuera de alcance, comandos y resultados | Revisión de otra persona |
| 6. Integración | Se resuelven comentarios y se integra | Historial con la revisión registrada |

## Reglas de contenido

- **Procedencia de parámetros.** Ningún valor entra al código sin fuente declarada o supuesto sintético explícito, registrado según [`config/README.md`](config/README.md) y el diccionario de datos. Si un valor no tiene procedencia, el issue queda bloqueado, no se rellena con un número plausible.
- **Configuración de prueba frente a configuración de experimento.** Los valores de las Tablas II y III–V son datos de verificación: sirven para probar la implementación, no para dimensionar. Las corridas experimentales usan archivos separados y todavía no existen.
- **Tolerancias.** Las comparaciones de verificación usan tolerancia absoluta `1e-9` en la unidad de cada magnitud. La tolerancia experimental y los criterios de precisión estadística están pendientes de decisión; no se fijan en un pull request.
- **Unidades.** Energía en kWh, costos en USD, costos unitarios en USD/kWh. Toda función, tabla o mensaje publica la unidad.
- **Datos privados.** No se suben datos de la planta, documentos compartidos internos, credenciales ni material bibliográfico. Los documentos públicos se escriben con nombres de pila.
- **Resultados.** `results/` contiene artefactos de ejecución y no se versiona. Se versionan configuración, código y pruebas, no las salidas.

## Estructura objetivo

| Ruta | Uso |
| --- | --- |
| `src/solar_sim/` | Paquete instalable; un módulo por responsabilidad del modelo |
| `tests/` | Pruebas `unittest` con nombres que describen el comportamiento esperado |
| `tests/fixtures/` | Datos numéricos versionados de los casos de verificación (sin aserciones) |
| `config/` | Configuración declarativa por tipo de corrida |
| `results/` | Salidas generadas; ignorado por Git |

Requisitos: Python 3.10 o superior, instalación editable con setuptools (`python -m pip install -e .`) y sin dependencias de ejecución hasta que un módulo implementado las necesite.

## Antes de abrir un pull request

- [ ] La suite pasa: `python -m unittest discover -s tests`.
- [ ] Cada criterio de aceptación del issue tiene una prueba o una verificación observada.
- [ ] Las pruebas nuevas fallaban antes del cambio por la razón correcta.
- [ ] Se añadió una prueba de preservación para cada comportamiento existente que toca el cambio.
- [ ] El pull request indica el comando ejecutado, el resultado y un ejemplo reproducible.
- [ ] Se declaran explícitamente el alcance y lo que queda fuera de alcance.
- [ ] No hay rutas fuera de las acordadas, ni archivos de resultados, ni datos privados.
- [ ] Si el cambio modifica ecuaciones, unidades o criterios, se actualizaron [`docs/modelo.md`](docs/modelo.md) y [`config/README.md`](config/README.md).

## Revisión

Quien revisa comprueba tres cosas: que el código corresponda al modelo de [`docs/modelo.md`](docs/modelo.md), que los criterios de aceptación del issue estén cubiertos por pruebas, y que no haya parámetros sin procedencia ni cambios fuera de alcance. La revisión del modelo matemático la hace Víctor; la de procedencia y diccionario de datos, Doménica; la de muestreo y generadores, Ivett; la de malla y análisis experimental, Martina; la integración y el comando reproducible, Jaime.

Si el issue no alcanza para decidir algo que cambia el modelo, el resultado esperado o el alcance, se detiene el trabajo y se pregunta en el issue. No se completa el hueco con una suposición silenciosa.

## Siguiente paso

Toma el issue 01 de balance diario y escribe primero sus pruebas con los valores esperados de las Tablas III, IV y V: [`docs/issues/primera-ronda/01-balance-diario.md`](docs/issues/primera-ronda/01-balance-diario.md). El plan completo está en [`docs/roadmap.md`](docs/roadmap.md).
