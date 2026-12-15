# Control de la investigación web y su coste

## Alcance

La investigación opcional usa Gemini Deep Research mediante la Gemini API. Es distinta del razonamiento ordinario que realiza el modelo al atender una pregunta de reglamento con Vertex AI. El control de este documento impide lanzar y consultar la investigación cuando no está habilitada; no elimina el coste de Vertex, embeddings, voz, infraestructura ni otros servicios.

## Control en el grafo

`DEEP_RESEARCH_ENABLED` está desactivado por defecto. El servicio considera disponible la investigación solo si el interruptor se activa expresamente y existe una `GEMINI_API_KEY` no vacía. Antes de pedir confirmación, al iniciar y al consultar el estado, el grafo vuelve a verificar esa capacidad. Si falta, devuelve un mensaje informativo sin mostrar detalles internos, sin pedir confirmación y sin llamar al servicio de investigación. Una consulta sin evidencia no ofrece la investigación web como opción disponible cuando está deshabilitada. El estado de una investigación existente se conserva, pero no se consulta mientras la función esté deshabilitada.

Si se habilita, se mantienen la confirmación humana y el límite de investigaciones por hilo. Este límite no equivale a un presupuesto global ni a un límite por cuenta o aplicación: una persona puede crear más de un hilo. Por ello, antes de habilitar la función en un acceso público o compartido hay que configurar límites de gasto, supervisión y políticas de acceso apropiados. La demostración actual utiliza Cognito; no se afirma que sea de acceso anónimo.

## Activación y comprobación

Para un entorno controlado, configurar `DEEP_RESEARCH_ENABLED=1` y aportar `GEMINI_API_KEY` mediante la gestión de secretos apropiada; nunca publicar la clave. En AWS, actualizar de forma segura la configuración del secreto de ejecución y reiniciar el servicio según la guía de despliegue. Activar la función implica consumo potencial de la Gemini API y requiere revisar sus condiciones de facturación y cobertura de créditos por separado de Vertex AI. Para desactivarla basta con omitir el interruptor o fijarlo en `0`; no se borra la memoria ni se cancela automáticamente una investigación ya existente.

Las pruebas automatizadas cubren interruptor apagado, clave ausente o vacía, desactivación durante la confirmación, consulta de un estado previo y ausencia de oferta de investigación sin evidencia. Las rutas existentes con confirmación y límites siguen probándose por separado. Estas comprobaciones no reemplazan una prueba de gasto real ni una garantía de bloqueo en todas las rutas externas.
