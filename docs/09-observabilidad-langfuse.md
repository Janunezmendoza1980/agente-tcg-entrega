# Observabilidad con LangFuse

## Qué se ha instrumentado

`observabilidad.py` crea una observación raíz para cada invocación del grafo desde la web o la terminal y añade el `CallbackHandler` de LangChain. El identificador del hilo se propaga como sesión de LangFuse. Si la investigación pausa el grafo para pedir confirmación, la reanudación genera una nueva traza dentro de la misma sesión.

Además de los nodos del grafo, se registran observaciones explícitas para la recuperación `pgvector_recuperar`, la herramienta `mcp_consultar_banlist` y las llamadas a Gemini, incluidos los embeddings y la validación. En las llamadas que devuelven metadatos de uso se anotan tokens de entrada y salida; LangFuse puede calcular costes si dispone de las tarifas del modelo. Los tokens ausentes, los intentos fallidos y las tarifas desconocidas no deben interpretarse como coste cero ni como una factura definitiva.

El agente no depende de la disponibilidad de LangFuse: si falla la inicialización de la traza, continúa sin ella; si falla el grafo, la instrumentación no repite el turno. Las pruebas automáticas desactivan la exportación para no enviar conversaciones de prueba.

## Configuración

Variables de entorno: `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY` y `LANGFUSE_BASE_URL`. Se reutilizó localmente la configuración de la práctica de observabilidad, copiando solo las claves y URL necesarias al `.env` del proyecto. El archivo está excluido de Git. Para desactivar la instrumentación: `LANGFUSE_ENABLED=0` en `.env`; sin ambas claves tampoco se activa.

El SDK empleado es LangFuse Python 5.3.0. Referencias: [instrumentación oficial](https://langfuse.com/docs/observability/sdk/instrumentation) e [integración LangChain](https://langfuse.com/integrations/frameworks/langchain).

## Evidencia del 13/12/2026

- Autenticación contra la cuenta existente: satisfactoria.
- [Traza de una consulta de banlist](https://cloud.langfuse.com/project/cmv6g3qpk01u9ad0edjyqt9y6/traces/ea532eedd12d3ebe33ad855027238ebb): 13 observaciones en una traza, incluyendo router, grafo y herramienta MCP. El router mostró modelo, 558 tokens de entrada y 26 de salida; el coste mostrado es una estimación de LangFuse.
- [Traza de una consulta de reglamento](https://cloud.langfuse.com/project/cmv6g3qpk01u9ad0edjyqt9y6/traces/e849ccfdd88a2b48338ed0fb69e7fd3f): 25 observaciones en una traza, incluyendo embeddings, recuperación en pgvector, evaluación, generación y validación. Fue una consulta real a Vertex y Neon.
- Las trazas pueden tardar unos segundos en aparecer completas tras el envío. El primer intento de lectura observó solo parte de la traza; una consulta posterior confirmó las 13 observaciones.
- Pruebas automáticas locales: **129 aprobadas**. `pip check` no detectó incompatibilidades en el entorno de trabajo.

## Privacidad y límites

El callback de LangGraph puede enviar a LangFuse mensajes, respuestas y estado del grafo, que pueden incluir fragmentos de reglamentos y texto transcrito de imágenes o audio. Las trazas de este proyecto son privadas de la cuenta configurada; antes de una demo pública hay que definir minimización, retención y acceso a los datos. No se envían las claves como campos explícitos de las trazas.

No se ha instrumentado todavía una prueba real de investigación asíncrona ni se ha preparado el dataset de evaluación de LangFuse. El comportamiento de exportación en AWS y la instalación limpia de estas últimas dependencias en Linux siguen pendientes.
