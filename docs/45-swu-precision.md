# Fase 9 · Precisión de las respuestas de Star Wars Unlimited

El asistente resuelve dudas de reglas y efectos. Las pruebas usan el inventario de 2.560 cartas, el reglamento 9.0, Vertex con Gemini 3.5 Flash y el entorno de la fase 8. Se conservan el acceso mediante Cognito y la base de Neon. La actualización se distribuye con el código. No requiere migración ni reimportación.

## 9.1 · Reserva independiente

Antes de editar el agente se congelaron 40 conversaciones nuevas de 44 turnos. Las 40 preguntas iniciales son distintas y no coinciden literalmente con las de los conjuntos anteriores. Las preguntas y sus criterios se guardan por separado fuera del repositorio. El [ejecutor](../scripts/reserva_swu_v2.py) solo lee entradas, fija la configuración, usa un hilo nuevo por caso y guarda trazas en Langfuse. Cada brazo termina sellando las 40 salidas en orden. Los criterios se usan después del cierre. Los casos de la fase 6 y las composiciones visuales ya conocidas sirven para regresión.

| Archivo privado | SHA-256 |
|---|---|
| Entradas v2 | `d1d371bb3756b9655b625385ad71d5de094fdbba1af8fc028ed99e3540e6bf04` |
| Criterios v2 | `4dc7950e5ba0ec1239e39951bff03b9c146fa750d7945f7165543e1dc9eb284f` |

## 9.2 y 9.3 · Lectura e identificación

[Visión](../vision_swu.py) extrae nombre, subtítulo, referencia, tipo, rasgos, símbolos y valores impresos. En mesa mantiene posición, controlador, daños, escudos, experiencia, mejoras y agotamiento por copia cuando se distinguen. Una observación ausente queda sin valor. Cada imagen admite hasta dos lecturas. Una carta individual con conflicto en resolución media puede releerse en alta. El grafo conserva las decisiones al reanudar una aclaración.

[La selección](../seleccion_swu.py) compara la lectura con las fichas del MCP. El código localiza candidatos. Se cotejan título bilingüe, subtítulo, rasgos, tipo, valores e iconos. Solo se ignora un supuesto subtítulo si la carta carece de él y el término es realmente un rasgo de la ficha. Las coincidencias parciales o ambiguas pasan al selector y las incompatibilidades se comunican. Una foto actual no crea referencias a turnos inexistentes.

### Dos caras y aspectos

[La proyección MCP](../caras_swu.py) entrega `caras.anverso` y, cuando procede, `caras.reverso`. Cada una incluye una lista de aspectos sin límite fijo ni eliminación de duplicados. Una lista vacía indica cero símbolos. Un valor nulo indica falta de comprobación. El diccionario histórico de aspectos cuenta los del anverso. Las fichas se siguen identificando por un único UUID. Las variantes estéticas no crean entradas de juego.

