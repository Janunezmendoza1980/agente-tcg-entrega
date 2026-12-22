# SWU · Selección de cartas y regresión posterior a la fase 9

## Elegir una carta y continuar en el chat

Cuando una consulta devuelve varias coincidencias, **Elegir** muestra al instante la carta seleccionada y desactiva los botones de elección de la galería. El servidor sustituye el selector por el código elegido y muestra el progreso mientras reanuda LangGraph. El chat baja al final durante la espera y al dibujarse la respuesta. Se aplica al selector con imágenes y al de texto. Ampliar una carta, darle la vuelta o cancelar no activa el seguimiento.

El [componente de desplazamiento](../assets/seguir_swu.js) observa los cambios de tamaño durante un máximo de 900 ms por actualización para incluir el redibujado de la galería. El desplazamiento manual interrumpe esa observación. El evento de fin se consume una sola vez y se vincula al hilo que originó la selección.

Se comprobaron en Edge tres recorridos locales con doce alternativas simuladas y una espera de 2,4 segundos. Tras elegir la primera opción se midió la distancia entre el borde inferior visible y el final del chat, en píxeles. En los tres recorridos se comprobó también que el indicador estuviese dentro de la pantalla y que se pudiera volver a subir.

| Pantalla y selector | Antes | Durante | Respuesta |
|---|---:|---:|---:|
| 1150 × 740, galería | 809 | 0 | 0 |
| 1150 × 740, texto | 645 | 0 | 0 |
| 390 × 760, galería | 1893 | 0 | 0 |

## Qué bloqueaba las respuestas

La reproducción local de las consultas sintéticas de la [fase 9](45-swu-precision.md) permitió separar los fallos de formato de los errores de contenido. Los diagnósticos corresponden a nuevas ejecuciones. La aplicación conserva el máximo de una corrección y vuelve a comprobar el contenido antes de publicar.

| Causa observada | Cambio y control |
|---|---|
| El modelo devolvía `["[]"]` o mezclaba el literal `"[]"` con citas válidas. Afectaba también a las tres posiciones de la mesa simulada. | El esquema enumera las fuentes disponibles por turno. Se retira el marcador de lista vacía. Una referencia desconocida sigue bloqueada. El reglamento exige respaldo cuando procede. |
| Una pregunta por dos símbolos sin cubrir se interpretaba como cálculo del coste total, con nombres de aspecto inventados. | El recargo se calcula a partir del número de símbolos que faltan. Para el coste completo se conserva el cálculo con multiplicidades. |
| Faltaba un operando en el cálculo de fuerza. | Se valida el número de operandos y se indica al generador qué operación debe corregir. |
| Un modelo de nave en el título se interpretaba como un segundo código de colección. | ARC-170, HWK-290 y ST-149 se conservan como designaciones del título. El MCP sigue comprobando título y referencia. Se deben revisar nuevas designaciones en futuras ampliaciones. |

Las [pruebas de regresión](../tests/test_swu_regresiones.py) cubren casos positivos y negativos, incluido el rechazo de citas inexistentes y el aislamiento de las listas de fuentes entre consultas. El modelo, la audiencia, el inventario de 2.560 cartas y la infraestructura se mantienen.

## Resultados de regresión

La ejecución de referencia es la fase 9. La comparación usa las mismas 40 conversaciones (44 turnos) y nueve imágenes de control. La reserva v2 ya se utilizó para detectar fallos. Estos datos miden regresión sobre ejemplos conocidos y no permiten estimar la precisión en preguntas inéditas. Las calificaciones son de IA y se verificaron los 49 valores de la serie en Langfuse. Se compararon las llamadas, tokens y costes de las trazas con los registros locales.

| Medida | Fase 9 | Revisión 53f12f5 |
|---|---:|---:|
| Conversaciones completas | 34/40 | 39/40 |
| Reglas | 7/8 | 8/8 |
| Interacciones | 14/16 | 16/16 |
| Mesa descrita por escrito | 4/6 | 6/6 |
| Seguimiento | 3/4 | 4/4 |
| Límites y aclaraciones | 6/6 | 5/6 |
| Bloqueos de validación en casos contestables | 5/34 | 0/34 |
| Fallos de identificación en texto | 1 | 0 |
| Posiciones visuales identificadas | 12/12 | 12/12 |
| Respuestas visuales completas | 8/9 | 9/9 |

En la mesa simulada se distinguieron el daño de la unidad izquierda y los dos y tres daños de las copias del centro y la derecha. La respuesta conservó a la primera con seis puntos de vida y dio por derrotadas a las otras dos. Las fotos físicas y la revisión humana siguen pendientes.

