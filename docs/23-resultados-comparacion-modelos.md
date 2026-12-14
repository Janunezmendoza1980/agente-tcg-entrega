# Comparación experimental de modelos de Vertex AI

## Objetivo, hipótesis y método

La hipótesis era que `gemini-3.5-flash-lite` reduciría el tiempo respecto a `gemini-3.8-flash` sin perjudicar datos de reglas. El protocolo y el criterio de decisión se fijaron antes de medir en [el plan](22-plan-comparacion-modelos.md). Se ejecutaron 86 casos secuenciales, en parejas con el orden alternado, usando las mismas configuraciones del agente, su router, validador, lectura multimodal y grafo; no se cambió la aplicación desplegada. En el recorrido completo se usó memoria en proceso y un hilo nuevo por consulta; Neon se consultó para el corpus. Las trazas automáticas del agente se desactivaron durante la medición para evitar efectos de exportación en el tiempo.

Para cada pareja de componentes se hicieron dos repeticiones por modelo; en el recorrido completo solo una por caso y modelo. Se midió tiempo transcurrido, uso de tokens disponible y salida. Las imágenes se revisaron manualmente, sin evaluación ciega. El WER compara palabras normalizadas sin distinguir mayúsculas, tildes o puntuación; se revisaron también los términos críticos. El criterio previo exigía mejorar la mediana completa al menos un 15 %, sin nuevos fallos técnicos, falsas aceptaciones ni degradación de puntos críticos de calidad.

## Resultados

| Modalidad | 3.8 Flash: mediana | 3.5 Flash-Lite: mediana | Resultado de calidad |
|---|---:|---:|---|
| Router (10 por modelo) | 6,98 s | 0,87 s | Ambos 10/10 rutas y juegos esperados. |
| Validador (16 por modelo) | 4,59 s | 1,45 s | Ambos 16/16; ninguna falsa aceptación ni falso rechazo en estos casos. |
| Imagen (6 por modelo) | 9,80 s | 4,01 s | El candidato confundió aspectos en 2 lecturas y cometió errores adicionales de rareza o identificación. |
| Audio (8 por modelo) | 3,54 s | 1,60 s | Transcripciones exactas normalizadas: 8/8 frente a 6/8. |
| Agente completo (3 por modelo) | 33,04 s | 18,78 s | Consultas de Magic, Lorcana y One Piece; ver evidencia por caso. |

La diferencia de las medianas de los tres recorridos completos fue 43.1 % a favor del candidato si el signo es positivo. Con solo tres consultas y una ejecución por consulta, esta cifra es exploratoria: carga, recuperación y variabilidad del proveedor pueden influir. Las llamadas de cada recorrido incluyen el coste temporal del grafo y de sus servicios; no equivalen a la latencia aislada de una sola llamada al modelo.

En una lectura de Darth Vader, Flash-Lite interpretó como relacionado con la Fuerza un símbolo de Villainy que restringe qué unidades pueden jugarse; en otra carta intercambió los aspectos. También hubo lecturas incorrectas de rareza o identificación de colección. Las dos salidas del modelo actual reconocieron Villainy en la habilidad de Vader. No se publican las imágenes oficiales ni sus transcripciones completas.

En audio, el modelo candidato transcribió una vez «Star Wars: Galaxy of Heroes» cuando se decía «Star Wars Unlimited» y otra vez interpretó «banlist» como «van list». La negación «no» se conservó en ambas repeticiones de ese caso para cada modelo. Los cuatro audios son sintéticos, de una sola voz y sin ruido: no demuestran comportamiento con hablantes, acentos o grabaciones reales diversos.

Se observó un 504 durante una lectura de imagen de 3.8 Flash: el reintento de la aplicación tuvo éxito. La primera versión de este experimento no registraba todos los reintentos de forma estructurada; solo puede afirmarse que se observó esa incidencia y que las llamadas completaron o reportaron su resultado final. El script reproducible incorpora después captura de códigos transitorios sin guardar mensajes sensibles.

El experimento de Langfuse ([registro](https://cloud.langfuse.com/project/cmv6g3qpk01u9ad0edjyqt9y6/experiments/results?baseline=bfbf6e62dd8df59a)) contiene las mediciones ya ejecutadas: cargarlo no vuelve a invocar los modelos ni mide otra vez su latencia. Los detalles estructurados están en [la evidencia JSON](evidencias/comparacion-modelos-v1.json). No se interpretan tokens o costes no disponibles como cero; no se calcula un precio sin tarifas verificadas. Los casos reutilizan ejemplos del desarrollo y son pocos; los indicadores y la revisión manual no garantizan la exactitud futura ni son una evaluación independiente.

## Decisión y reproducción

**Se mantiene `gemini-3.8-flash` en producción**: aunque el candidato es más rápido en esta muestra, confunde un nombre de juego y símbolos relevantes para las reglas, por lo que incumple el criterio de no deteriorar aspectos críticos. No se modificaron el modelo de embeddings ni el de síntesis de voz. No se hizo un despliegue de cambio de modelo; el proceso CI/CD ya existente se describe en [CI/CD](19-ci-cd.md).

La documentación y los recursos de evaluación se publicaron en el commit `0ce285d`; se ejecutó manualmente la [CI de GitHub Actions](https://github.com/Janunezmendoza1980/agente-tcg-entrega/actions/runs/49367410109), con resultado satisfactorio, sobre ese commit. La ejecución manual no inicia el flujo de despliegue. Una actualización posterior solo añade esta referencia documental.

El script `scripts/evaluar_modelos_ab.py` reproduce el diseño con credenciales propias, corpus y fragmentos equivalentes en Neon y las imágenes oficiales obtenidas legalmente. Requiere `--trabajo` apuntando a un directorio privado fuera del repositorio y acepta `--imagenes` para ubicar las dos imágenes oficiales. Los audios sintéticos, sus referencias y la carta ficticia están en `datos/evaluacion_modelos/`; los archivos de salida extensos de imágenes deben mantenerse privados. El script consume créditos de Vertex y escribe una nueva evidencia con fecha; la revisión humana sigue siendo necesaria.
