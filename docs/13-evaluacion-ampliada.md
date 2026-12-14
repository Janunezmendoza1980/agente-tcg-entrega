# Evaluación ampliada de recuperación y validación

## Alcance y método

El 13/12/2026 se preparó un segundo conjunto después de elegir el valor exploratorio de distancia 0,35 de la evaluación anterior. Incluye seis reglas concretas —una por juego— y seis preguntas sobre cartas ficticias cercanas al dominio. Se comprobó mediante búsqueda textual que el nombre distintivo de cada carta ficticia no aparece en los fragmentos indexados del juego correspondiente. Eso no es una demostración matemática de que todo el corpus carezca de cualquier respuesta relacionada.

Las reglas de este conjunto usan referencias diferentes a las anotadas en la evaluación anterior. Los casos se prepararon con conocimiento del mismo corpus y son pocos: no constituyen una muestra representativa ni una prueba ciega independiente de todo el desarrollo.

## Primera búsqueda vectorial

Se ejecutaron las 12 consultas contra Neon con embeddings reales, con el juego fijado. El CRAG completo no intervino en esta medición.

| Medida | Resultado |
| --- | ---: |
| Consultas sin error | 12/12 |
| Referencia anotada entre los cinco primeros | 4/6 |
| Referencia anotada entre los diez primeros | 5/6 |
| Preguntas con referencia y algún candidato a distancia ≤0,35 | 6/6 |
| Cartas ficticias y algún candidato a distancia ≤0,35 | 4/6 |

La referencia anotada de Star Wars sobre el límite de cartas en la mano no apareció entre los diez primeros. El fragmento esperado de One Piece apareció en la posición 6. La ausencia de una referencia exacta no excluye que otro fragmento resulte útil; una anotación completa requeriría revisar todos los candidatos.

El valor 0,35 se eligió en la muestra anterior, antes de esta ejecución. En esta segunda muestra deja pasar como cercanas cuatro preguntas sobre cartas ficticias. **No se ha aplicado al producto**: una distancia corta no demuestra que los fragmentos respondan la pregunta. Este resultado tampoco demuestra que el CRAG completo responda erróneamente, porque aún evalúa relevancia y valida la respuesta.

Casos y datos: `casos-recuperacion-v2.json` y `evidencias/recuperacion-20261213T225445Z.json`.

## Validador de respuestas

Se probaron 12 afirmaciones sintéticas contra fragmentos reales: seis respaldadas y seis que contradecían la misma regla. El modelo aceptó las seis respaldadas y rechazó las seis contradictorias; no hubo errores de llamada en esta ejecución. En esta muestra hubo **0/6 falsos rechazos y 0/6 falsas aceptaciones**.

Son pares sencillos, escritos para esta prueba, con un único fragmento y una cita directa. No permiten estimar el comportamiento ante respuestas largas, citas incorrectas, contradicciones sutiles o instrucciones maliciosas, ni extrapolar una tasa de error. El mismo modelo se utiliza para responder y validar en el producto.

Casos y datos: `casos-validador-v2.json` y `evidencias/validador-20261213T225543Z.json`.

## CRAG ante cartas ficticias

Se ejecutaron tres preguntas —Cyberpunk, Flesh and Blood y Star Wars— por el grafo real con la ruta y el juego fijados, recuperación y evaluación reales, y sin llamadas al router. En los tres casos indicó que no había información suficiente y no generó una regla o coste para la carta. La validación posterior se omitió porque el CRAG no generó respuesta con evidencia. Este resultado es compatible con que los candidatos iniciales aparecieran cercanos: la evaluación de relevancia posterior los descartó.

Datos: `evidencias/sin-respuesta-20261213T225646Z.json`. Los nombres de las seis cartas ficticias no tuvieron coincidencias textuales en su juego al preparar la prueba.

## Ejecución y límites

Los scripts `evaluar_recuperacion.py --casos docs/casos-recuperacion-v2.json`, `evaluar_validador.py` y `evaluar_sin_respuesta.py` usan Neon y Vertex y pueden consumir créditos. Los tres casos completos fijaron ruta y juego para aislar el CRAG; quedan por evaluar con el router real, incluidos cambios de juego, negaciones y conversaciones de varios turnos. Tampoco se calculó el coste de estas ejecuciones.

Para continuar con la evaluación rigurosa se necesitan más reglas y documentos, varios fragmentos válidos anotados por pregunta, casos cercanos al dominio sin respuesta y un conjunto reservado antes de calibrar. También conviene evaluar citas falsas y afirmaciones parcialmente respaldadas, medir latencia y revisar manualmente las respuestas generadas.

## Citas inventadas y respuestas parcialmente respaldadas (14/12/2026)

Se añadieron doce casos derivados de los seis pares válidos anteriores: seis respuestas con el dato correcto pero un documento citado inexistente y seis con el dato correcto más una afirmación no respaldada. El validador real de Vertex rechazó las doce (6/6 y 6/6), sin errores de llamada en esta ejecución. Casos: `casos-validador-v3.json`; resultados: `evidencias/validador-20261214T073911Z.json`.

Estos casos comparten fragmentos y formulaciones con la evaluación previa y las alteraciones son evidentes. No constituyen una muestra independiente ni demuestran protección frente a citas sutilmente erróneas o afirmaciones complejas. Ejecución: `python scripts/evaluar_validador.py --casos docs/casos-validador-v3.json`; utiliza Neon y Vertex y puede consumir créditos.
