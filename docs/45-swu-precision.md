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
