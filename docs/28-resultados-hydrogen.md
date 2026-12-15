# Evaluación de Gemini 4 Hydrogen en Vertex AI

## Objetivo y método

Se compararon `gemini-3.8-flash`, desplegado, y `gemini-4-hydrogen` en una copia aislada de la aplicación. La hipótesis y el criterio de decisión se fijaron en el [plan previo](27-plan-comparacion-hydrogen.md). Las 88 mediciones se realizaron en secuencia con orden alterno. Hydrogen utilizó `thinking_level=MEDIUM` y un límite de salida ampliado; la referencia conservó su configuración en producción. No se modificaron TTS, embeddings, base de datos ni aplicación desplegada. En el caso de seguimiento se reutilizaron descripciones privadas en un hilo de memoria temporal, sin publicar sus transcripciones.

| Prueba | Gemini 3.8 Flash | Gemini 4 Hydrogen | Calidad observada |
|---|---:|---:|---|
| Router, 10 por modelo | 8,42 s | 2,18 s | 9/10 frente a 10/10; la referencia recibió un 504. |
| Validador, 16 por modelo | 2,53 s | 2,37 s | 16/16 en ambos; sin falsas aceptaciones en esta muestra. |
| Imagen, 6 por modelo | 4,98 s | 10,29 s | Hydrogen describió los colores de unos aspectos sin nombrarlos en una lectura; la referencia los nombró en ambas. |
| Audio, 8 por modelo | 4,13 s | 4,87 s | 8/8 transcripciones exactas tras normalización y negación conservada en ambos. |

Las cifras de la tabla son medianas. En una comprobación previa, fuera de la batería principal y sin pareja simultánea, Hydrogen transcribió «Ancient Den» como «Ancient Ten»; en sus dos repeticiones posteriores de ese audio acertó. La revisión de imágenes fue manual y no ciega; la omisión de un nombre de aspecto puede afectar una consulta de reglas. Los audios fueron sintéticos, de una sola voz y sin ruido.

## Recorridos completos y continuidad

El modelo actual respondió y validó los tres casos generales: Magic 60,16 s, Lorcana 35,77 s y One Piece 27,83 s. Hydrogen no completó Magic ni Lorcana por errores 504 en el router; sus 27,58 y 29,58 s son tiempos hasta la aclaración, no latencias de una respuesta correcta. En One Piece ambos respondieron y validaron: 27,83 s frente a 148,02 s para Hydrogen, con dos 504 recuperados en este último.

En la pregunta de seguimiento con dos cartas anteriores, ambos seleccionaron las cartas pertinentes y devolvieron una respuesta respaldada: el modelo actual tardó 48,76 s y Hydrogen 195,67 s. En el recorrido de Hydrogen se registró un 504 y una salida de evaluación CRAG que no pudo interpretarse; el proceso continuó y el validador aceptó la respuesta. Esta única muestra no permite estimar la velocidad habitual ni la disponibilidad del proveedor. No se calcula una mediana comparativa de los cuatro recorridos como si las dos aclaraciones fueran respuestas correctas.

## Decisión y límites

**Se mantiene Gemini 3.8 Flash.** Hydrogen mejoró el router aislado en esta muestra, pero fue más lento en los dos recorridos completos comparables, no finalizó otros dos por 504 y omitió identificar explícitamente un aspecto en una lectura. No se ha modificado la configuración ni se ha desplegado ningún cambio de modelo. Los errores 504 corresponden al servicio y no permiten inferir por sí solos una peor capacidad de razonamiento. Las muestras son pequeñas, no independientes y sensibles a carga, reintentos y configuración.

Los datos caso por caso, códigos transitorios y tokens disponibles están en [la evidencia estructurada](evidencias/comparacion-hydrogen-v1.json). No se interpreta una tarifa ausente como coste cero. La aplicación se ha detenido en AWS a solicitud del autor; el almacenamiento y otros recursos conservados pueden seguir generando cargos.
