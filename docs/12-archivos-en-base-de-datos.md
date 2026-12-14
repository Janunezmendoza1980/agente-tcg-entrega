# Imágenes y sonidos en PostgreSQL

## Alcance

Por indicación del usuario, las imágenes, los audios de entrada y la voz generada se almacenan como datos binarios `bytea` en PostgreSQL/Neon cuando se usa `MEMORIA_BACKEND=postgres`.

- **Web:** la tabla `agente_web_adjuntos` relaciona cada archivo con su conversación mediante `thread_id`. El historial JSON guarda referencias `dbasset:<uuid>`, no bytes. Al reabrir la conversación la interfaz recupera los bytes desde la base y los muestra o reproduce. Borrar la fila de la conversación elimina sus archivos en cascada.
- **Terminal:** la tabla `agente_cli_adjuntos` conserva archivos por identificador de hilo. `/archivos` lista los archivos del hilo actual y `/archivo ID` recupera una copia en `salidas/`. La terminal pasa la imagen al grafo mediante `rutas_imagenes` y guarda también la voz generada.
- **SQLite:** se mantiene el comportamiento de desarrollo en disco; no almacena binarios en la base. El proyecto está configurado localmente para PostgreSQL.

El grafo y los servicios multimodales continúan utilizando rutas locales temporales para procesar las entradas; los checkpoints no reciben bytes. Guardar en PostgreSQL no implica que desaparezcan todas las copias locales. Las imágenes admitidas son PNG, JPG y WEBP, y el audio es WAV, conforme al soporte existente. El almacenamiento limita cada archivo a 25 MB; las validaciones multimodales conservan sus propios límites, incluidos 10 MB por imagen y 30 segundos por audio de entrada.

En web, el mensaje y los adjuntos nuevos se guardan en la misma transacción: si falla la inserción de un archivo se revierten los cambios de ese guardado. La lectura de un adjunto exige que pertenezca al hilo solicitado; esto no sustituye la autenticación de usuarios.

## Pruebas del 13/12/2026

- Neon: imagen, audio de entrada y audio de salida recuperados tras cerrar y abrir conexiones; otro hilo no pudo recuperarlos. La eliminación de la conversación borró los tres adjuntos en cascada.
- Neon: se provocó una inserción duplicada y se comprobó que la transacción revirtió tanto el mensaje como los archivos.
- Interfaz Streamlit con Neon y medios sintéticos: se guardaron imagen y audio de entrada y una voz de salida; al reiniciar la sesión se recuperaron desde la base. Las pruebas limpiaron sus registros y archivos temporales.
- Terminal y Neon: se guardó y recuperó un archivo por identificador, se comprobó la separación entre hilos y se limpiaron los datos de prueba. Una prueba local verifica que la terminal registra los tres tipos y envía la imagen al grafo.
- Batería completa: **138 pruebas aprobadas**.

## Límites pendientes

- Los archivos ocupan almacenamiento en Neon; hay que revisar cuotas, crecimiento, retención y coste antes del despliegue. Los informes JSON de investigación siguen en disco local y no se incluyen en esta funcionalidad.
- La web aún no autentica usuarios y muestra un catálogo global. La comprobación de `thread_id` evita mezclar archivos entre hilos, pero no protege frente a visitantes que tengan acceso al catálogo.
- El borrado de la conversación web elimina sus adjuntos en la misma operación de base de datos, pero el borrado de checkpoints de LangGraph es una operación separada. También pueden quedar copias temporales en disco y trazas en LangFuse; se necesita una política completa de borrado y retención.
- Los archivos de la terminal no tienen una función de borrado por conversación en la interfaz actual. Su almacenamiento y recuperación se han probado, pero no se ha implementado gestión de caducidad.
- La reproducción tras reiniciar se ha probado con Streamlit AppTest y Neon, no en un despliegue AWS ni con un navegador y un dispositivo de audio real.
