# Persistencia de conversaciones de la interfaz

## Qué se ha cambiado

Cuando `MEMORIA_BACKEND=postgres`, la interfaz guarda sus títulos y mensajes en `agente_web_conversaciones`, en la misma base configurada para la memoria del grafo (`MEMORIA_DATABASE_URL`, o `DATABASE_URL` si la primera no está definida). Cada fila contiene el identificador de hilo, título, mensajes JSON y fechas de creación y última actualización. Cada conversación se inserta o actualiza de forma independiente, sin reescribir el catálogo entero.

El repositorio utiliza un pool de conexiones acotado y comprueba la conexión al obtenerla. Streamlit lo mantiene como recurso cacheado y cierra el pool al liberar la caché. Los identificadores web se validan antes de acceder al historial. Los borradores vacíos no se guardan.

Con `MEMORIA_BACKEND=sqlite`, la interfaz conserva el comportamiento local anterior para pruebas. Por decisión del usuario, no se migraron los historiales antiguos de SQLite o JSON.

## Verificación del 13/12/2026

- Se comprobó primero que no existía una tabla con el nombre elegido; después se creó la tabla en Neon sin modificar `documentos_rag`.
- Con dos hilos temporales se guardaron historial y checkpoints reales, se cerraron y volvieron a abrir las conexiones, y se verificó la recuperación separada. Posteriormente se borraron los dos hilos y sus registros.
- Se ejecutó Streamlit AppTest contra Neon, con servicios del modelo simulados: una conversación nueva se guardó, se reinicializó la interfaz, se recuperó por su identificador y se eliminó. No se llamó a modelos de pago. La prueba limpió sus datos temporales.
- La batería completa pasó con **135 pruebas**. Incluye una prueba de reinicio de la interfaz con repositorio simulado y los tests previos del modo local.

## Límites importantes antes del despliegue

- **Sin autenticación no hay aislamiento entre usuarios de la web:** el catálogo es global y cualquier visitante que acceda a la interfaz podría ver las conversaciones listadas. La separación por `thread_id` no concede privacidad. Se necesita autenticación y control de acceso o una estrategia de demo que no exponga conversaciones de terceros antes de publicar.
- Las imágenes y los audios se guardan también en PostgreSQL desde la web y la terminal; ver `12-archivos-en-base-de-datos.md`. El informe de investigación sigue en disco local y puede desaparecer tras sustituir el contenedor.
- Borrar una conversación elimina el estado de LangGraph y el historial web mediante operaciones separadas. Un error entre ambas puede dejar una eliminación parcial; debe mejorarse o documentarse el procedimiento de recuperación antes de producción. Las trazas ya enviadas a LangFuse tienen su propia retención y no se borran con esta acción.
- No se ha probado aún el despliegue AWS, el acceso concurrente de varios usuarios ni la recuperación ante cortes prolongados de Neon.
