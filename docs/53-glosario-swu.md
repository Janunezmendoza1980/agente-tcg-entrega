# Glosario bilingüe SWU 9.0

Alcance. Las 17 palabras clave de § 7.5.5 a § 7.5.21, con nombres del catálogo
oficial de FFG. No cubre todas las definiciones del reglamento. La clave lógica
es juego + importId editorial, con versión de reglamento para fijar la edición.

| Identificador | ES | EN | Regla | Carta testigo |
|---|---|---|---|---|
| SWU:9.0:K-003 | Emboscada | Ambush | 7.5.5 | [FFG](https://www.starwarsunlimited.com/es/card/6abb956a233693041526a405) |
| SWU:9.0:K-004 | Tesón | Grit | 7.5.6 | [FFG](https://www.starwarsunlimited.com/es/card/6abb9a88ec4dc2579c28441a) |
| SWU:9.0:K-006 | Formidable | Overwhelm | 7.5.7 | [FFG](https://www.starwarsunlimited.com/es/card/6abb96f1a4b56e95f90d7b7a) |
| SWU:9.0:K-008 | Incursión | Raid | 7.5.8 | [FFG](https://www.starwarsunlimited.com/es/card/6abb9a86ec4dc2579c2843ad) |
| SWU:9.0:K-007 | Recuperación | Restore | 7.5.9 | [FFG](https://www.starwarsunlimited.com/es/card/6abb9a86ec4dc2579c2843ad) |
| SWU:9.0:K-001 | Sabotaje | Saboteur | 7.5.10 | [FFG](https://www.starwarsunlimited.com/es/card/6abb98944b54e70cc2cd415f) |
| SWU:9.0:K-002 | Centinela | Sentinel | 7.5.11 | [FFG](https://www.starwarsunlimited.com/es/card/6abb92d9d0061eb813d1d89b) |
| SWU:9.0:K-005 | Escudado | Shielded | 7.5.12 | [FFG](https://www.starwarsunlimited.com/es/card/6abb98e6c1eff338ba71acd8) |
| SWU:9.0:K-009 | Recompensa | Bounty | 7.5.13 | [FFG](https://www.starwarsunlimited.com/es/card/6abb8d789894c4b08907eaf1) |
| SWU:9.0:K-010 | Contrabando | Smuggle | 7.5.14 | [FFG](https://www.starwarsunlimited.com/es/card/6abb8ed23f79e0e2f7a87707) |
| SWU:9.0:K-012 | Coordinación | Coordinate | 7.5.15 | [FFG](https://www.starwarsunlimited.com/es/card/6abb8f7f5fc2bdcc8cb56597) |
| SWU:9.0:K-011 | Sacrificio | Exploit | 7.5.16 | [FFG](https://www.starwarsunlimited.com/es/card/6abb8f44f9999e5654430dc8) |
| SWU:9.0:K-013 | Pilotaje | Piloting | 7.5.17 | [FFG](https://www.starwarsunlimited.com/es/card/6abb910ae6b805dd258b78c6) |
| SWU:9.0:K-014 | Ocultación | Hidden | 7.5.18 | [FFG](https://www.starwarsunlimited.com/es/card/6abb987259cb8ab1c46bfc9d) |
| SWU:9.0:K-015 | Treta | Plot | 7.5.19 | [FFG](https://www.starwarsunlimited.com/es/card/6abb9563233693041526a041) |
| SWU:9.0:K-016 | Apoyo | Support | 7.5.20 | [FFG](https://www.starwarsunlimited.com/es/card/6abb9912ae3314cdc86a3e4e) |
| SWU:9.0:K-017 | Fortificar | Fortify | 7.5.21 | [FFG](https://www.starwarsunlimited.com/es/card/6abb9a87ec4dc2579c2843f2) |

## Procedencia y mantenimiento

Origen: copias locales es-*.json de la API de FFG obtenidas en la fase 7.
Ejecutar python -X utf8 scripts/glosario_swu_ffg.py RUTA_EXPORTACIONES para
reproducir el JSON por salida estándar. Se cruza keywords.name y slug con las
dos cadenas de búsqueda editoriales de la misma carta. El orden reglamentario
está fijado para 9.0. Se comprobó igualdad exacta del resultado con los datos
incluidos. No se comprobó disponibilidad actual de los enlaces. El cargador
valida edición, referencias, identificadores, duplicados y formato de la fuente.
Una revisión nueva requiere revisar numeración y equivalencias antes de publicarla.

## Funcionamiento

glosario_swu.py conserva únicamente el índice público en caché local. La consulta
se mantiene literal y se añaden equivalencias a la búsqueda inicial y correctiva
de SWU. La búsqueda léxica reutiliza las mismas identidades. Generación, revisión,
corrección y contraste resuelven el mismo catálogo por pregunta y textos de las
caras recuperadas. Una mención no implica posesión ni activación. Los alias
Arrollar y Abrumar son pistas contextuales, nunca denominaciones oficiales.
Las equivalencias no constituyen una fuente normativa. Los nombres de cartas,
frases informales y usos adjetivales pueden seguir generando ambigüedad. La
detección es heurística. No identifica todas las paráfrasis ni decide por sí sola
la polaridad. No se modifica la clasificación del juego.

## Verificación local

588 pruebas pasaron en 22,65 s. Incluyen 38 nuevas y la actualización de la
expectativa de Emboscada del validador anterior. La pregunta original de Jose
entra por construir_grafo e InMemorySaver y pasa por ReglasCRAG con router,
base de datos, embeddings y proveedor simulados. Se comprueba la búsqueda
híbrida y que el recorrido normal conserva generación y revisión sin otra
llamada de lenguaje. No se midieron navegador, acierto real ni coste de Vertex.
En 2.000 iteraciones locales de la pregunta original, ampliar la consulta,
extraer términos léxicos y preparar dos veces los datos del dictamen tomó
0,350 ms de mediana y 0,713 ms de p95 en conjunto. Es tiempo de CPU y entorno
local medido por reloj transcurrido, sin red. Hay texto adicional en el contexto
y puede variar el ranking y el número de reintentos, medidos en los lotes siguientes.
Sin migraciones, sin escrituras en Neon. Para revertir, restaurar juntos los
módulos y datos de la revisión previa.

## Comparación dirigida con Vertex — NO GO

A = 6508e1e, B = glosario local. Gemini 3.5 Flash MINIMAL, SWU v9.0,
una ejecución por pregunta y versión, en paralelo, hilos aislados.
Tiempo del grafo completo local, sin navegador ni autenticación.
Revisión de veredictos por IA, sin arbitraje humano ni reserva independiente.

| Métrica | A | B |
|---|---:|---:|
| Veredictos correctos sobre 12 | 9 | 10 |
| Mediana (s) | 4,732 | 4,759 |
| P95 por rango más próximo (máximo, s) | 11,207 | 11,183 |
| Menos de 8 s | 10 | 10 |
| Tokens entrada / salida / embeddings | 83350 / 3454 / 284 | 88226 / 3705 / 520 |
| USD estimados por lote | 0,1718 | 0,1824 |

Ambos aciertan Formidable ES y EN con retirada, Emboscada contra base,
Ambush opcional, Sabotaje, Raid en defensa, mano inicial y adjetivo sin
habilidades. Ambos calculan 3 de daño con Arrollar, aunque solo B usa el
nombre oficial Formidable en la explicación. B resuelve además «sin
Formidable» donde A dejó la respuesta vacía. Ambos se abstienen ante
«¿Abrumar y Formidable son dos nombres para Overwhelm?» y buscan Tesón
como carta al preguntar por fuerza 3 con 2 daños. Estos dos fallos afectan
al objetivo central. Revisar la resolución terminológica y el enrutamiento
antes de publicar. Muestra pequeña, sin atribución causal ni garantía de
repetibilidad. Estimación por uso, no factura. Control preventivo acumulado
0,364265 USD sobre el límite de 2 USD.

## Repetición tras corregir el enrutamiento — GO técnico

Las comparaciones explícitas entre nombres de una misma entrada se resuelven
localmente en SWU. No se generaliza a negaciones, comparaciones entre habilidades
distintas ni preguntas con condiciones. El router admite fuerza impresa junto
a una habilidad con con/sin dentro del vocabulario cerrado de mecánicas.
Las menciones a títulos y códigos externos a ese vocabulario conservan su ruta.

597 pruebas locales superadas. Mismos 12 casos y configuración, usando A ya
medida como referencia. Esta vez se ejecutó solo el candidato. 12/12 veredictos
esperados frente a 9/12 en A. Abrumar se etiqueta como alias no oficial en
6 ms sin Vertex. Tesón da fuerza 5 en 2,013 s. La respuesta al adjetivo
formidable requirió autocorrección. Mediana 4,913 s, P95 9,061 s, 10/12
por debajo de 8 s. Entrada 82 364, salida 3 672, embeddings 441 tokens.
Lote estimado en 0,17236 USD, acumulado de los tres lotes 0,52654 USD.
Una ejecución por caso conocido y revisión por IA. La diferencia de concurrencia
y la variabilidad del modelo impiden atribuir cambios pequeños de tiempo al código.
