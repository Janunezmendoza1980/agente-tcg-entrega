# P01 · Latencia en preguntas de reglas generales de SWU

## Alcance

Se compara la aplicación desplegada `b1f58b4191aaa2b7` con dos variantes locales. Las tres series usan la misma batería v4 de 40 casos ya conocidos, con 38 preguntas de reglas y dos controles de catálogo. Cada caso inicia su propio grafo. Se mantienen Gemini 3.5 Flash, el índice v2, la validación independiente y el límite de una corrección seguida de revalidación. No hay respuestas en caché ni datos privados compartidos entre hilos.

## Recorrido

1. Tras la comprobación de seguridad y juego organizado, el primer turno de texto con SWU explícito y vocabulario general puede entrar en reglas sin clasificación remota. Nombres ajenos al vocabulario, códigos, conversaciones en curso y adjuntos conservan el enrutamiento habitual.
2. En la consulta documental v2 sin cartas y con una pregunta de mecánica reconocida, se envían los candidatos completos si caben en 14.000 caracteres de contenido. La generación identifica qué reglas respaldan cada fundamento. La numeración de citas la controla el servidor.
3. La revisión recibe los grupos citados, incluidas sus continuaciones y excepciones. Si faltan reglas, la cita es inválida o el primer intento necesita aclaración, se recupera el recorrido habitual de evaluación y búsqueda correctiva. Se mantiene la abstención si la revisión final falla.
4. La segunda variante añade una instrucción al validador para omitir el detalle textual cuando aprueba una respuesta. Los rechazos conservan el motivo.

## Cómo interpretar las pruebas

El ejecutor [reserva_swu_v2.py](../scripts/reserva_swu_v2.py) comprueba la huella de las entradas y registra el código utilizado. Las ejecuciones se realizaron por series con tres procesos y servicios reales. Son mediciones locales que incluyen creación de grafo, arranques en frío y reintentos. La carga de los servicios puede variar entre series. La revisión de IA se basa en los criterios ya conocidos, sin nueva evaluación humana. La correspondencia de páginas se verificó contra las fuentes de cada turno.

La regla de enrutamiento usa vocabulario limitado. Las consultas sobre cartas identificadas, imágenes, torneos o juegos distintos quedan fuera de esta medición. La cifra de ocho segundos es un objetivo de mediana, no un tiempo máximo garantizado.

## Comparación de las 40 consultas

| Serie | Mediana | Media | p95 | Menos de 8 s | Tokens generativos de entrada y salida |
|---|---:|---:|---:|---:|---:|
| Base | 9,78 s | 9,93 s | 15,09 s | 3/40 | 224.045 / 11.342 |
| Selección durante la generación | 7,85 s | 7,80 s | 9,81 s | 24/40 | 155.620 / 7.494 |
| Selección y validación abreviada | 7,68 s | 7,95 s | 9,88 s | 25/40 | 156.685 / 5.931 |

Se elige la tercera serie por la mediana y la reducción de tokens. La segunda tuvo mejor media y un p95 ligeramente inferior. El margen entre ellas es pequeño. La variante elegida fue más rápida que la base en 35 casos. Dos esperas de 14,81 y 20,34 segundos muestran que sigue habiendo variabilidad. Al excluir los dos controles de catálogo la mediana pasó de 9,84 a 7,74 segundos.

En la base hubo 36 respuestas respaldadas, dos abstenciones y dos controles de catálogo. En ambas variantes hubo 37 respaldadas, una aclaración innecesaria y los dos controles correctos. La revisión de las conclusiones contra los criterios conocidos encontró 38/40 resultados esperados en la base y 39/40 en ambas variantes. Se recuperó R007 (empate de vida restante). R031 sigue pidiendo identificar una carta oculta genérica y se mantiene pendiente para P02. La cobertura del vocabulario se ajustó con esta batería, por lo que estos resultados son de regresión.

[Mediciones y huellas de las series](evidencias/p01-latencia.json). Las 455 pruebas locales pasaron, incluidas las [pruebas específicas de la ruta](../tests/test_latencia_mecanicas.py).

## Ocho preguntas adicionales

Con un grafo reutilizado por versión y ocho hilos de conversación aislados, la mediana bajó de 5,54 a 2,88 segundos. La primera pregunta tardó 11,91 y 9,34 segundos respectivamente. Sin ella, las medianas fueron 5,53 y 2,86 segundos. Se probaron mano inicial, iniciativa, robo, vida restante, Incursión, recursos agotados, Emboscada y colocación opcional de recursos. Las ocho conclusiones coincidieron con el criterio previsto en ambas versiones. Siete usaron la ruta breve en la variante elegida. Son casos dirigidos nuevos, sin coincidencias literales con las tres baterías anteriores. Son pruebas del grafo local, sin el navegador ni el almacenamiento de conversaciones de AWS.

## Verificación en producción

[El código e0182e4](https://github.com/Janunezmendoza1980/agente-tcg-entrega/commit/e0182e485a4e498b3adaff7f50dfa8a3735a5f34) superó [455 pruebas en Linux en 18,94 s](https://github.com/Janunezmendoza1980/agente-tcg-entrega/actions/runs/52377968649). El [despliegue automático en AWS](https://github.com/Janunezmendoza1980/agente-tcg-entrega/actions/runs/52378157059) actualizó la instancia con la imagen ECR `sha256:1ec25e1900ec1a77a66eb1e293bed88b138b75afa89e642b3081b4c1177958f3`.

La medición incluye el recorrido web por CloudFront desde la pulsación de Enter hasta que aparecen las fuentes de la respuesta en Edge. Se usó la cuenta de demostración con Cognito y un hilo nuevo por pregunta, en serie y en el mismo orden para ambas versiones. Se excluyeron inicio de sesión, creación del hilo y apertura del panel de fuentes. La primera consulta de cada tanda se identifica por separado. No se forzó un arranque en frío.

En la versión anterior se verificó el identificador al inicio. La comprobación adicional de Ajustes al terminar falló después de guardar los ocho tiempos. Se confirmó que la instalación de P01 seguía pendiente en GitHub Actions. En ambas series se comprobó el cierre de sesión.

| Consulta | Anterior (s) | P01 (s) |
|---|---:|---:|
| Mano inicial | 8,531 | 9,031 |
| Iniciativa | 9,000 | 5,454 |
| Robo al reagrupar | 8,500 | 5,406 |
| Vida restante | 12,609 | 5,953 |
| Incursión | 6,937 | 7,469 |
| Recurso agotado | 7,484 | 5,422 |
| Emboscada | 7,500 | 5,438 |
| Recurso opcional | 8,515 | 4,391 |

La versión `aaa57bb1af8886ad` se comprobó en Ajustes al principio y al final. La mediana pasó de 8,51 a 5,45 s (36 % menos), la media de 8,63 a 6,07 s y la mediana de las siete posteriores de 8,50 a 5,44 s. Pasaron de tres a siete las consultas por debajo de ocho segundos. Empeoraron la mano inicial y la consulta de Incursión. Las ocho conclusiones de cada versión coincidieron con los criterios previstos según revisión de IA y mostraron fuentes. Una tanda por versión con ocho preguntas generales no permite garantizar estos tiempos para otras rutas o bajo carga concurrente.
