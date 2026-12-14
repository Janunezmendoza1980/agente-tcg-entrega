# Evaluación ampliada de recuperación

## Objetivo

Explorar si la primera búsqueda vectorial recupera fragmentos conocidos y si la distancia permite distinguir algunas preguntas ajenas. Esta evaluación no prueba el router, la generación, la validación posterior ni las búsquedas correctivas del CRAG.

## Datos y método

- 18 preguntas: 12 sobre reglas de los seis juegos indexados y 6 ajenas, una con filtro de cada juego.
- Las preguntas con referencia incluyen documento, número de fragmento y descripción de la regla en `casos-recuperacion-v1.json`. Se revisó el texto de los fragmentos de referencia en Neon antes de ejecutar la búsqueda.
- El conjunto contiene preguntas relacionadas o paráfrasis de la misma regla. Algunas referencias se eligieron con ayuda de los resultados de la evaluación anterior; por ello no es un conjunto reservado independiente.
- Para cada pregunta se calcula un embedding real con `gemini-embedding-001`, se filtra por juego y se recuperan los 10 fragmentos más cercanos en Neon. No se llama al modelo generativo. La evidencia individual está en `evidencias/recuperacion-20261213T220100Z.json`.
- La métrica cuenta la aparición exacta del fragmento anotado. Un resultado sin ese identificador no implica necesariamente que la recuperación haya fallado: otro fragmento puede contener la regla o un ejemplo válido.

## Resultados del 13/12/2026

| Medida | Resultado |
| --- | ---: |
| Consultas ejecutadas sin error | 18/18 |
| Fragmento anotado entre los 5 primeros | 8/12 |
| Fragmento anotado entre los 10 primeros | 10/12 |
| Distancia mínima de las preguntas con referencia | 0,251–0,331 |
| Distancia mínima de las preguntas ajenas | 0,433–0,505 |

En Cyberpunk, la referencia de la pregunta sobre robar de un mazo vacío no apareció entre los diez primeros, pero el fragmento 7, situado segundo, contiene un ejemplo pertinente de esa situación. En Star Wars, la referencia general sobre una unidad con cero puntos de vida no apareció entre los diez primeros; el fragmento 137, situado quinto, cubre esa situación en el contexto de daño de combate. Habría que revisar también los demás resultados y anotar todos los fragmentos aceptables para medir recuperación con mayor rigor.

La referencia de Cyberpunk sobre ganar con dados Gig quedó en el puesto 10 y la de la base de Star Wars en el puesto 8. Su posición muestra por qué es útil revisar más candidatos antes de decidir cuáles pasan a generación; no demuestra que la selección posterior del CRAG los conserve.

## Exploración de umbral

Con un umbral hipotético de distancia coseno máxima de **0,35**, las 12 preguntas con referencia tuvieron al menos un candidato por debajo y las 6 ajenas no. Esta separación se observó en la misma muestra utilizada para elegir y examinar el valor; no es una validación independiente. Además, que haya un candidato cercano no demuestra que responda correctamente.

Por estas razones **no se ha activado ese umbral en el producto**. Para proponer uno hay que ampliar el conjunto con preguntas difíciles y cercanas al dominio sin respuesta, anotar fragmentos alternativos, separar datos de calibración y prueba por reglas o documentos, y comprobar en un conjunto reservado el coste de descartar evidencia válida. El criterio actual de cinco fragmentos relevantes sigue siendo una heurística, no un umbral de distancia validado.

## Reproducir

`scripts/evaluar_recuperacion.py` usa credenciales configuradas, llama a Vertex y puede consumir créditos. `scripts/resumir_recuperacion.py` solo lee un resultado guardado:

```powershell
.\.venv311\Scripts\python.exe scripts\resumir_recuperacion.py docs\evidencias\recuperacion-20261213T220100Z.json
```

La evaluación de respuestas generadas y la calibración del validador siguen pendientes; la incorporación del nodo se documenta en `06-validacion-respuestas.md`.
