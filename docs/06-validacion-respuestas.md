# Validación posterior de respuestas CRAG

## Objetivo y funcionamiento

El grafo incorpora el nodo `validar_respuesta` después de la ruta `reglas` y antes de mostrar la respuesta o generar voz. El CRAG entrega al nodo el texto de los mismos fragmentos que utilizó para redactar la respuesta, junto con su documento y página. El validador pide al modelo que compruebe las afirmaciones y citas sin recurrir a información externa.

- Si la respuesta se considera respaldada, se conserva con sus fuentes.
- Si hay afirmaciones sin respaldo, citas no comprobables, faltan fragmentos o la salida del modelo no es un booleano válido, la respuesta generada se sustituye por un mensaje de que no pudo verificarse.
- Si el proveedor falla, se aplica el mismo comportamiento prudente y se registra el estado `error`.
- Si el CRAG devuelve ambigüedad o ausencia de evidencia, se conserva su mensaje y se omite la llamada al validador.
- La comprobación admite un reintento ante fallos transitorios (máximo dos intentos) y utiliza el límite de tiempo configurado para cada llamada. La generación de voz recibe únicamente la respuesta final.

Los fragmentos temporales se eliminan del estado final del turno. Los checkpoints intermedios del grafo pueden conservarlos, al igual que una respuesta posteriormente rechazada; deben tenerse en cuenta en la futura política de privacidad y borrado.

## Pruebas

El 13/12/2026 se realizaron las siguientes comprobaciones:

1. Pruebas locales con servicios simulados: aceptación, rechazo, salida incorrecta, fallo del proveedor, ausencia de fragmentos, omisión cuando no hay evidencia y protección de la salida de voz.
2. Prueba real del validador con un fragmento de Magic: aceptó una respuesta de siete cartas y rechazó una respuesta contradictoria de ocho cartas. En esa repetición las llamadas tardaron 20,06 y 7,55 segundos. Un intento anterior recibió un 504 y posteriormente una respuesta del modelo sin JSON válido; se registró como fallo y motivó limitar los reintentos y aumentar el margen de salida.
3. Prueba real del grafo con la ruta de reglas fijada, Neon y Vertex: la pregunta sobre la mano inicial de Magic produjo una respuesta de siete cartas con fuentes, y el nodo devolvió `respaldada`. El recorrido tardó 51,31 segundos e incluyó un 504 y un reintento de la evaluación inicial de fragmentos. El router y la interfaz no se probaron en esta ejecución.
4. Batería completa: **108 pruebas aprobadas** en el entorno de trabajo.

## Límites

El validador es otro uso de un modelo de lenguaje, con el mismo modelo configurado para responder. Puede aceptar una respuesta incorrecta o rechazar una correcta; estas pruebas no establecen una tasa de acierto. Los datos de los fragmentos se tratan como contenido, pero el prompt no garantiza inmunidad frente a instrucciones maliciosas. Hay que ampliar la evaluación con respuestas respaldadas, contradictorias y ambiguas, y medir falsas aceptaciones y falsos rechazos.

La llamada extra añade latencia y coste. Los resultados de la evaluación inicial no constituyen una calibración del umbral de recuperación. El problema de tiempos de espera y reintentos en el RAG previo al validador sigue pendiente.