El [fichero de caras](../datos/caras_swu.json) contrasta las 180 referencias de líderes de Neon con la captura del [catálogo editorial](https://starwarsunlimited.com/cards) y los datos de la importación de la fase 7. Para JTL-009, LAW-011 y TS26-004 se contrastaron los reversos con las imágenes al faltar datos en los campos editoriales. SEC-018 conserva dos iconos de Astucia. En TWI-017, Canciller Palpatine tiene Astucia y Heroísmo y Darth Sidious tiene Astucia y Maldad. La traducción de esta ficha agrupa títulos e invierte las zonas de texto. La proyección identifica la frase de inicio para corregirlas sin modificar la fuente.

Se cotejaron 360 caras en la base existente. 359 tienen texto principal en su zona. La ausencia de un texto principal no invalida la cara. Despliegue y acción épica se conservan aparte. Al actualizar el inventario hay que verificar los nuevos líderes e incorporar sus dos listas al fichero. Una cara nueva sin verificar no hereda los símbolos de la opuesta.

## 9.4 a 9.8 · Decisión, validación y corrección

1. `decidir` conserva la ruta de banlist. Para SWU, `buscar_swu` y `elegir_swu` resuelven identidades, copias e historial. La orden explícita de ficha muestra datos directamente.
2. `reglas` permite resolver una condición literal con la carta. Si se necesita una regla general o hay interacción, CRAG recupera y evalúa fragmentos. Si faltan fragmentos, todavía se comprueba si el texto disponible basta para el efecto literal.
3. [El dictamen](../dictamen_swu.py) separa pregunta, fichas corregidas con notas, observaciones y fragmentos. Puede resolver, pedir un dato decisivo o indicar que falta respaldo reglamentario. Se genera una conclusión, seguida de fundamentos. El servidor traduce identificadores a páginas y rechaza referencias inventadas.
4. `validar_respuesta` contrasta identidad, cara, alcance, números, citas y coherencia. Ante un fallo de contenido, la respuesta vuelve al generador una sola vez con el motivo. Se usan las mismas evidencias y se valida de nuevo. Si falla, se retiene el borrador. El estado registra `respaldada`, `corregida`, `no_respaldada` o `error`. Las fichas directas y las aclaraciones del grafo pueden omitir este paso.

## 9.9 y 9.10 · Cálculos y fallos técnicos

Python comprueba las operaciones declaradas por el modelo con operandos enteros. Incluye vida restante, fuerza con experiencia, exceso de daño sin prevención, mínimos y máximos inclusivos y coste con modificadores y penalizaciones de dos recursos por símbolo ausente. La resta de multiconjuntos conserva los símbolos repetidos. Sigue siendo necesario validar que las premisas se aplican y que el modelo ha incluido el cálculo.

El enrutador admite un segundo intento tras un fallo transitorio como HTTP 504. La reconexión de lectura de CRAG en Neon sigue limitada a un reintento. Los mensajes de incidencia técnica se distinguen de una falta de evidencia. La suite [de regresión](../tests/test_swu_fase9.py) comprueba estos recorridos sin enviar datos a proveedores.

## 9.11 · Regresión visual

Se reutilizó el brazo con inventario de la [comparación anterior](43-swu-vision.md) y se comprobó la igualdad de las nueve imágenes por SHA-256. El primer ensayo de desarrollo detectó referencias falsas al historial. Se conservó aparte. La medición final cubre las siete cartas individuales y las dos composiciones con la misma versión que se evalúa en texto.

| Medida | Fase 8 | Fase 9 |
|---|---:|---:|
| Posiciones identificadas | 10/12 | 12/12 |
| Consultas resueltas según revisión de IA | 4/9 | 8/9 |
| Entrada y salida de visión | 12.582 / 778 | 18.128 / 1.994 |
| Entrada y salida generativas totales | 85.863 / 3.300 | 85.236 / 6.111 |
| Llamadas generativas | 53 | 49 |
| Tiempo total | 150,499 s | 150,236 s |
| Mediana | 17,860 s | 14,828 s |
| Generación en Langfuse | 0,1584945 USD | 0,182853 USD |

La precisión observada supera los objetivos del 95 % de identificación y el 85 % de respuestas visuales en esta muestra pequeña. El coste sube un 15,4 %. La composición de dos cartas se resolvió tras una corrección. La mesa de tres unidades se identificó bien, incluidos los daños 1, 2 y 3. La validación final retuvo la respuesta y se contabiliza como fallo. Quedan pendientes las fotografías de partidas físicas y una revisión humana independiente.

## 9.12 · Comparación de texto en Langfuse

Se ejecutó la versión anterior A y después la candidata B con las mismas entradas y tres procesos por brazo. Se contrastaron los tokens locales con las observaciones de las 80 conversaciones y las nueve pruebas de imagen de la candidata. Las 89 puntuaciones categóricas `swu_fase9_revision_ia` quedaron verificadas en Langfuse. Las trazas, las preguntas, los criterios, las imágenes y el formulario de revisión humana se conservan fuera del repositorio. El [registro agregado](evidencias/swu-fase9.json) incluye el cierre de cada serie y su clasificación por caso.

El criterio de conversación completa exige resolver los turnos previstos y respetar los límites del agente. Una pregunta ambigua puede requerir mostrar opciones y una pregunta sin información suficiente puede exigir una aclaración. Las seis pruebas de límites se cuentan aparte al medir rechazos de consultas contestables. Es una revisión de IA de salidas frente a una clave sintética. La separación de la clave protege la prueba frente a su uso por el agente. La autoría y la revisión no son independientes entre sí.

| Conversaciones completas | A · Fase 8 | B · Fase 9 |
|---|---:|---:|
| Reglas | 8/8 | 7/8 |
| Interacción | 8/16 | 14/16 |
| Mesa descrita en texto | 4/6 | 4/6 |
| Seguimiento | 3/4 | 3/4 |
| Límites | 6/6 | 6/6 |
| Total | 29/40 (72,5 %) | 34/40 (85 %) |

Nueve casos pasaron de fallo a respuesta completa. Cuatro siguieron el camino inverso. En la fase 9 no se observaron contradicciones entre la conclusión y la explicación publicadas. El objetivo era cero. Esta muestra no permite garantizar esa tasa en producción.

Los 34 casos contestables tuvieron diez abstenciones por falta de evidencia en A y cinco bloqueos de validación en B. Se incumple el objetivo de un rechazo como máximo. Se mide el rechazo final de una pregunta contestable. Para determinar si cada borrador rechazado era correcto habría que auditarlo por separado. Ambos brazos perdieron además una identidad al interpretar un número del título como segundo código de colección. Las cuatro conversaciones de seguimiento conservaron la ficha seleccionada. La última pregunta de una de ellas quedó sin resolver en cada brazo, por lo que tampoco se alcanzó el 100 % de seguimiento ni el 90 % global. Dos respuestas de B se publicaron tras la corrección única.

| Medida en 40 conversaciones y 44 turnos | A | B |
|---|---:|---:|
| Tokens de entrada generativa | 303.644 | 268.121 |
| Tokens de salida generativa | 11.722 | 15.430 |
| Llamadas generativas | 228 | 202 |
| Embeddings, llamadas y tokens | 104 y 4.175 | 68 y 2.562 |
| Tiempo acumulado | 686,672 s | 575,409 s |
| Duración media por conversación | 17,167 s | 14,385 s |
| Mediana | 17,602 s | 15,672 s |
| Generación total | 0,560964 USD | 0,5410515 USD |
| Generación media | 0,014024 USD | 0,013526 USD |

La media de tiempo baja un 16,2 % y la de coste un 3,5 %. Ambas cumplen los objetivos de 15 segundos y 0,020 USD por conversación de texto. Langfuse no aporta tarifa para embeddings. Estas cifras excluyen infraestructura y créditos. La comparación usa una ejecución por versión y caso, con posibles variaciones de carga y solapamiento con pruebas visuales. La reserva v2 queda como regresión tras este análisis. Las cifras de la [reserva v1](42-swu-reserva.md) corresponden a otras preguntas.

## 9.13 · Producción

| Control | Evidencia |
|---|---|
| Código publicado | [f77e8d6](https://github.com/Janunezmendoza1980/agente-tcg-entrega/commit/f77e8d6b17cb946457f6d5afa9fc68daab58e6ad) |
| Integración continua | [Pruebas 51126917852](https://github.com/Janunezmendoza1980/agente-tcg-entrega/actions/runs/51126917852). Pasaron 333 pruebas en 14,58 s en GitHub y 333 en local |
| Entrega continua | [Despliegue AWS 51127171087](https://github.com/Janunezmendoza1980/agente-tcg-entrega/actions/runs/51127171087). Construcción, publicación, reinicio y salud correctos |
| Huella visible en Ajustes y verificada por SSM | `756b254437a49c79` |
| Imagen activa y publicada en ECR | `sha256:9cc76aaa1337312b733859baa1065c43e4b3912bc0f39b22d0f37b55bd7cb8ef` |
| Configuración en ejecución | Gemini 3.5 Flash en texto y multimodal, Vertex activo, autenticación OIDC, investigación web desactivada |

Se abrió la [aplicación](https://d3q15r9f33zw25.cloudfront.net/) con una cuenta autorizada de Cognito. La consulta **Ficha SWU TWI-017** devolvió el anverso de Palpatine y el reverso de Sidious. Se comprobó visualmente la imagen del anverso en la captura privada. Sin repetir el código, se preguntó qué aspectos tenía cada cara y cuál permitía robar. La respuesta distinguió Astucia y Heroísmo de Astucia y Maldad. Identificó el robo en la cara de Palpatine si una unidad Heroísmo aliada había sido derrotada en esa fase. Se confirmó el cierre de sesión.

La referencia de recuperación es la [versión anterior verificada](44-swu-produccion.md) con huella `7ad1e55dc56b3535`. La revisión documental posterior conserva la imagen de aplicación. Quedan fuera del repositorio las credenciales, las capturas, los identificadores de trazas y la reserva privada.
