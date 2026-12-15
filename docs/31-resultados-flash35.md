# Evaluación exploratoria: Gemini 3.5 Flash

## Objetivo y método

Se comparó Gemini 3.5 Flash con el modelo de referencia Gemini 3.8 Flash en dos baterías aisladas de 88 mediciones cada una, por parejas secuenciales y orden alterno. No se inició AWS. Cada batería comprende 10 pruebas de enrutador, 16 de validador, 6 lecturas de imagen, 8 transcripciones, tres consultas completas y un seguimiento entre cartas por modelo. Las imágenes oficiales y las salidas privadas no se publican; se revisaron las características relevantes. Los audios fueron sintéticos. Se trata de muestras pequeñas, reutilizadas y no ciegas; los tiempos y resultados no garantizan rendimiento futuro. [Plan y criterio previo](29-plan-evaluacion-flash35.md).

En la primera ejecución ambos usaron los parámetros existentes. El candidato falló las seis imágenes con HTTP 400: no admite `thinking_budget=0` en esa ruta. Las llamadas de texto y audio funcionaron. Se verificó una imagen sintética con `thinking_level=MINIMAL` y se decidió repetir la batería en otra copia aislada; el cambio de parámetro se decidió después de observar el fallo, por lo que la repetición es exploratoria. En la repetición, solo el candidato usó `MINIMAL`; la referencia conservó su configuración y el audio no cambió. La configuración de producción no se ha modificado.

## Resultados de la repetición adaptada

| Componente | Gemini 3.5 Flash | Gemini 3.8 Flash |
| --- | --- | --- |
| Router | 10/10; mediana 1,32 s | 8/10; mediana 9,75 s; dos errores técnicos |
| Validador | 16/16; mediana 1,01 s; sin falsas aceptaciones | 16/16; mediana 10,98 s; sin falsas aceptaciones |
| Imagen | 6/6 llamadas completadas; mediana 2,84 s | 6/6 llamadas completadas; mediana 5,10 s |
| Audio | 8/8 transcripciones con WER 0; mediana 1,64 s | 8/8 con WER 0; mediana 4,30 s |
| Tres consultas de reglas | 3 respuestas respaldadas; 7,85 / 9,68 / 11,01 s | 2 respaldadas y un error de validación; 109,45 / 25,73 / 164,55 s |
| Seguimiento entre dos cartas | Respuesta correcta y respaldada; 13,32 s | Solicitó aclaración por un error de proveedor; 28,53 s |

WER se calculó tras normalizar mayúsculas, acentos y puntuación; preservó la negación de los dos audios pertinentes en cada modelo. La revisión manual de las seis lecturas por modelo comprobó nombre, tipo, coste, estadísticas, habilidad y aspectos en los casos aplicables. En Vader, el candidato describió el icono de rareza como estrella, mientras la imagen muestra un símbolo azul; no afecta a los campos de reglas revisados, pero evidencia un detalle visual incorrecto y no debe ocultarse. La muestra no permite concluir que la lectura de cualquier carta sea correcta.

La referencia registró respuestas 504 y 429 del proveedor; una consulta respaldada requirió 164,55 s y registró varios de esos errores. Esos retrasos no demuestran peor razonamiento ni una velocidad intrínseca estable. En la única consulta completa de la repetición sin errores registrados en ninguno de los dos modelos (Lorcana), los tiempos fueron 9,68 frente a 25,73 s; una sola pareja no permite concluir que se cumpla de forma fiable el umbral previo de mejora del 15 %. En el seguimiento de la primera batería el candidato respondió correctamente y el modelo de referencia no pudo validar por errores de proveedor. En la repetición el candidato volvió a responder correctamente y la referencia pidió reformular tras un error 504.

## Decisión y despliegue

Tras revisar estos resultados, el autor autorizó expresamente la migración a `gemini-3.5-flash`, aun con las limitaciones señaladas. El código selecciona `thinking_level=MINIMAL` para este modelo y conserva `thinking_budget=0` para el anterior; texto, router, CRAG y lectura de imágenes usan la adaptación, mientras el audio conserva sus parámetros. El modelo TTS y los embeddings no cambian. Las 206 pruebas locales son de regresión, no 206 pruebas de precisión del modelo. La migración utiliza el flujo CI/CD existente, con los identificadores de modelo en Secrets Manager y la instancia detenida al terminar. La puesta en producción debe verificarse en el registro del flujo correspondiente.

[Modelo y modalidades según Google](https://docs.cloud.google.com/gemini/platform/models/gemini/3-5-flash). El registro estructurado, sin imágenes oficiales ni respuestas privadas de cartas, está en [primera ejecución](evidencias/comparacion-flash35-20261215T065617Z.json) y [repetición adaptada](evidencias/comparacion-flash35-adaptada-20261215T070709Z.json).

## Ejecución verificada

La revisión `d7455f3` superó la [CI de GitHub](https://github.com/Janunezmendoza1980/agente-tcg-entrega/actions/runs/49489943019) y se publicó mediante el [despliegue continuo](https://github.com/Janunezmendoza1980/agente-tcg-entrega/actions/runs/49490056922). La comprobación de salud terminó correctamente; una consulta dentro del contenedor confirmó Gemini 3.5 Flash para texto y multimodal, nivel `MINIMAL` y la investigación desactivada. La instancia se detuvo después y AWS confirmó el estado `stopped`. Esta comprobación no sustituye nuevas pruebas funcionales reales después de volver a encenderla.
