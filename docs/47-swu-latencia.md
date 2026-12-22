# Fase 10 · Latencia y precisión de Star Wars Unlimited

En la reserva nueva, la respuesta completa tardó de media **8,31 s frente a 12,38 s**. Las 24 conversaciones mejoraron en tiempo y conservaron el resultado esperado según revisión de IA. La muestra es pequeña. El resultado mide estos casos y deja abierta la precisión en conversaciones futuras.

## 10.1 a 10.7 · Cambios que llegan a la aplicación

| Área | Qué cambia | Cómo se protege la respuesta |
|---|---|---|
| 10.1 · Enrutamiento | Python reconoce consultas simples de ficha con código, referencias inequívocas a una sola carta previa y restricciones con juego y formato explícitos. | El MCP sigue comprobando título y código. Las interacciones y los casos ambiguos mantienen el recorrido de consulta o selección. |
| 10.2 · CRAG | En SWU el evaluador indica si los fragmentos relevantes cubren la situación completa. Se puede resolver con menos fragmentos si la evidencia basta. | Solo se acepta un booleano verdadero con índices válidos y evidencias. Si faltan reglas o falla la propuesta inicial, se conserva la búsqueda correctiva. El dictamen pasa por validación independiente y admite una sola corrección, seguida de otra validación. |
| 10.3 · Reutilización | Se mantiene una sesión MCP local por proceso, con peticiones serializadas. Se puede desactivar con `MCP_REUTILIZAR=0`. La conexión HTTP remota conserva su comportamiento. | Las cachés de lectura devuelven copias. Solo se reutilizan fichas por código exacto, día, idioma y detalle (5 min), listas completas públicas (30 s) y juegos (5 min por defecto, configurable). |
| 10.3 · Privacidad | Para 14 consultas públicas fijas se pueden reutilizar vectores (24 h) y resultados de búsqueda (5 min). | Los demás vectores pertenecen al turno y se liberan incluso tras un error. Se excluyen del almacenamiento compartido respuestas, conversaciones, fotos y consultas privadas. |
| 10.4 · Concurrencia | Las listas de juegos del reglamento y de MCP se consultan en paralelo. | Se respeta el orden cuando la consulta necesita la identidad o la cara de una carta. Se descartó lanzar búsquedas especulativas que podrían usar otra identidad. |
| 10.5 · Esperas | En Vertex se acota el primer intento del router a 8 s, evaluación SWU y reformulación a 10 s, generación y corrección SWU a 20 s y validación SWU a 15 s. | El reintento por fallo transitorio conserva el plazo general configurado (30 s por defecto). Estos tiempos se aplican por llamada. |
| 10.6 · Contexto | El dictamen elimina metadatos de transporte y datos de cara redundantes en fichas simples. | Se conservan las reglas, el texto vigente, las notas, ambas caras de los líderes y los aspectos repetidos sin límite fijo. |
| 10.7 · Interfaz | El chat informa de la etapa real del grafo y mantiene el seguimiento al elegir carta. | Streamlit recibe nombres de etapas en una cola por invocación. La respuesta se muestra al terminar la comprobación. |

Se mantuvieron Gemini 3.5 Flash en Vertex, Gemini Embedding 001, el reglamento 9.0, las 2.560 cartas, Cognito y la infraestructura existente. Se descartaron el recorte indiscriminado de fragmentos, compartir respuestas entre usuarios y omitir la validación para cumplir el objetivo de tiempo.

## 10.8 · Diseño de la comparación

- **Regresión conocida.** Las 40 conversaciones de la reserva v2 suman 44 turnos. La serie C es la última tanda completa de [la revisión anterior](46-swu-seleccion.md), previa a la corrección puntual de dos aclaraciones. F10 aplica las optimizaciones. Esta comparación incluye la corrección previa.
- **Reserva nueva v3.** Se congelaron 24 conversaciones y 28 turnos, con criterios externos al ejecutor. A usa el código desplegado al inicio (`55e4086dd1969028`) y B la candidata (`212ed876abc7612a`). Se cerraron ambas series antes de evaluar las respuestas. Se comprobaron los sellos SHA-256. Los casos incluyen reglas, interacciones, cuatro seguimientos, selección ante ambigüedad y ausencia de carta. Después de abrirla, esta reserva pasa a ser material de regresión.
- **Prueba visual conocida.** Se cotejaron las huellas de siete imágenes digitales de cartas y dos composiciones. Se verificaron 12 posiciones, incluidas dos copias con daños distintos. Se mantienen pendientes las fotografías físicas y la revisión humana.

El [ejecutor](../scripts/reserva_swu_v2.py) reconoce las dos huellas de entrada. El comando para una serie nueva es `python scripts/reserva_swu_v2.py ENTRADAS DESTINO_PRIVADO --ejecutar`. Requiere el conjunto privado y acceso a los servicios. Se usan tres procesos, hilos de conversación aislados y memoria de evaluación en proceso. Se mide el tiempo del grafo para la conversación completa, incluidos reintentos. El navegador, Cognito y la escritura del historial web quedan fuera. Las series se ejecutaron en momentos diferentes. La carga, la red y los arranques en frío influyen en las diferencias.

## 10.9 · Resultados

| Conjunto | Completas antes → después | Media | Mediana | Percentil 95 | Más rápidas |
|---|---:|---:|---:|---:|---:|
| Regresión | 39/40 → 39/40 | 18,548 → 9,739 s | 16,079 → 9,742 s | 45,657 → 13,968 s | 38/40 |
| Reserva v3 | 24/24 → 24/24 | 12,384 → 8,313 s | 13,226 → 8,078 s | 16,968 → 12,844 s | 24/24 |
| Visual | 9/9 → 9/9 | 25,655 → 11,408 s | 21,172 → 10,859 s | 49,641 → 14,328 s | 9/9 |

