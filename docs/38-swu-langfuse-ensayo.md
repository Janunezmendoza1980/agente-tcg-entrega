# Fase 6.2 · Primer ensayo de SWU en Langfuse

El 22 de diciembre de 2026 se ejecutaron los **8 casos de ensayo** de la [rúbrica v1](37-swu-evaluacion-independiente.md), con 9 turnos y 8 hilos aislados. El [experimento en Langfuse](https://cloud.langfuse.com/project/cmv6g3qpk01u9ad0edjyqt9y6/experiments/results?baseline=851a230745f589ee) conserva la primera ejecución. La revisión de IA calificó cinco conversaciones como completas (62,5 %), una como parcial y dos como incorrectas. Las 40 conversaciones reservadas quedaron fuera del ensayo. La muestra sirve para detectar problemas antes de estimar la calidad en la reserva.

## Resultados

| Caso | Resultado | Tiempo por conversación | Observación |
|---|---|---:|---|
| D001 · Reagrupamiento | Completo | 18,828 s | Explica que se roba antes de elegir el recurso y que se prepara al final. |
| D002 · Carta revelada | Completo | 24,000 s | Reconoce que vuelve a ser información oculta. La página 45 respalda la respuesta. |
| D003 · Bail Organa | Incorrecto | 7,609 s | No encuentra la ficha y deja sin resolver si puede asignarse la Experiencia. |
| D004 · ISB Agent | Incorrecto | 6,985 s | No recupera la ficha y omite la condición de revelar el evento para hacer daño. |
| D005 · Curación | Completo | 17,141 s | Retira un daño y descarta el exceso. |
| D006 · Mon Mothma | Completo | 25,781 s | Recupera SOR-096 en el segundo turno y explica qué se revela al elegir al Rebelde. |
| D007 · Yoda | Completo | 4,188 s | Ofrece seis opciones de carta y espera la elección del usuario. |
| D008 · Tres recursos | Parcial | 18,516 s | Solicita coste y modificadores. Omite comprobar los aspectos de líder y base. |

El grafo entregó una salida en todos los turnos. Las dos búsquedas fallidas terminaron antes de recuperar el reglamento o validar una respuesta. Su menor duración influye en la media. En D002 y D005 las páginas respaldan las conclusiones, aunque hay referencias secundarias de apartado imprecisas. La rúbrica distingue el resultado de la regla de la precisión de sus citas.

## Diagnóstico reproducido en el MCP

Se comprobó la consulta directa de solo lectura tras cerrar el experimento, sin modificar las trazas ni el agente.

| Entrada literal | Resultado |
|---|---|
| `Bail Organa (SOR-094)` | Sin coincidencia |
| `SOR-094` | Identificada |
| `Bail Organa` | Tres candidatas |
| `ISB Agent (SOR-176)` | Sin coincidencia |
| `SOR-176` | Identificada |
| `ISB Agent` | Identificada |

El buscador reconoce un código aislado. Al llegarle título y código en una misma cadena, trata ambos como parte del título. Las cartas sí están en Neon. La corrección propuesta es separar los dos campos, buscar por código y comprobar el título en los idiomas disponibles. Una discrepancia debe pedir aclaración. Para D008 conviene comprobar que se piden también los aspectos de la base y del líder. Estas mejoras quedan para un ensayo posterior, con resultados independientes de esta primera ejecución.

## Métricas guardadas

| Medida en Langfuse | Resultado | Qué significa |
|---|---:|---|
| `swu_salida` | 8/8 | Hay una respuesta o petición de aclaración en todos los turnos. |
| `swu_pagina` | 4/6 | Alguna página de la clave figura en las fuentes del turno final de los casos resolubles. |
| `swu_fichas` | 1/3 | El turno final incluye las fichas exigidas en los casos resolubles con carta. |
| `swu_opciones` | 1/1 | El selector contiene las dos identidades de control. |
| `swu_segundos` | 15,381 s de media | Tiempo por conversación, incluida la inicialización de servicios y el envío de trazas. |
| `swu_completo_revision_ia` | 5/8 | Revisión posterior de la conclusión, fundamento y errores críticos. El comentario distingue los parciales de los incorrectos. |

La puntuación de revisión se registró después de cerrar la ejecución y no representa una revisión humana ciega. El validador del propio grafo consideró respaldadas las cinco respuestas que evaluó, incluida la incompleta de D008. El respaldo de los fragmentos y la suficiencia de la respuesta son criterios diferentes.

## Latencia y coste

La suma de los tiempos por turno fue de 123,048 s. La media fue de **13,672 s por turno** y la mediana de 17,141 s. El caso de seguimiento necesitó 4,156 s para la ficha y 21,625 s para la pregunta posterior. Se ejecutó secuencialmente con el SDK Langfuse 5.3.0, Vertex, MCP local, Neon con 2.560 fichas y la edición 9.0 del reglamento. Se usó memoria en proceso con un grafo nuevo para cada caso. Se mantuvieron el router y el validador reales.

| Modelo | Llamadas | Tokens de entrada | Tokens de salida | Coste en Langfuse |
|---|---:|---:|---:|---:|
| gemini-3.5-flash | 37 | 45.897 | 2.481 | 0,0911745 USD |
| gemini-embedding-001 | 15 | 473 | 0 | Sin precio registrado |

Los costes de generación registrados equivalen a 1,50 USD por millón de tokens de entrada y 9 USD por millón de salida. Son valores observados en el experimento. El archivo local de tarifas carece de precio para estos modelos. La cifra de Langfuse excluye los embeddings sin tarifa y los costes de infraestructura. La facturación de Google queda fuera de esta medición.

## Reproducción y verificación

La ejecución se hizo desde `outputs/agente-final`, con su entorno Python y las credenciales locales. Esta primera orden consulta la API de Langfuse y coteja las entradas, referencias, salidas, puntuaciones y consumo con los archivos locales. No vuelve a ejecutar las preguntas.

```powershell
python scripts/verificar_swu.py ../evaluacion-swu-v1/langfuse/swu-20261222T080434Z.json
```

El directorio de resultados incluye el manifiesto JSON, los turnos JSONL, la revisión por caso y el resumen verificado. La opción `--publicar-revision` del verificador acepta una revisión vinculada al mismo experimento. Las revisiones ya publicadas se comprueban sin duplicarlas. Se recuperaron las 8 trazas y 34 mediciones desde la API. Se conciliaron 52 llamadas de modelo por nombre, paso y tokens, sin intentos fallidos observados. La suite local pasó 276 pruebas.

Para generar **otro experimento con consumo de Vertex**, usar la orden siguiente. El ejecutor sincroniza únicamente el ensayo validado, verifica las ocho entradas antes de ejecutar y se detiene si encuentra elementos ajenos o alterados. El agente recibe únicamente la pregunta del turno actual. En una interrupción se guardan las opciones disponibles y se detiene la conversación sin elegir en nombre del usuario.

```powershell
python scripts/evaluar_swu.py --ejecutar --destino ../evaluacion-swu-v1/langfuse
```
