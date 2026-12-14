# Banlist en Neon y herramienta MCP

## Objetivo y alcance

El agente consulta las restricciones de cartas mediante MCP. La base está en Neon; las herramientas del servidor son de lectura. El conjunto inicial es **parcial e histórico**, procede del JSON de la práctica anterior y conserva su fuente y fecha de consulta. La presencia de un juego no significa que la lista esté completa. Una carta o un formato sin información registrada tiene legalidad desconocida, no se presupone que esté permitido.

## Componentes

1. `banlist_juegos`: identificadores de los juegos disponibles.
2. `banlist_restricciones`: juego, carta, nombre normalizado, formato, estado, fuente, fecha de consulta y, cuando consta, fecha de entrada en vigor.
3. `mcp_banlist.py`: servidor MCP con las herramientas `consultar_banlist` y `listar_juegos_banlist`.
4. `cliente_mcp_banlist.py`: cliente que abre una sesión MCP, llama a la herramienta y comprueba la respuesta. Utiliza stdio por defecto; también admite Streamable HTTP.
5. `servicios.py` conecta el grafo con el cliente MCP. `grafo.py` informa de forma clara si el servidor no está disponible. `herramienta.py` sigue proporcionando el formato de las respuestas y la implementación JSON histórica para pruebas anteriores; el servicio real usa MCP.

La implementación utiliza el SDK oficial MCP 1.30 y el transporte local stdio o Streamable HTTP para la futura separación de servicios. Referencia: [documentación oficial del SDK Python](https://py.sdk.modelcontextprotocol.io/v1/).

## Inicialización de datos

```powershell
.\.venv311\Scripts\python.exe scripts\inicializar_banlist.py
```

Requiere `DATABASE_URL` en `.env`. El script crea únicamente las dos tablas de banlist si faltan y añade los registros del archivo `datos/banlist.json` en una transacción. Usa `ON CONFLICT DO NOTHING`: repetirlo no duplica ni sobrescribe registros existentes. No borra otras tablas. La carga inicial del 13/12/2026 incorporó ocho juegos y cuatro restricciones: tres de Magic y una de Digimon. La repetición añadió cero. Si se pretende actualizar restricciones existentes, debe diseñarse y verificarse un procedimiento explícito; este script no las actualiza.

## Uso local

Con `.env` configurado, la aplicación arranca el servidor MCP como subproceso stdio al consultar herramientas; no hay que levantarlo manualmente. El cliente usa el mismo intérprete Python del agente. En este modo el servidor y el agente necesitan acceso al archivo de configuración local y el servidor necesita acceso a Neon.

Para probar HTTP local en terminales separadas:

```powershell
$env:MCP_TRANSPORT='streamable-http'
.\.venv311\Scripts\python.exe mcp_banlist.py
```

En el archivo `.env`, configurar `MCP_BANLIST_URL=http://127.0.0.1:8001/mcp` y arrancar la aplicación en otra terminal. Actualmente `config.py` carga `.env` con prioridad sobre las variables del proceso; por tanto, un valor vacío en `.env` puede sobrescribir uno puesto en la terminal. El servidor escucha en `127.0.0.1` por defecto. `MCP_HOST` y `MCP_PORT` permiten configurar su interfaz y puerto. Para la futura arquitectura AWS debe quedar en una red privada o contar con autenticación y controles de acceso adecuados; esta versión no incorpora autenticación para acceso público. No se ha desplegado en AWS.

## Verificación del 13/12/2026

- Inicialización en Neon: ocho juegos y cuatro restricciones; segunda ejecución sin inserciones.
- Cliente y servidor MCP reales por stdio, contra Neon: carta registrada, formato sin datos, carta desconocida y listado de un juego.
- Streamable HTTP en `127.0.0.1`, con una consulta real a Neon; el servidor temporal se cerró al terminar.
- Grafo completo con router real Vertex, MCP y Neon: la pregunta por The One Ring en Modern tomó la ruta `banlist` y devolvió la restricción registrada con fuente y fecha.
- El contrato MCP y la respuesta del grafo ante una caída tienen pruebas automatizadas sin Neon; la batería completa pasó con 98 pruebas tanto en el entorno de trabajo como en el entorno de verificación limpio actualizado.
- No se ha comprobado el funcionamiento en AWS ni la actualización actual de las listas oficiales. El JSON es una selección parcial cuya fecha de consulta es 2026-12-10.

## Limitaciones

- No hay un proceso automático de actualización de las listas oficiales ni una cobertura exhaustiva.
- En local se crea un proceso MCP por llamada; puede añadir latencia. Antes de desplegar conviene medir y decidir si se ejecuta como servicio privado persistente.
- Para reducir riesgos en el despliegue, deberá usarse un usuario de base de datos con permisos mínimos de solo lectura para el servidor. La conexión actual reutiliza la configuración existente, que también permite las operaciones de memoria e inicialización.
- La interfaz y el grafo no sustituyen la autenticación o el control de acceso de una aplicación pública.