Se cumple la media de texto inferior a 10 s y la mediana visual inferior a 15 s. La mediana de texto aún supera el objetivo de 8 s. El percentil 95 se calcula por rango superior y con nueve imágenes coincide con el máximo.

La revisión de IA no detectó contradicciones entre conclusión y explicación ni falsos rechazos en la candidata. Las 34 situaciones contestables de la regresión se resolvieron. Entre los seis controles, la aclaración sobre aspectos quedó bien resuelta. La de combate pidió los valores impresos y el modificador, pero omitió el daño previo. Se calificó como parcial aunque el validador la aceptó. En la serie anterior fallaba la aclaración de aspectos.

**Ajuste posterior.** En aclaraciones textuales de supervivencia en combate, si falta la vida y se pide la impresa, se precisa que interesa la vida restante antes de validar. También se restringió la coincidencia del adjetivo «baneado» en el router. La versión `6f9eddc611a7c464` superó los dos controles de aclaración por separado (11,672 y 12,250 s) y las 389 pruebas locales. La tanda completa mantiene su 39/40. El ajuste no utilizó ejemplos de la reserva nueva.

| Consumo generativo | Tokens de entrada | Tokens de salida | USD totales en Langfuse | Reducción |
|---|---:|---:|---:|---:|
| Regresión | 279.369 → 216.459 | 12.937 → 12.238 | 0,5354865 → 0,4348305 | 18,80 % |
| Reserva v3 | 149.139 → 112.201 | 7.131 → 6.598 | 0,2878875 → 0,2276835 | 20,91 % |
| Visual | 89.723 → 68.008 | 5.392 → 5.117 | 0,1831125 → 0,1480650 | 19,14 % |

En la reserva nueva las reformulaciones bajaron de 12 a 3 y las evaluaciones de fragmentos de 36 a 18. Las 22 validaciones se conservaron. En la regresión hubo cuatro intentos fallidos antes y uno después. En visión hubo uno antes y ninguno después. La nueva reserva no registró intentos fallidos en ninguna serie.

Se conciliaron las llamadas, modelos y tokens con Langfuse y se verificaron 97 calificaciones `swu_fase10_revision_ia` (48 de A/B, 40 de F10 y 9 visuales). Los [agregados](evidencias/swu-fase10.json) separan los embeddings sin tarifa, los reintentos y los controles posteriores. Los importes excluyen infraestructura y créditos. Las trazas, entradas y claves de evaluación se mantienen fuera del repositorio.

### Prueba puntual de MCP contra Neon

Tras listar juegos, abrir otra sesión para consultar una ficha tardó 2,715 s. Reutilizar la sesión tardó 0,492 s y la repetición desde caché 0,001 s. Con un nombre ambiguo se pasó de 1,529 a 0,467 s y con un título incompatible de 1,571 a 0,453 s. Se conservaron las opciones y el rechazo del conflicto. La primera llamada de listado tardó 1,465 y 1,357 s respectivamente. El objetivo de 2 s para ficha se observó en caliente. Estas medidas aisladas no caracterizan la concurrencia de producción.

## 10.10 · Publicación y verificación

| Comprobación | Resultado |
|---|---|
| Código | [20c1bb2](https://github.com/Janunezmendoza1980/agente-tcg-entrega/commit/20c1bb2a8146a6986136dd84f47f44218f4f6928) |
| Integración continua | [389 pruebas en 14,40 s](https://github.com/Janunezmendoza1980/agente-tcg-entrega/actions/runs/51190733179) |
| Despliegue continuo | [Ejecución 51190957430](https://github.com/Janunezmendoza1980/agente-tcg-entrega/actions/runs/51190957430) completada en la instancia existente |
| Imagen publicada en ECR | `sha256:7330ec94b6a18108b3101c2286d56bcf5f3e6f8c6b1ed5ba877e74132f9ad52e` |
| Aplicación | `6f9eddc611a7c464` tanto en local como en Ajustes de [producción](https://d3q15r9f33zw25.cloudfront.net/). Salud de CloudFront con HTTP 200 y cuerpo `ok`. |

En Edge se inició sesión con Cognito, se creó un hilo, se eligió ASH-243 entre doce opciones de Darth Vader y se consultó la curación de ARC-170 (JTL-114) con un daño en la base. Se observaron las etapas de identificación, inventario, reglamento, preparación y verificación. El resultado fue **un máximo de un daño**, con referencias a las páginas 32 y 7. La espera observada en esa consulta fue de 9,53 s. Esta medida web aislada se mantiene fuera de las series anteriores.

El primer control automático buscó el código JTL-114 en el texto y falló porque la interfaz lo mostraba en la galería. Tras cerrar sesión y volver a entrar, se abrió el mismo hilo y se verificaron los códigos ASH-243 y JTL-114 en las fichas y la cantidad en el texto. Se volvió a cerrar sesión. La prueba confirmó la persistencia sin repetir la inferencia.

Se comprobó que los 28 turnos de la reserva v3 no coinciden literalmente con los 44 de v2 tras normalizar el texto. Los cuatro seguimientos mantuvieron la carta en ambas versiones. Se preparó una hoja privada de 48 respuestas con el orden de las variantes oculto para revisión humana posterior.
