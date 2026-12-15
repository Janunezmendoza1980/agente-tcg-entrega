# LangGraph: nodos, estado y contexto de cartas

## Qué se transmite

El grafo intercambia un **estado compartido tipado** (`Estado`, en `grafo.py`), no una cadena única que cada nodo envía al siguiente. Cada nodo recibe el estado disponible y devuelve un diccionario con los campos que quiere actualizar. `mensajes` usa `operator.add`: se añaden los mensajes del turno; los demás campos se sustituyen. El checkpointer asocia el estado al `thread_id`, y la aplicación controla el acceso al hilo por propietario. En las pruebas de este documento se utiliza memoria en proceso. El estado puede contener texto y referencias a archivos, no bytes de imágenes ni audio.

| Grupo | Campos | Función |
|---|---|---|
| Memoria de conversación | `mensajes`, `juego_actual` | Historial de usuario y asistente y juego identificado. El mensaje de usuario puede incluir `imagenes_descritas`; el contenido histórico anterior conserva las descripciones dentro de `content`. |
| Investigación persistente | `interaction_id`, `investigacion_estado`, `investigaciones_lanzadas`, `quiere_voz` | Identificador y estado de Deep Research, límite por hilo y preferencia de voz. |
| Entrada de turno | `pregunta`, `rutas_imagenes`, `ruta_audio` | Mensaje y referencias a los adjuntos del turno actual. |
| Preparación multimodal | `textos_imagenes`, `texto_audio`, `consulta` | Descripciones de las imágenes actuales, transcripción y texto combinado para el router. |
| Decisión | `ruta`, `origen_router`, `args_herramienta`, `confirmado` | Camino elegido, origen de la clasificación, parámetros de banlist y consentimiento de investigación. |
| Contexto de cartas | `contexto_cartas`, `consulta_resuelta` | Descripciones de imágenes actuales o seleccionadas del historial y consulta usada para recuperar reglas. Los elementos de cartas contienen `id`, `origen` y `contenido`. |
| Resultado y control | `respuesta`, `fuentes`, `fragmentos_validacion`, `requiere_validacion`, `validacion_respuesta`, `advertencias_reglas`, `error`, `bloqueado_seguridad` | Respuesta, referencias de reglamento, evidencia temporal, resultado de validación, avisos y estado de seguridad o error. |
| Investigación y voz | `ruta_resultado`, `resumen_voz`, `ruta_audio_salida` | Referencia del informe, texto resumido y referencia del audio generado. |

`preparar` reinicia los campos de trabajo del turno, no el historial ni el juego o la investigación persistentes. Los campos de entrada se suministran de nuevo en cada invocación. En el cierre se añade un mensaje de usuario y uno del asistente. En un bloqueo de seguridad se sustituye la entrada del historial del grafo por un marcador; otras copias pueden existir en el historial web o las trazas.

## Nodos y transiciones

```mermaid
flowchart TD
  A[START] --> P[preparar] --> I[leer_imagen] --> AU[leer_audio]
  AU -->|error| C[cerrar]
  AU -->|sin error| D[decidir]
  D -->|directo| DIR[directo]
  D -->|aclarar| AC[aclarar]
  D -->|reglas| R[reglas: seleccionar contexto y CRAG]
  D -->|banlist| B[banlist MCP]
  D -->|investigar| CF[confirmar]
  D -->|estado| Q[consultar_investigacion]
  D -->|seguridad u otra ruta| C
  R --> V[validar_respuesta]
  CF -->|sí| II[iniciar_investigacion] --> Q
  CF -->|no| VO[voz]
  II -->|error| VO
  DIR --> VO
  AC --> VO
  B --> VO
  Q --> VO
  V --> VO
  VO --> C --> Z[END]
```

- **`preparar`, `leer_imagen`, `leer_audio`:** limpian datos temporales, comprueban la barrera básica y describen o transcriben los adjuntos actuales. Un error de entrada termina el turno sin pasar al router.
- **`decidir`:** combina la pregunta con los datos multimodales del turno, aplica la barrera de inyección y elige una ruta mediante reglas deterministas o un modelo; puede recuperar el estado de una investigación existente. El router ve hasta seis mensajes previos.
- **`directo`, `aclarar`, `banlist`:** contestan una consulta directa, piden aclaración o consultan la herramienta MCP, respectivamente.
- **`reglas`:** recupera las descripciones de imágenes anteriores de mensajes de usuario del mismo hilo, conserva compatibilidad con el formato antiguo y pide al modelo seleccionar identificadores relevantes y una consulta de búsqueda. Las imágenes actuales y las seleccionadas se pasan como datos separados a CRAG; una referencia ambigua o un fallo del selector provoca una petición de aclaración. Si no se necesitan imágenes, se mantiene la consulta original. CRAG recupera fragmentos, evalúa relevancia, puede reformular y genera la respuesta. Los identificadores seleccionados se cotejan con los candidatos originales; no se usa el contenido inventado por el selector como evidencia.
- **`validar_respuesta`:** solo valida cuando la ruta de reglas ha reunido evidencia. Distingue fragmentos de reglamento de descripciones de imágenes aportadas por el usuario; no considera las imágenes reglamentos ni fuentes oficiales. Ante rechazo o error sustituye la respuesta no verificada por un mensaje seguro. Las fuentes que se muestran al usuario siguen siendo las del reglamento.
- **`confirmar`, `iniciar_investigacion`, `consultar_investigacion`:** comprueban primero la disponibilidad de Deep Research; si está desactivado o no tiene clave, devuelven un mensaje informativo sin hacer la llamada. Con la función habilitada piden confirmación, lanzan la tarea y recuperan su estado o resultado. `/estado` permite consultar una investigación existente sin lanzar otra, siempre que la función esté disponible.
- **`voz`, `cerrar`:** generan opcionalmente resumen y audio y añaden el turno al historial. Los errores pueden saltarse la voz.

## Criterios y límites de la memoria visual

El selector trabaja con hasta 20 mensajes recientes y las últimas 12 descripciones válidas, con un límite de 8.000 caracteres por descripción histórica. Lee únicamente mensajes de usuario, no reutiliza como datos las conclusiones de respuestas anteriores y descarta descripciones que coincidan con el filtro básico de inyección. Las descripciones de formato histórico no tienen la misma garantía de procedencia estructurada que las guardadas tras el cambio. El texto OCR puede ser erróneo o incompleto; ni el selector ni el validador convierten la imagen en una fuente oficial. El sistema puede seguir equivocándose al elegir cartas o interpretar imágenes y debe pedir una nueva imagen si no puede identificar la versión.
