# Comprobación de los juegos para la entrega

## Alcance

El 14 de diciembre de 2026 se ejecutó una pregunta por cada uno de los seis reglamentos indexados en Neon, con el grafo CRAG, recuperación real y Vertex. Para comprobar específicamente los reglamentos se fijaron el juego y la ruta de reglas; esta prueba no evalúa el router. Las preguntas y referencias proceden de `casos-recuperacion-v2.json`, un conjunto ya utilizado para evaluar recuperación, por lo que la muestra no es independiente ni representativa. Los resultados completos están en `evidencias/comprobacion-juegos-entrega.json`.

| Juego | Comprobación | Resultado observado |
| --- | --- | --- |
| Cyberpunk TCG | Oportunidades de mulligan | Una; coincide con la referencia, pág. 25. |
| Disney Lorcana | Mano inicial de Pack Rush | Cinco cartas; coincide, págs. 45-46. |
| Flesh and Blood | Elección de fallar una búsqueda no verificable | Sí, con las condiciones indicadas; coincide con la referencia. La búsqueda adicional falló y la respuesta lo advirtió. |
| Magic: The Gathering | Modificador de mano de Vanguard | Mano inicial y mano máxima; coincide con la referencia. |
| One Piece | Cartas iniciales de vida | Tantas como el valor de vida del líder; coincide con la referencia. |
| Star Wars: Unlimited | Límite máximo de cartas en mano | No hay límite; coincide con la referencia. |

Las seis respuestas principales coinciden con la referencia anotada y fueron marcadas como respaldadas por el validador. Esto no acredita que todos los juegos, reglas y preguntas funcionen. Los tiempos oscilaron entre 33,2 y 120,3 segundos y hubo varios errores 504 transitorios de Vertex; en un caso también falló la búsqueda correctiva. Son seis ejecuciones aisladas, no percentiles ni una medición de disponibilidad. El validador usa un modelo y no reemplaza la revisión humana.

Digimon figura entre los juegos de la herramienta de banlist, pero su PDF de la práctica no quedó indexado porque no se extrajo texto útil. No se presenta como reglamento consultable por RAG. La banlist es una selección parcial, con fuente y fecha; un resultado ausente significa legalidad desconocida. Las restricciones por parejas y la actualización automática no están implementadas.
