# Fase 6.3 · Correcciones y comparación de ensayos SWU

> Estado histórico de esta fase. La ejecución posterior de la reserva y las pruebas de imagen se documentan en [evaluación independiente](42-swu-reserva.md) y [comparación visual](43-swu-vision.md).

El 22 de diciembre de 2026 se volvió a ejecutar el [ensayo de ocho conversaciones](37-swu-evaluacion-independiente.md). La revisión de IA pasó de **5/8 a 8/8 completos**. Mejoraron los dos casos de búsqueda fallida y la aclaración de coste. Se conservaron los cinco aciertos anteriores.

[Comparar en Langfuse](https://cloud.langfuse.com/project/cmv6g3qpk01u9ad0edjyqt9y6/experiments/results?baseline=851a230745f589ee&c=6ee09f22f9dcf0e6&layout=grid&diff=comparison) · [Primera ejecución](https://cloud.langfuse.com/project/cmv6g3qpk01u9ad0edjyqt9y6/experiments/results?baseline=851a230745f589ee) · [Segunda ejecución](https://cloud.langfuse.com/project/cmv6g3qpk01u9ad0edjyqt9y6/experiments/results?baseline=6ee09f22f9dcf0e6)

## Qué cambió

- El router conserva juntos el título y el código de cada carta. El MCP separa una referencia al principio o al final, resuelve los códigos de reimpresión y exige que el título, con o sin subtítulo, coincida en inglés o español con la identidad identificada. Si el título contradice al código, el estado `incompatible` pide confirmación. Un código inexistente no activa una búsqueda alternativa por nombre.
- En preguntas de pago se amplía la búsqueda con los conceptos de coste, penalización de aspecto y modificadores. La generación de SWU pide los datos decisivos que falten, incluidos los aspectos que aportan el líder y la base.
- Para SWU, Gemini selecciona los fragmentos que respaldan cada párrafo. La aplicación incorpora el documento y las páginas desde sus metadatos antes de validar la respuesta. Un identificador inválido o una referencia de sección no verificada se descarta junto con la respuesta. El control de procedencia no garantiza por sí solo que el párrafo esté respaldado semánticamente.
- La interfaz agrupa páginas de un mismo documento y conserva el énfasis de la conclusión. Este último ajuste de presentación se hizo tras el ensayo. Langfuse conserva el texto original del grafo.

## Resultados por conversación

| Caso | Fase 6.2 | Fase 6.3 | Antes | Después |
|---|---|---|---:|---:|
| D001 · Reagrupamiento | Completo | Completo | 18,828 s | 15,578 s |
| D002 · Carta revelada | Completo | Completo | 24,000 s | 14,375 s |
| D003 · Bail Organa | Incorrecto | Completo | 7,609 s | 15,391 s |
| D004 · ISB Agent | Incorrecto | Completo | 6,985 s | 16,234 s |
| D005 · Curación | Completo | Completo | 17,141 s | 14,812 s |
| D006 · Mon Mothma, dos turnos | Completo | Completo | 25,781 s | 18,266 s |
| D007 · Elección de Yoda | Completo | Completo | 4,188 s | 3,890 s |
| D008 · Recursos | Parcial | Completo | 18,516 s | 11,391 s |

D003 identifica SOR-094 y explica por qué «otra» excluye al propio Bail. D004 recupera SOR-176 y condiciona el daño a revelar el evento. D008 evita dar una cifra sin información suficiente e identifica el coste impreso, los aspectos de la carta, el líder, la base y los modificadores. También se comprobó directamente que el MCP rechaza `Bail Organa (SOR-176)`, conserva la ambigüedad del nombre aislado y acepta un subtítulo coincidente.

## Medición conjunta

| Indicador | Fase 6.2 | Fase 6.3 |
|---|---:|---:|
| Conversaciones completas según revisión de IA | 5/8 | 8/8 |
| Presencia de al menos una página de referencia en las fuentes | 4/6 | 6/6 |
| Fichas requeridas en el último turno | 1/3 | 3/3 |
| Selector con las opciones de control | 1/1 | 1/1 |
| Media por turno | 13,672 s | 12,215 s |
| Mediana por turno | 17,141 s | 14,375 s |
| Suma de tiempos de los nueve turnos | 123,048 s | 109,937 s |
| Llamadas generativas | 37 | 46 |
| Tokens de entrada / salida de Gemini | 45.897 / 2.481 | 61.853 / 2.689 |
| Embeddings, llamadas / tokens | 15 / 473 | 19 / 712 |
| Generación según Langfuse | 0,0911745 USD | 0,1169805 USD |

La media observada por turno descendió un 10,7 %. El coste de generación creció un 28,3 %. D003 y D004 juntos pasaron de 0,004785 a 0,035550 USD al llegar hasta la generación y validación. Los otros seis casos redujeron el coste agregado. Los embeddings no tienen precio registrado. Las cifras excluyen estos importes y la infraestructura.

## Control del experimento

Se mantuvieron el dataset `swu-ensayo-v1`, su huella, la rúbrica, Gemini 3.5 Flash, gemini-embedding-001, el catálogo en Neon, el MCP y el reglamento v9.0. Cada ejecución utilizó ocho hilos temporales independientes. La comprobación por API cotejó las 16 trazas con las entradas, respuestas y contadores de uso locales, y recuperó 34 mediciones por ejecución. Se registró `swu_completo_revision_ia` después de evaluar las respuestas con la clave del ensayo. La segunda ejecución tuvo 65 llamadas de modelo sin intentos fallidos observados. Pasaron 298 pruebas locales.

El ensayo se utilizó para corregir el sistema. La puntuación describe estos ocho casos y procede de una revisión de IA. La muestra y una ejecución por versión son insuficientes para estimar la precisión general o atribuir una mejora estable de latencia. Los 40 casos reservados permanecen pendientes de evaluación.

Para verificar de nuevo las dos ejecuciones sin invocar Vertex, desde la copia ejecutable con el entorno activo, usar las siguientes órdenes.

```powershell
python scripts/verificar_swu.py ../evaluacion-swu-v1/langfuse/swu-20261222T080434Z.json
python scripts/verificar_swu.py ../evaluacion-swu-v1/langfuse/swu-20261222T082616Z.json
```