| Consumo y tiempo | Fase 9 | Revisión 53f12f5 |
|---|---:|---:|
| Tokens generativos de texto, entrada y salida | 268.121 / 15.430 | 279.369 / 12.937 |
| Generación total de texto en USD | 0,5410515 | 0,5354865 |
| Generación por conversación en USD | 0,013526 | 0,013387 |
| Media de texto | 14,385 s | 18,548 s |
| Mediana de texto | 15,672 s | 16,079 s |
| Tokens generativos del recorrido visual, entrada y salida | 85.236 / 6.111 | 89.723 / 5.392 |
| Generación total de imagen en USD | 0,182853 | 0,1831125 |
| Mediana del recorrido visual | 14,828 s | 21,172 s |

La media de texto superó el objetivo de 15 segundos. Se registraron cuatro intentos fallidos en texto y uno en visión, incluidos en el tiempo observado. Hubo ejecuciones concurrentes con carga variable. No se puede atribuir la diferencia de tiempo solo al cambio de código. Los costes son los importes de generación de Langfuse y excluyen embeddings sin tarifa, infraestructura y créditos. Véanse las [mediciones agregadas](evidencias/swu-seleccion.json).

En las 36 conversaciones que no tuvieron intentos fallidos en esta ejecución, la media pasó de 14,20 a 14,85 segundos para los mismos casos. Esta selección posterior sirve para diagnosticar la latencia. La media del conjunto completo sigue siendo la medida principal.

## Comprobación adicional de las aclaraciones

En la serie completa, la única consulta fallida requería pedir los aspectos de la carta, la base y el líder. Al reproducirla, la petición era pertinente y terminaba en punto. Se aceptan peticiones indirectas y se comprueba que pidan un dato concreto, decisivo y ausente. Otra prueba reveló que el validador podía etiquetar una petición válida con la categoría ambigua `aclaracion`. En este recorrido ahora solo hay un estado de aceptación y los de rechazo indican el problema.

Con el ajuste final `100734d`, se repitieron por separado las dos aclaraciones sobre datos ausentes. Ambas pasaron la validación y la revisión de IA. La primera pidió el modificador del atacante, la vida y el daño del defensor. La segunda pidió los aspectos de carta, base y líder. El resultado histórico se mantiene en **39/40**. La comprobación adicional no sustituye casos ni constituye una repetición completa.

## Publicación y verificación

| Versión | Integración continua | Despliegue en AWS |
|---|---|---|
| [53f12f5](https://github.com/Janunezmendoza1980/agente-tcg-entrega/commit/53f12f5ca10ffc7d7754beb143f1bf73094762ba) con el desplazamiento del chat | [356 pruebas en 15,01 s](https://github.com/Janunezmendoza1980/agente-tcg-entrega/actions/runs/51136468484) | [Ejecución 51136679580](https://github.com/Janunezmendoza1980/agente-tcg-entrega/actions/runs/51136679580) |
| [100734d](https://github.com/Janunezmendoza1980/agente-tcg-entrega/commit/100734df76715102f95ae6815ee47f3402c4ac5c) con el ajuste adicional de aclaraciones | [360 pruebas en 17,40 s](https://github.com/Janunezmendoza1980/agente-tcg-entrega/actions/runs/51137621738) | [Ejecución 51137854799](https://github.com/Janunezmendoza1980/agente-tcg-entrega/actions/runs/51137854799) |

La suite final también pasó en local con 360 pruebas. El grafo de la comparación completa se ejecutó en paralelo a los últimos ajustes de presentación del indicador de espera. Estos ajustes pertenecen a la interfaz de Streamlit y no intervienen en el ejecutor de evaluación.

La versión `55e4086dd1969028` coincidió en la copia local, en Ajustes y en el contenedor de AWS. La imagen publicada y la que se ejecuta en producción comparten el digest `sha256:88ca8cec299538e2a943bf819c65f4579f514fc413dfec075903b5048d6faf9b`. La comprobación de salud devolvió `ok`. Se verificaron OIDC y Gemini 3.5 Flash con Vertex.

En la [aplicación desplegada](https://d3q15r9f33zw25.cloudfront.net/) se inició sesión con Cognito y se consultó **Ficha SWU Darth Vader**. Había doce opciones. Se eligió ASH-243 cuando aún faltaban 823 píxeles para el final de la página. La distancia fue cero tanto con el indicador de selección visible como tras recibir la ficha de Darth Vader.

Se preguntó después por el ataque de Adept ARC-170 (JTL-114) con un único daño en la base. El asistente recuperó la identidad correcta y limitó la curación a un daño pese a Recuperación 2. La salida omitió algunas tildes y la eñe de «daño». Se comprobó el cierre de sesión. Las capturas, los identificadores de trazas y las credenciales se mantienen en privado.
