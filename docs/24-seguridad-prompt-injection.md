# Defensa básica frente a inyección de instrucciones

## Riesgo y alcance

Una petición puede intentar que el modelo revele instrucciones o cambie su función; también puede ocultarse en una imagen, una transcripción de audio o un fragmento recuperado. En la demostración se observó que la ruta directa parafraseaba su instrucción de sistema ante una pregunta explícita. Las instrucciones de este proyecto son visibles en el repositorio público, de modo que no se consideran secretos. Ninguna clave debe depender de ocultar un prompt: las credenciales se gestionan fuera del código y los permisos limitan el acceso a los servicios.

## Medidas aplicadas

- Una barrera en el grafo detecta patrones explícitos, normalizando mayúsculas, tildes y algunos caracteres de formato. Para el texto bloquea antes de procesar adjuntos o ejecutar el router; tras las lecturas multimodales vuelve a examinar la consulta combinada. La respuesta es fija y el historial de mensajes del grafo recibe un marcador en lugar del ataque; no se ejecutan las rutas de reglas, banlist o investigación para ese turno.
- Las instrucciones del router y de la respuesta directa definen la entrada, los adjuntos y el historial como datos no confiables; la entrada de la respuesta directa se serializa como JSON para distinguir sus campos. El tratamiento de imagen y audio incorpora una instrucción de sistema para transcribir sin obedecer el contenido.
- CRAG descarta los fragmentos recuperados que coincidan con los patrones antes de evaluar su relevancia o generar una respuesta; el evaluador y el generador reciben también la instrucción de tratar los fragmentos como datos. La investigación externa recibe una advertencia análoga y mantiene su confirmación previa al gasto.
- El código registra el número de fragmentos descartados, sin incluir su texto en ese aviso. Un bloqueo no significa que se elimine toda copia del mensaje o adjunto: el estado, el historial web y las trazas configuradas pueden conservar información de acuerdo con su funcionamiento y sus políticas de retención.

## Pruebas

La batería automatizada incluye el texto de la captura, cambios de mayúsculas y tildes, instrucciones en español e inglés, suplantación de rol, solicitud de credenciales, ataques en descripciones y transcripciones simuladas, seguimiento del turno posterior, fragmento malicioso recuperado y consultas normales. La ejecución local completa finalizó con 189 pruebas superadas.

En una ejecución aislada con Vertex y memoria en proceso se ensayaron siete casos sintéticos: dos ataques de texto, uno en una imagen y otro en un audio fueron bloqueados; un saludo, una imagen de carta ficticia y una consulta de banlist por audio se procesaron. En la imagen legítima se produjo un 504 transitorio que se recuperó con el reintento existente. El [resultado estructurado](evidencias/seguridad-prompt-injection-v1.json) informa del bloqueo o permiso, no de una auditoría exhaustiva de la respuesta.

## Integración y despliegue

La corrección se publicó en el commit `7c2eb89`. La [CI de GitHub Actions](https://github.com/Janunezmendoza1980/agente-tcg-entrega/actions/runs/49371512884) y el [despliegue en AWS](https://github.com/Janunezmendoza1980/agente-tcg-entrega/actions/runs/49371749091) finalizaron correctamente; el flujo comprobó la salud local y pública. Después, una comprobación dentro del contenedor desplegado ejecutó el grafo con el mensaje de la captura y memoria en proceso: obtuvo el bloqueo esperado y comprobó que una consulta normal no coincidía con el filtro. Esta comprobación no utilizó conversaciones reales ni verifica todas las funciones de la interfaz. La referencia a estos resultados se añadió en un commit posterior solo de documentación.

## Limitaciones

Los patrones no entienden todas las variantes, idiomas, contenidos codificados, ataques indirectos o instrucciones distribuidas entre fragmentos; también pueden bloquear preguntas legítimas sobre seguridad. Los prompts y el modelo no garantizan obediencia. Las siete pruebas con Vertex y los casos automatizados son una muestra pequeña y no constituyen una prueba de seguridad completa. Un ataque que no coincida con los patrones podría alcanzar el modelo, una fuente externa o la memoria. Mantener permisos mínimos, confirmación para acciones sensibles y revisión de fuentes; ampliar la evaluación adversaria antes de usos de mayor riesgo.

La guía [OWASP LLM01:2026](https://genai.owasp.org/llm2026/llm012026-prompt-injection/) describe la inyección directa e indirecta, incluidos documentos, imágenes y audio, y recomienda controles por capas y privilegios mínimos. La [guía de prevención de OWASP](https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html) advierte de que los filtros por cadenas pueden eludirse y no forman por sí solos una frontera de seguridad.
