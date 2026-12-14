# Dataset y experimento de LangFuse

## Conjunto de evaluación

Se creó el dataset `agente-tcg-evaluacion-v1` con seis casos de `casos-langfuse-v1.json`: reglas de Magic, Lorcana y One Piece; consulta de una carta registrada y otra no registrada en la banlist; y una pregunta sin indicar el juego. Los casos de reglas incluyen una referencia concreta. La banlist es una selección parcial con fecha de consulta 2026-12-10, por lo que su vigencia debe comprobarse por separado.

Cada caso se ejecutó en una conversación aislada, con el grafo real, memoria temporal en proceso, Neon, MCP, Vertex y LangFuse. El experimento es accesible en [LangFuse](https://cloud.langfuse.com/project/cmv6g3qpk01u9ad0edjyqt9y6/experiments/results?baseline=aa002bb8f51873d0). Las trazas y salidas también se recuperaron en `evidencias/langfuse-recuperado-aa002bb8f51873d0.json`.

## Indicadores automáticos

Los evaluadores comprueban dos señales, no la calidad semántica completa:

1. `ruta_esperada`: compara la ruta elegida con la esperada. Resultado: **6/6**.
2. `documento_esperado`: en los tres casos de reglamento, comprueba el nombre de documento entre las fuentes. Resultado: **3/3**. No verifica la página, el contenido ni si todas las afirmaciones están respaldadas.

No se asigna `documento_esperado` a banlist ni al caso ambiguo. Estas puntuaciones no son una medida de precisión general ni una calificación de la corrección de las respuestas.

## Revisión inicial de resultados

| Caso | Resultado observado | Tiempo |
| --- | --- | ---: |
| Magic: mano inicial | Indica siete cartas y cita el reglamento; el dato principal coincide con la referencia. | 33,84 s |
| Lorcana: lore | Indica 20 o más y cita el reglamento; el dato principal coincide con la referencia. | 62,92 s |
| One Piece: mazo vacío | Identifica condición de derrota y cita las páginas 1 y 24. Las afirmaciones adicionales requieren revisión completa. | 41,69 s |
| Banlist registrada | Devuelve la restricción registrada, fuente y fecha; avisa de que la selección es parcial. | 9,28 s |
| Banlist no registrada | Indica que la legalidad es desconocida. | 14,33 s |
| Juego ambiguo | Pide identificar el juego y propone candidatos. | 19,14 s |

El validador automático aprobó las tres respuestas de reglas. Esto es una señal adicional, no una revisión humana exhaustiva ni garantía de corrección. La muestra es pequeña y sus casos ya se usaron durante el desarrollo; no sirve como conjunto independiente para estimar la calidad general. Los tiempos dependen de red y proveedor y no representan una medición estadística.

## Reproducir

```powershell
.\.venv311\Scripts\python.exe scripts\evaluar_langfuse.py
```

El comando usa LangFuse, Neon y Vertex y puede consumir créditos. Crea el dataset si no existe y añade solo los identificadores que falten; no sobrescribe casos ya existentes. Cada ejecución crea un experimento nuevo. Se pueden recuperar los resultados de uno mediante `scripts/recuperar_experimento_langfuse.py <experiment_id>`.

En la primera ejecución, los seis resultados y puntuaciones quedaron guardados en LangFuse, pero falló la exportación local debido a una incompatibilidad en la serialización del SDK. Se recuperaron los seis desde la API y se corrigió el script; una prueba local comprueba la serialización actual. No fue necesario repetir las llamadas al modelo.

## Pendiente

Ampliar el dataset con casos de los otros tres reglamentos, negaciones, cambios de juego, preguntas cercanas al dominio sin respuesta y respuestas deliberadamente incorrectas; separar un conjunto reservado independiente. También deben evaluarse falsos rechazos y falsas aceptaciones del validador, costes, latencia y revisión humana de cada afirmación.
