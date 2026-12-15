# Asistente conversacional para juegos de cartas

## Resumen ejecutivo

Este proyecto transforma la práctica 12 en un asistente capaz de responder preguntas sobre reglamentos y consultar una selección de restricciones de cartas. La solución combina un grafo de conversación, recuperación documental con CRAG, memoria persistente, una herramienta MCP y observabilidad. La aplicación está desplegada en AWS y dispone de integración y despliegue continuos.

El resultado es una demostración funcional, no un árbitro oficial ni una base exhaustiva de cartas. Cuando consulta un reglamento, el agente muestra las fuentes disponibles y valida la respuesta generada contra los fragmentos utilizados. Cuando consulta una banlist, distingue entre una restricción registrada y una carta para la que no tiene información. La información de legalidad está limitada a una selección parcial y debe contrastarse con el editor del juego.

La batería local más reciente finalizó con 199 pruebas aprobadas. En una comprobación con el grafo y servicios reales, una pregunta por cada uno de los seis reglamentos indexados obtuvo una respuesta principal coherente con la referencia anotada. La muestra era pequeña, ya se había utilizado durante el desarrollo y fijó el juego y la ruta para aislar el CRAG; por tanto, no permite estimar la precisión general del sistema. [E1](https://github.com/Janunezmendoza1980/agente-tcg-entrega/blob/main/docs/20-comprobacion-entrega.md)

**Repositorio:** [github.com/Janunezmendoza1980/agente-tcg-entrega](https://github.com/Janunezmendoza1980/agente-tcg-entrega)
**Demostración:** [Abrir el asistente](https://d3q15r9f33zw25.cloudfront.net/)
**Acceso:** la URL está protegida con Cognito; las credenciales se facilitan por separado.
**Autor:** Jose Antonio Núñez Mendoza. **Fecha del proyecto y las mediciones:** 14 de diciembre de 2026.

## 1. Objetivo y requisitos

El objetivo es construir una aplicación conversacional propia sobre un dominio reconocible y verificable: reglas y restricciones de juegos de cartas coleccionables. Una respuesta útil debe identificar el juego, recuperar evidencia pertinente y ofrecer al usuario una explicación que pueda contrastar. El proyecto parte de la práctica 12 y cubre el ejercicio básico y el reto avanzado de la sesión 20. [E2](https://github.com/Janunezmendoza1980/agente-tcg-entrega)

| Requisito | Solución y evidencia | Alcance comprobado |
| --- | --- | --- |
| Grafo conversacional | LangGraph coordina preparación, rutas, herramientas y respuesta. | Pruebas automatizadas y consultas reales. |
| Memoria persistente | PostgreSQL conserva checkpoints, historial y adjuntos por hilo y propietario. | Reinicio, recuperación y aislamiento con dos identidades. |
| RAG y umbral medido | pgvector recupera fragmentos; se evaluó un umbral de distancia. | El umbral 0,35 se midió, pero no se activó por sus falsos positivos exploratorios. |
| Herramienta MCP | Servidor MCP de banlist conectado a tablas de Neon. | Consultas de restricciones y casos no registrados. |
| Langfuse | Trazas por invocación y dataset de seis casos. | Experimento real: 6/6 rutas y 3/3 nombres de documento esperados. |
| Reto avanzado | Router mixto y validación posterior de la respuesta. | Pruebas simuladas y casos reales; sin garantía de exactitud general. |
| Tests, CI y despliegue | pytest, GitHub Actions y demo HTTPS en AWS. | 174 pruebas locales y ejecución remota de CI/CD. |

El enunciado solicita un repositorio público, una URL de demostración y un README con arquitectura, costes y apagado. El repositorio es público; por decisión de privacidad, la demostración exige una identidad autorizada y no tiene registro público. El acceso se entrega al evaluador por un canal privado. [E3](https://github.com/Janunezmendoza1980/agente-tcg-entrega/blob/main/README.md)

## 2. Contexto y alcance funcional

Una pregunta de reglas puede depender del juego, el formato, la versión del reglamento y los efectos de una carta. La aplicación intenta reducir respuestas sin fundamento consultando reglamentos indexados, pero no reemplaza el juicio de un árbitro ni garantiza que un documento siga siendo el más reciente. Su utilidad depende de la cobertura y calidad de los documentos cargados.

### Reglamentos disponibles

El inventario de Neon registró 2.909 fragmentos distribuidos en seis reglamentos. Una consulta por juego se probó posteriormente; esto demuestra el funcionamiento de esos ejemplos concretos, no el de todas las reglas de cada juego. [E4](https://github.com/Janunezmendoza1980/agente-tcg-entrega/blob/main/docs/02-inventario-reglamentos.md)

| Juego | Fragmentos indexados | Alcance observado en la comprobación |
| --- | --- | --- |
| Cyberpunk TCG | 132 | Oportunidades de mulligan. |
| Disney Lorcana | 307 | Mano inicial de Pack Rush. |
| Flesh and Blood | 542 | Posibilidad de fallar una búsqueda no verificable. |
| Magic: The Gathering | 1.521 | Modificador de mano de Vanguard. |
| One Piece Card Game | 104 | Cartas iniciales de vida. |
| Star Wars: Unlimited | 303 | Límite máximo de cartas en mano. |

Digimon dispone de entradas parciales de banlist, pero el PDF de reglamento de la práctica no quedó indexado porque no se extrajo texto útil. Riftbound aparece únicamente como referencia visual en la interfaz: su reglamento tampoco está indexado. Los reglamentos no se redistribuyen en el repositorio; quien reproduzca el proyecto debe obtener documentos que tenga derecho a utilizar.

## 3. Arquitectura de la solución

La aplicación presenta una interfaz Streamlit protegida por Cognito. Un grafo LangGraph recibe el turno y decide si responde directamente, consulta reglas, usa la herramienta MCP o sigue otra ruta disponible. Neon proporciona PostgreSQL para los datos y pgvector para la recuperación semántica. Vertex AI aporta los modelos y embeddings; Langfuse recoge las trazas cuando está habilitado.

```text
Navegador → CloudFront → EC2 / Streamlit → LangGraph
                            │             ├─ Neon / PostgreSQL
                            ├─ Cognito    ├─ Vertex AI
                            └─ Secrets    └─ Langfuse
```

**Figura 1.** Componentes principales y límites entre servicios. CloudFront termina HTTPS; la conexión hacia el origen utiliza HTTP dentro de la red privada de AWS. La autenticación de Vertex se realiza mediante identidad federada, sin una clave privada persistente de Google.

| Componente | Responsabilidad |
| --- | --- |
| Streamlit y Cognito | Interfaz, autenticación e identificación del propietario. |
| LangGraph | Estado del turno, selección de ruta, validación y respuesta. |
| CRAG y pgvector | Recuperación de fragmentos, evaluación de relevancia y búsquedas correctivas. |
| Servidor MCP | Consulta de solo lectura a las tablas de restricciones. |
| Neon / PostgreSQL | Corpus, banlist, checkpoints, historial y medios. |
| Vertex AI y Langfuse | Inferencia y embeddings; trazas y experimentos, respectivamente. |
| AWS | CloudFront, EC2, Cognito, Secrets Manager, ECR y Systems Manager. |

La interfaz presenta una cabecera compacta con una ilustración original y el nombre de la aplicación centrado, y una barra lateral con conversaciones identificadas mediante iconos discretos, ajustes y cierre de sesión. En el chat, etiquetas de texto distinguen las preguntas y respuestas; las conclusiones en negrita se resaltan en violeta y las explicaciones se mantienen claras en blanco. La presentación de conclusiones depende también del formato generado por el modelo; se comprobó una consulta real con respuesta validada. El diseño no utiliza cartas ni personajes oficiales y su ambientación no amplía por sí sola la cobertura funcional.

## 4. Recorrido de una consulta

### 4.1 Entrada y decisión de ruta

La aplicación acepta texto y, cuando se utilizan, imágenes o audio. Tras preparar el turno, el router intenta reconocer primero patrones inequívocos mediante reglas. Si no encuentra uno, solicita al modelo una clasificación estructurada. Una salida no válida o un fallo de clasificación puede llevar al agente a pedir una aclaración. Las reglas no pretenden cubrir todas las formulaciones posibles. [E5](https://github.com/Janunezmendoza1980/agente-tcg-entrega/blob/main/docs/08-router-mixto.md)

### 4.2 Reglamentos: recuperación y validación

Para una consulta de reglas, el sistema genera un embedding de la pregunta y busca fragmentos cercanos en pgvector, con filtro de juego cuando corresponde. El CRAG evalúa la relevancia de los candidatos y puede reformular la consulta y recuperar más evidencia si considera insuficiente el primer conjunto. La respuesta se redacta con los fragmentos seleccionados y sus referencias.

Después interviene un nodo de validación. Si considera que la respuesta está respaldada, se conserva. Si detecta afirmaciones o citas no respaldadas, o si no puede completar la comprobación, el usuario recibe un mensaje explícito en lugar de la respuesta no verificada. Un fallo técnico del proveedor se distingue de una respuesta no respaldada. El validador admite un reintento limitado para errores transitorios; no constituye una garantía matemática de verdad porque también usa un modelo de lenguaje. [E6](https://github.com/Janunezmendoza1980/agente-tcg-entrega/blob/main/docs/06-validacion-respuestas.md)

### 4.3 Restricciones: herramienta MCP

La ruta de banlist llama a un servidor que expone herramientas mediante MCP y consulta las tablas de Neon. En la configuración de la demo se usa el transporte local por procesos estándar; el cliente también admite HTTP si se configura por separado. El resultado identifica el juego, la carta o el formato cuando están disponibles, junto con estado, fuente y fecha de consulta. Si falta un dato o una carta no está en la selección, no se infiere que sea legal.

La selección contiene entradas para Magic, Digimon, One Piece y Star Wars: Unlimited. No es exhaustiva, no actualiza automáticamente las listas oficiales y no modela prohibiciones por parejas. La fecha de consulta describe cuándo se revisó la fuente, no garantiza que siga vigente. [E7](https://github.com/Janunezmendoza1980/agente-tcg-entrega/blob/main/docs/15-ampliacion-banlist.md)

### 4.4 LangGraph: nodos y estado compartido

El agente está construido como un grafo de estado: cada nodo recibe el estado disponible y devuelve las claves que desea actualizar. No se transmite una única cadena entre pasos. El campo `mensajes` añade los mensajes de cada turno; los demás se sustituyen. El checkpointer mantiene el estado por `thread_id`, mientras la aplicación controla el acceso por propietario. El historial puede contener referencias a adjuntos y descripciones, pero no bytes ni base64 de imágenes o audio. [Detalle del grafo y diagrama](https://github.com/Janunezmendoza1980/agente-tcg-entrega/blob/main/docs/25-langgraph-estado-y-contexto.md)

| Etapa | Nodos | Función y bifurcación |
|---|---|---|
| Entrada | `preparar`, `leer_imagen`, `leer_audio` | Reinician datos temporales, describen adjuntos y detienen el turno si hay error. |
| Decisión | `decidir` | Combina la entrada y elige respuesta directa, reglas, banlist, investigación, estado o aclaración; aplica la barrera básica de seguridad. |
| Respuesta | `directo`, `aclarar`, `reglas`, `banlist` | Responden, piden aclaración, consultan CRAG o usan la herramienta MCP. |
| Comprobación | `validar_respuesta` | Contrasta las afirmaciones con las evidencias disponibles antes de mostrar la respuesta de reglas. |
| Investigación | `confirmar`, `iniciar_investigacion`, `consultar_investigacion` | Solicitan permiso, lanzan Deep Research y consultan su estado o resultado. |
| Salida | `voz`, `cerrar` | Opcionalmente generan audio y añaden el turno al historial. |

Los campos de entrada incluyen `pregunta`, `rutas_imagenes` y `ruta_audio`; los nodos multimodales producen `textos_imagenes` y `texto_audio`. `consulta`, `ruta`, `origen_router` y `args_herramienta` transportan la decisión; `mensajes` y `juego_actual` conservan el contexto. La ruta de reglas utiliza `contexto_cartas` y `consulta_resuelta`, y produce `respuesta`, `fuentes`, `fragmentos_validacion`, `requiere_validacion`, `validacion_respuesta` y `advertencias_reglas`. Los campos `interaction_id`, `investigacion_estado`, `investigaciones_lanzadas`, `confirmado` y `ruta_resultado` controlan la investigación; `quiere_voz`, `resumen_voz`, `ruta_audio_salida`, `error` y `bloqueado_seguridad` registran preferencias, salida y control. El documento técnico describe su ciclo de vida.

Para una pregunta que retoma imágenes anteriores, el nodo `reglas` recupera únicamente descripciones de mensajes de usuario del mismo hilo, pide seleccionar las relevantes y prepara una búsqueda de mecánicas. Las descripciones seleccionadas se entregan por separado de los reglamentos al generador y al validador. Si no puede resolver una referencia, solicita una aclaración. Las transcripciones de imágenes pueden contener errores y no son fuentes oficiales; el selector y el validador tampoco garantizan una interpretación perfecta.

La prueba aislada del caso que motivó el cambio seleccionó las dos cartas pertinentes, recuperó reglas y obtuvo una respuesta validada. Para completarla se fijó la ruta de reglas debido a errores 504 del proveedor; el selector, CRAG y el validador sí utilizaron servicios reales. La batería simulada cubre también ambigüedad, cambio de tema, fallo del selector y aislamiento de hilos. La [CI](https://github.com/Janunezmendoza1980/agente-tcg-entrega/actions/runs/49417245668) y el [despliegue en AWS](https://github.com/Janunezmendoza1980/agente-tcg-entrega/actions/runs/49417367897) finalizaron correctamente. Esta muestra es limitada y no demuestra disponibilidad continua de Vertex. [Evaluación del contexto](https://github.com/Janunezmendoza1980/agente-tcg-entrega/blob/main/docs/26-evaluacion-contexto-cartas.md)

## 5. Persistencia, aislamiento y privacidad

El checkpointer de LangGraph conserva el estado asociado a un hilo de conversación en PostgreSQL. El catálogo web guarda los mensajes y asigna cada conversación a una identidad derivada del emisor y del sujeto OIDC. Las operaciones de lectura, escritura y borrado verifican ese propietario antes de acceder al historial y a la memoria.

Las imágenes y los audios de entrada y salida se guardan como bytes en PostgreSQL; el historial conserva referencias a esos archivos. En la web, la lectura de un adjunto comprueba la pertenencia de la conversación y envía los bytes a la sesión autorizada. Algunos pasos de procesamiento utilizan archivos locales temporales; guardar los medios en base de datos no implica que no existan copias temporales. [E8](https://github.com/Janunezmendoza1980/agente-tcg-entrega/blob/main/docs/12-archivos-en-base-de-datos.md)

El aislamiento se probó con la cuenta original y una cuenta Cognito temporal en sesiones distintas. Cada identidad vio su propio historial y no pudo abrir por URL la conversación ajena. Sobre conversaciones sintéticas se bloquearon en ambos sentidos la lectura, la escritura, el borrado y el acceso a imagen y audio ajenos. El control de reproducción se probó con audio silencioso; no se evaluó la calidad acústica. Los datos y la cuenta temporales se retiraron. La comprobación no equivale a una auditoría de seguridad completa. [E9](https://github.com/Janunezmendoza1980/agente-tcg-entrega/blob/main/docs/16-acceso-privacidad-borrado.md)

Al borrar una conversación web en PostgreSQL se eliminan de forma transaccional el historial, los adjuntos y el estado del grafo asociado. Esto no borra automáticamente las trazas en Langfuse, las copias de seguridad de Neon ni los datos retenidos por otros proveedores. El acceso de demostración es individual: compartir una cuenta implica compartir su historial.

### 5.1 Protección básica frente a inyección de instrucciones

La ruta directa llegó a parafrasear sus instrucciones internas cuando se le pidió el «system prompt». Se ha añadido una barrera que detecta patrones explícitos antes de llamar al router y vuelve a comprobar las descripciones de imagen y transcripciones de audio. Los intentos detectados reciben una respuesta fija y no se reutilizan como instrucciones en el historial de mensajes del grafo. CRAG descarta fragmentos sospechosos antes de evaluarlos; las instrucciones de sistema de las rutas y de los modelos multimodales indican que el contenido externo es un dato y no debe obedecerse. [Medidas y pruebas](https://github.com/Janunezmendoza1980/agente-tcg-entrega/blob/main/docs/24-seguridad-prompt-injection.md)

Se pasaron 189 pruebas locales y siete comprobaciones aisladas con Vertex y contenido sintético: cuatro ataques fueron bloqueados y tres entradas normales se procesaron. Las expresiones no cubren todos los ataques y pueden producir falsos positivos; los mensajes o adjuntos pueden seguir conservándose en el historial web, el estado o las trazas. Los prompts de esta aplicación son públicos en el repositorio y no se usan como protección de credenciales.

La corrección se integró en el commit 7c2eb89; la [CI](https://github.com/Janunezmendoza1980/agente-tcg-entrega/actions/runs/49371512884) y el [despliegue en AWS](https://github.com/Janunezmendoza1980/agente-tcg-entrega/actions/runs/49371749091) terminaron correctamente. Una prueba sintética dentro del contenedor desplegado confirmó el bloqueo de la consulta de la captura sin usar conversaciones reales.

## 6. Evaluación y resultados

### 6.1 Dataset de Langfuse

El dataset inicial reúne seis casos de reglas, banlist y ambigüedad. La evaluación automática registró 6/6 coincidencias de ruta y, para los tres casos de reglamento, 3/3 coincidencias del nombre de documento esperado. Una coincidencia de nombre no demuestra que la página citada o todas las afirmaciones sean correctas. Las preguntas no forman un conjunto independiente y los resultados no representan una tasa de precisión general. [E10](https://github.com/Janunezmendoza1980/agente-tcg-entrega/blob/main/docs/10-dataset-langfuse.md)

### 6.2 Una consulta por reglamento

Se ejecutaron seis preguntas con recuperación y Vertex reales. Para centrarse en la ruta de reglas se fijaron el juego y la ruta, de modo que esta comprobación no evaluó el router. Las respuestas principales coincidieron con las referencias anotadas y el validador las marcó como respaldadas. [E1](https://github.com/Janunezmendoza1980/agente-tcg-entrega/blob/main/docs/20-comprobacion-entrega.md)

| Juego | Pregunta resumida | Resultado principal | Tiempo |
| --- | --- | --- | --- |
| Cyberpunk TCG | Oportunidades de mulligan | Una oportunidad. | 67,1 s |
| Disney Lorcana | Mano inicial en Pack Rush | Cinco cartas. | 120,3 s |
| Flesh and Blood | Fallar una búsqueda no verificable | Posible bajo las condiciones indicadas. | 75,3 s |
| Magic: The Gathering | Modificador de mano Vanguard | Afecta a mano inicial y máxima. | 33,2 s |
| One Piece | Cartas iniciales de vida | Tantas como el valor de vida del líder. | 81,6 s |
| Star Wars: Unlimited | Máximo de cartas en mano | No hay límite máximo. | 88,0 s |

Durante estas ejecuciones hubo errores 504 transitorios de Vertex y una búsqueda adicional quedó incompleta; en ese caso la respuesta incorporó un aviso. Los tiempos son de una ejecución por caso, no percentiles ni una medición de disponibilidad. La evidencia completa, incluidas las fuentes devueltas, está en el JSON del repositorio. [E11](https://github.com/Janunezmendoza1980/agente-tcg-entrega/blob/main/docs/evidencias/comprobacion-juegos-entrega.json)

### 6.3 Recuperación y umbral

En una primera muestra de 18 preguntas se recuperó el fragmento exacto anotado entre los cinco primeros en 8/12 casos con referencia y entre los diez primeros en 10/12. Las otras seis preguntas eran ajenas al corpus. La coincidencia exacta con un fragmento anotado es una señal limitada: otro fragmento podría contener una respuesta válida. [E12](https://github.com/Janunezmendoza1980/agente-tcg-entrega/blob/main/docs/07-evaluacion-recuperacion.md)

Se exploró una distancia coseno máxima de 0,35. En una segunda muestra, cuatro de seis preguntas sobre cartas ficticias tuvieron algún candidato dentro de ese umbral. Como la cercanía no garantiza que el fragmento responda la pregunta, el umbral no se activó en el producto. La decisión prioriza no presentar una calibración insuficiente como si fuera fiable. [E13](https://github.com/Janunezmendoza1980/agente-tcg-entrega/blob/main/docs/13-evaluacion-ampliada.md)

### 6.4 Validador y fallo 504

En una prueba sintética con fragmentos reales, el validador aceptó seis respuestas respaldadas y rechazó seis contradictorias. Otra prueba derivada introdujo citas inexistentes o afirmaciones adicionales no respaldadas y rechazó los doce casos. Las formulaciones eran sencillas y compartían fragmentos con casos anteriores: son comprobaciones dirigidas, no una estimación de la tasa de error. [E13](https://github.com/Janunezmendoza1980/agente-tcg-entrega/blob/main/docs/13-evaluacion-ampliada.md)

Una traza real reveló que Vertex devolvió un 504 durante la validación de una respuesta. El mensaje anterior podía confundirse con un rechazo por falta de evidencia. Se diferenciaron ambos estados y se añadió un reintento limitado para fallos transitorios. En una comprobación posterior desde AWS, el primer intento recibió un 504 y el segundo devolvió una validación favorable. El cambio reduce el efecto de algunos fallos temporales, pero puede aumentar la espera y no garantiza disponibilidad. [E19](https://github.com/Janunezmendoza1980/agente-tcg-entrega/blob/main/docs/14-latencia-reintentos.md)

### 6.5 Pruebas automatizadas

La batería local más reciente pasó con 199 pruebas. Incluye navegación de Streamlit, persistencia, aislamiento, adjuntos, router, MCP, validación, reintentos y preparación del corpus. La CI ejecuta la batería en Linux con servicios simulados y sin exportar conversaciones de prueba a Langfuse. Estas pruebas detectan regresiones concretas; no garantizan la disponibilidad de los proveedores ni la corrección de toda respuesta generada. [E14](https://github.com/Janunezmendoza1980/agente-tcg-entrega/actions/runs/49356565026)

### 6.6 Comparación experimental de modelos multimodales

Se contrastó el modelo desplegado `gemini-3.8-flash` con `gemini-3.5-flash-lite` usando 86 mediciones secuenciales y un criterio fijado antes de ejecutar: mejorar al menos un 15 % la mediana del recorrido completo sin introducir fallos técnicos, falsas aceptaciones ni pérdidas en datos críticos. La muestra contiene router, validador, imágenes, audio y tres consultas completas por modelo. Los resultados detallados, los tokens disponibles y las limitaciones se recogen en el [informe de evaluación](https://github.com/Janunezmendoza1980/agente-tcg-entrega/blob/main/docs/23-resultados-comparacion-modelos.md).

| Modalidad | 3.8 Flash: mediana | 3.5 Flash-Lite: mediana | Resultado de calidad |
|---|---:|---:|---|
| Router (10 por modelo) | 6,98 s | 0,87 s | Ambos 10/10 rutas y juegos esperados. |
| Validador (16 por modelo) | 4,59 s | 1,45 s | Ambos 16/16; ninguna falsa aceptación ni falso rechazo en estos casos. |
| Imagen (6 por modelo) | 9,80 s | 4,01 s | El candidato confundió aspectos en 2 lecturas y cometió errores adicionales de rareza o identificación. |
| Audio (8 por modelo) | 3,54 s | 1,60 s | Transcripciones exactas normalizadas: 8/8 frente a 6/8. |
| Agente completo (3 por modelo) | 33,04 s | 18,78 s | Consultas de Magic, Lorcana y One Piece; ver evidencia por caso. |

Las dos versiones del validador acertaron las 16 etiquetas ensayadas. En cambio, Flash-Lite atribuyó a la Fuerza un símbolo de Villainy que condiciona la habilidad de Darth Vader y confundió aspectos en otra lectura. También transformó «Star Wars Unlimited» en «Star Wars: Galaxy of Heroes» en una transcripción. Ambos modelos conservaron la negación del caso correspondiente. Se observó un 504 en una lectura del modelo actual, recuperado por su reintento; la instrumentación original no permite contar todos los reintentos.

**Decisión:** conservar `gemini-3.8-flash`. El candidato reduce tiempos en esta muestra, pero presenta errores en datos decisivos para el agente. No se hizo un despliegue por cambio de modelo. Los audios son sintéticos y los casos son pocos y reutilizados, por lo que la comparación no permite generalizar a todas las cartas, voces o cargas. El experimento de Langfuse ([registro](https://cloud.langfuse.com/project/cmv6g3qpk01u9ad0edjyqt9y6/experiments/results?baseline=bfbf6e62dd8df59a)) contiene las mediciones ya ejecutadas: cargarlo no vuelve a invocar los modelos ni mide otra vez su latencia.

La [CI manual](https://github.com/Janunezmendoza1980/agente-tcg-entrega/actions/runs/49367410109) pasó sobre el commit `0ce285d` con la evaluación y sus recursos. La ejecución manual no activa el despliegue; una actualización posterior únicamente incorpora esta referencia.

### 6.7 Evaluación de Gemini 4 Hydrogen

Se evaluó `gemini-4-hydrogen` con razonamiento `MEDIUM` frente al modelo desplegado `gemini-3.8-flash`, en 88 mediciones aisladas con orden alternado. El router acertó 10/10 frente a 9/10 y su mediana fue 2,18 s frente a 8,42 s. Ambos validadores acertaron 16/16 y ambos modelos transcribieron correctamente los ocho audios sintéticos tras normalización. En seis imágenes por modelo, Hydrogen tardó una mediana de 10,29 s frente a 4,98 s y, en una lectura, describió los colores de aspectos sin identificarlos por nombre.

En tres consultas completas, el modelo actual obtuvo tres respuestas respaldadas; Hydrogen no completó dos por 504 y tardó 148,02 s en la tercera, frente a 27,83 s para la referencia. En el seguimiento de dos cartas, ambos respondieron y validaron: 195,67 s para Hydrogen y 48,76 s para el actual. Una prueba de audio previa a la batería confundió el nombre de una carta; las dos repeticiones de ese caso sí fueron correctas. Estos resultados son una muestra pequeña y reflejan también fallos y reintentos del proveedor. [Informe y metodología](https://github.com/Janunezmendoza1980/agente-tcg-entrega/blob/main/docs/28-resultados-hydrogen.md)

**Decisión:** conservar el modelo actual. No se modificó ni se desplegó la aplicación. La instancia EC2 se detuvo a solicitud del autor para reducir el consumo; el disco y otros recursos conservados pueden seguir generando costes.

## 7. Despliegue, CI/CD y operación

### 7.1 Arquitectura desplegada

CloudFront ofrece la URL HTTPS y se conecta mediante un origen VPC a una instancia EC2 en `eu-north-1`. El puerto de aplicación acepta tráfico del grupo de seguridad administrado de CloudFront y no se abrió SSH público. Cognito gestiona las identidades; Secrets Manager proporciona la configuración sensible al arrancar. La imagen se almacena en ECR. El acceso a Neon se separa entre un rol de lectura del corpus y otro de memoria.

La instancia utiliza una identidad federada para invocar Vertex AI sin guardar una clave privada de Google en el contenedor. Esta separación disminuye la necesidad de credenciales de larga duración, pero no elimina los riesgos de permisos excesivos o configuración incorrecta. [E15](https://github.com/Janunezmendoza1980/agente-tcg-entrega/blob/main/docs/18-despliegue-costes.md)

### 7.2 Del cambio al despliegue

Cada push y pull request ejecuta la CI. Tras un push a `main` que supera las pruebas, el flujo de despliegue usa OIDC para obtener credenciales temporales de AWS, comprueba el SHA, construye y publica una imagen identificada por commit y actualiza la instancia mediante Systems Manager. La confianza IAM restringe el repositorio y la rama. El usuario autorizó expresamente el permiso de ejecución mediante SSM, que es sensible porque permite ejecutar comandos en el servidor. [E16](https://github.com/Janunezmendoza1980/agente-tcg-entrega/blob/main/docs/19-ci-cd.md)

El flujo comprueba la salud local y pública e intenta restaurar la configuración anterior si falla la actualización o la salud local. No garantiza una reversión si la instancia queda inaccesible o si solo falla la comprobación pública. Revertir la imagen tampoco deshace migraciones de base de datos. El último despliegue documentado del rediseño concluyó correctamente. [E17](https://github.com/Janunezmendoza1980/agente-tcg-entrega/actions/runs/49356755470)

### 7.3 Costes y apagado

El saldo de créditos de AWS no pudo verificarse porque una política de organización denegó la consulta. No se puede afirmar que el coste final sea cero. Como referencia histórica obtenida durante el proyecto, una instancia Linux t3.small en la región elegida figuraba a 0,0216 USD por hora de cómputo, equivalente a 0,5184 USD por 24 horas; no incluye almacenamiento, red ni otros servicios y no debe interpretarse como precio actual o factura. Vertex AI, Neon y Langfuse tienen condiciones y facturación propias.

Con AWS CLI autenticado, `python despliegue/control_demo.py estado` consulta la instancia; las acciones `detener` y `arrancar` controlan la instancia de la pila tras comprobar su etiqueta. Detenerla reduce el coste de cómputo, pero no elimina EBS, CloudFront, Cognito, ECR, Secrets Manager ni recursos de Google o Neon. La retirada completa requiere revisar los recursos y decidir qué datos conservar. [E15](https://github.com/Janunezmendoza1980/agente-tcg-entrega/blob/main/docs/18-despliegue-costes.md)

## 8. Reproducción de la práctica

La reproducción requiere Python 3.11, una base PostgreSQL con pgvector, credenciales propias y documentos obtenidos de sus titulares. El README proporciona los comandos de instalación y arranque; la guía del corpus explica cómo inicializar las tablas, extraer texto de un PDF y cargar sus fragmentos con embeddings. La ingesta se verificó con un PDF ficticio, una llamada real de embeddings y un esquema temporal de Neon que después se eliminó. [E18](https://github.com/Janunezmendoza1980/agente-tcg-entrega/blob/main/docs/21-reproducir-corpus.md)

1. Crear un entorno virtual e instalar `requirements-verificados.txt`.
2. Copiar `.env.example` a `.env` y configurar base de datos, modelo y, si se desea, Langfuse con credenciales propias.
3. Inicializar el corpus y la banlist; preparar y cargar los PDF autorizados siguiendo la guía del repositorio.
4. Ejecutar las pruebas con `python -m pytest -q` y arrancar la interfaz con `streamlit run app.py`.
5. En una instalación local, mantener la interfaz en `127.0.0.1`; el modo local no autentica y no debe exponerse directamente a Internet.

Los reglamentos, fragmentos y credenciales de la demostración no se distribuyen en el repositorio. Una nueva extracción puede diferir en fragmentación, versión de documento o modelo, y por tanto producir resultados distintos.

## 9. Limitaciones y conclusiones

El proyecto reúne todos los componentes principales solicitados: grafo, memoria persistente, RAG/CRAG, herramienta MCP, observabilidad, tests y despliegue. El reto avanzado se aborda con validación posterior, router mixto y dataset en Langfuse. La demo y el código están disponibles, con acceso autenticado para el evaluador.

Sus principales límites son la cobertura parcial de la banlist, la ausencia de reglamentos indexados para Digimon y Riftbound, las muestras pequeñas y no independientes, la latencia variable y los errores 504 del proveedor. El umbral exploratorio no se aplica; la evaluación semántica no garantiza exactitud. La política de retención externa y la retirada definitiva de recursos requieren una decisión específica cuando termine el uso de la demo.

Como trabajo posterior se propone ampliar el corpus y la banlist con fuentes verificadas, construir un conjunto de evaluación independiente con varias referencias válidas por pregunta, revisar la recuperación y el validador frente a errores sutiles y medir carga, costes y retención. Estas líneas son mejoras futuras y no se presentan como realizadas.

## 10. Fuentes y evidencias

- [Enunciado de la sesión 20](https://s3.us-east-1.amazonaws.com/staticcontent.thepowermba/TECH+SCHOOL/IA+Engineer/AI+Engineer+Directo/AI+Engineer_S20_Proyectofinal_Agente_conversacional.pdf), ejercicio básico y reto avanzado, páginas 92 y 93.
- [Repositorio público y README del proyecto](https://github.com/Janunezmendoza1980/agente-tcg-entrega), código, instrucciones y documentación.
- [Comprobación de los seis juegos](https://github.com/Janunezmendoza1980/agente-tcg-entrega/blob/main/docs/20-comprobacion-entrega.md) y [resultados individuales](https://github.com/Janunezmendoza1980/agente-tcg-entrega/blob/main/docs/evidencias/comprobacion-juegos-entrega.json).
- [Evaluación de recuperación y umbral](https://github.com/Janunezmendoza1980/agente-tcg-entrega/blob/main/docs/13-evaluacion-ampliada.md) y [dataset Langfuse](https://github.com/Janunezmendoza1980/agente-tcg-entrega/blob/main/docs/10-dataset-langfuse.md).
- [Aislamiento y privacidad](https://github.com/Janunezmendoza1980/agente-tcg-entrega/blob/main/docs/16-acceso-privacidad-borrado.md), [despliegue y costes](https://github.com/Janunezmendoza1980/agente-tcg-entrega/blob/main/docs/18-despliegue-costes.md) y [CI/CD](https://github.com/Janunezmendoza1980/agente-tcg-entrega/blob/main/docs/19-ci-cd.md).
- [Documentación de persistencia de LangGraph](https://langchain-ai.github.io/langgraph/concepts/persistence/), [introducción a MCP](https://modelcontextprotocol.io/docs/getting-started/intro) y [datasets de Langfuse](https://langfuse.com/docs/evaluation/experiments/datasets).
