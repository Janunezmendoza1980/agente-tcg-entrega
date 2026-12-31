# Fase 14 · JC en JudgeCall

Integración local de los SVG v9 de JC. La pantalla de acceso usa parpadeo y la bienvenida usa saludo. El bloque de ejemplos se vacía antes de invocar el grafo. Las cartas del banner se amplían un 8 % en escritorio.

El hilo de interfaz recibe avisos mediante la cola de latencia existente. Actualiza la pose como máximo cada 450 ms, sin retrasar la respuesta. Los pasos rápidos pueden omitirse. La lupa identifica o verifica, el libro acompaña la lectura y la duda indica análisis o petición de datos. Una selección explícita activa la celebración mientras se reanuda el grafo. El silbato señala una respuesta, no garantiza su exactitud. La detección de dudas en respuestas finales usa prefijos en español y deberá revisarse en la fase 18. Los estados de progreso también deberán localizarse entonces.

El indicador de respuesta reciente solo se guarda en la sesión. En el historial se usan poses fijas. Los SVG respetan la preferencia del dispositivo de reducir movimiento. No se envían recursos de JC al modelo ni se guardan en la base de datos.

Verificación local con pytest y Streamlit en Edge a 1366 × 768 y 390 × 844. Se usaron servicios simulados para el acceso y el progreso. Comprobar el acceso real y los tiempos de animación con la infraestructura desplegada en la fase 20.
