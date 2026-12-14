# Memoria persistente en PostgreSQL

## Objetivo y diseño

El estado del grafo se identifica mediante un `thread_id`. Se ha añadido `memoria.py` para seleccionar `PostgresSaver` o `SqliteSaver`. La aplicación y la terminal utilizan la misma selección. Si la configuración es inválida o PostgreSQL falla, no se cambia silenciosamente a SQLite.

Para PostgreSQL, el adaptador de LangGraph inicializa sus tablas de checkpoints con `setup()`. Se comprobó primero que no había tablas `checkpoints*` previas en la base. Se crearon las tablas necesarias en Neon; la tabla `documentos_rag` no se modificó. La URL del pool de Neon no admite pasar determinados parámetros como `statement_timeout` en las opciones de inicio; la nueva conexión no los utiliza.

## Configuración

- `MEMORIA_BACKEND=postgres`: memoria persistente en PostgreSQL.
- `MEMORIA_DATABASE_URL`: conexión opcional para la memoria; si está vacía, se usa `DATABASE_URL`.
- `MEMORIA_BACKEND=sqlite`: modo local para pruebas y desarrollo.

La copia local contiene un `.env` ignorado por Git, creado desde el ejemplo y con la conexión a la base existente; no se copiaron las demás credenciales del archivo original. Para utilizar los servicios de Gemini habrá que configurarlos aparte. Nunca se debe entregar el `.env` ni publicar sus valores. Si ya existe un `.env`, el procedimiento de preparación lo conserva.

## Verificación

Con servicios del grafo simulados se ejecutó una prueba real sobre Neon: dos hilos distintos escribieron mensajes de prueba, se cerró la conexión, se creó otra y se recuperaron los estados. Se comprobó que el mensaje del primer hilo no aparecía en el segundo. Los dos hilos de prueba se eliminaron al finalizar; las tablas de memoria permanecen creadas.

Los tests automáticos usan SQLite temporal por defecto incluso si existe un `.env` con Neon; los casos que comprueban la selección de backend cambian la configuración explícitamente. Las pruebas ordinarias no deben escribir en la base real.

## Limitaciones pendientes

- El catálogo, el historial de texto y los archivos de imagen y audio de la web se guardan en PostgreSQL; ver `11-persistencia-interfaz.md` y `12-archivos-en-base-de-datos.md`. El informe de investigación sigue almacenado localmente.
- La separación por `thread_id` no es autenticación ni control de acceso. Antes de una demo pública hay que decidir cómo identificar usuarios y proteger sus conversaciones.
- Streamlit mantiene una conexión de memoria abierta mientras vive el recurso cacheado. Quedan por probar reconexión ante inactividad y funcionamiento con varios usuarios antes de producción.
- Las conversaciones que ya existían en SQLite no se migraron automáticamente.

## Incidencia: conexión de memoria cerrada

Una prueba real mostró `terminating connection due to administrator command` y después `the connection is closed`. La memoria PostgreSQL conservaba una conexión durante toda la vida del proceso; si Neon la cerraba, el checkpointer seguía intentando usarla. Se cambió a un `ConnectionPool` con `check_connection`, `autocommit` y conexiones reemplazables. Una prueba cerró únicamente su propia conexión mediante `pg_terminate_backend` y verificó que el checkpointer recuperaba el acceso al hilo existente. La versión `v5` se desplegó en AWS; 162 pruebas locales habían pasado antes de añadir la prueba específica de banlist. Si la conexión se interrumpe a mitad de una operación, esa petición puede fallar; el siguiente intento debe usar una conexión válida. No se repite automáticamente una operación que pudiera tener efectos.
