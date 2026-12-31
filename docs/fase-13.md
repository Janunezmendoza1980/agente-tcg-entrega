# Fase 13 · Acceso y presupuesto

## Operación

En Cognito se conserva la entrada local autorizada. El cliente web de Google usa el retorno HTTPS del dominio de Cognito terminado en `/oauth2/idpresponse`. La aplicación recibe la sesión OIDC de Cognito y verifica el emisor, sujeto, proveedor Google y correspondencia con el identificador de la identidad federada. La cuenta se identifica mediante la huella de emisor y sujeto. No hay fusión por correo ni permisos administrativos concedidos por dirección de Gmail.

El administrador original se identifica mediante APP_OIDC_SUBJECT. APP_OIDC_ADMIN_SUBJECT admite un segundo sujeto verificado del mismo emisor sin transferirle el historial heredado. Ambos están protegidos frente al cambio de perfil. En la barra lateral, Administración abre cuatro pestañas. Costes por usuario muestra los importes de hoy y del mes, incluidas las reservas y las cuentas sin cargos. Las cifras se toman de una misma instantánea de PostgreSQL, usando la fecha de cada cargo en UTC. El identificador abreviado distingue cuentas con el mismo alias. El selector mensual o diario muestra consultas admitidas, imágenes y USD por consulta. Se agregan turnos y cargos por separado para evitar multiplicar las imágenes por las llamadas. La media divide el gasto del periodo entre las consultas con cuota contabilizada y queda vacía cuando no hay ninguna. En Límites se guardan importes globales y cuotas de ambos perfiles. En Cuentas se busca por alias o correo y se marca o desmarca Colaborador o Suspender acceso. Las cuentas aparecen al acceder al asistente. En Actividad mensual se muestran agregados por juego. Ninguna asignación de colaborador concede permisos administrativos.

| Perfil | Consultas por día | Imágenes por día | Turnos por minuto | Voz |
|---|---:|---:|---:|---|
| Usuario | 10 | 3 | 3 | No |
| Colaborador | 50 | 15 | 8 | No |
| Administrador | Sin cuota personal | Sin cuota personal | Sin cuota personal | Sí |

Las cuotas diarias se renuevan a las 00:00 UTC. El minuto es móvil. La comprobación ocurre en el servidor antes de persistir adjuntos. Se cuenta cada envío admitido, incluso si falla después. La selección de opciones continúa el turno y consume frecuencia y presupuesto. Las fichas directas reconocidas por el router, por ejemplo `/carta swu Darth Vader`, no descuentan consulta a usuarios y colaboradores y no permiten inferencia durante ese envío. Hay un máximo por envío de 4.000 caracteres y cinco imágenes de hasta 10 MB cada una. La investigación externa queda deshabilitada en web al carecer de un coste máximo por petición.

El botón Continuar con Google usa el cliente de Cognito existente con el parámetro identity_provider=Google. Streamlit gestiona el estado, el nonce y la devolución del código. La opción de contraseña conserva la pantalla gestionada de Cognito. El arranque del contenedor crea la configuración de los dos métodos en memoria temporal privada sin modificar el montaje de secretos.

## Control económico

El presupuesto inicial es de 2 USD por día y 30 USD por mes natural UTC para todos, incluido el administrador. Cero bloquea nuevas llamadas. Los cambios no anulan llamadas ya admitidas. La fila de cuenta serializa las admisiones concurrentes y la fila de presupuesto serializa las reservas globales en PostgreSQL. Las reservas se asignan por inicio de llamada y se incluyen en el saldo antes de invocar el SDK, también en reintentos. Si falla el proveedor o falta el uso, se conserva la reserva. Si falla el control no se autoriza el gasto.

`presupuesto.py` lleva precios de protección en USD por millón de tokens, independientes de Langfuse y de tarifas.json. Gemini 3.5 Flash usa 1,65 de entrada y 9,90 de salida, incluido razonamiento, frente a 1,50 y 9 en global estándar. Embedding usa 0,20 y Flash Lite TTS 1 y 12. Revisar periódicamente los [precios de Vertex](https://cloud.google.com/model-garden/pricing). Modelos desconocidos se rechazan. Se estima la reserva con bytes de texto, margen, asignación multimedia y máxima salida. Es una protección de aplicación, no una garantía de factura. Las diferencias de tokenización, cambios tarifarios, impuestos, infraestructura, servicios externos y consumos fuera de esta web no están cubiertos.

## Reproducción y privacidad

1. Ejecutar `despliegue/fase13.sql` con el propietario de memoria. Dar al rol web USAGE en control_tcg, SELECT e UPDATE en perfiles y limites, SELECT, INSERT e UPDATE en cuentas, turnos y cargos. El lector del corpus no necesita permisos adicionales.
2. En la pila existente conservar OIDC, el cliente local, el emisor y los sujetos. Crear un cliente web de Google externo con solo la URL de retorno de Cognito. No guardar su JSON en Git. Ejecutar `python despliegue/google_cognito.py RUTA_JSON --perfil PERFIL --pila PILA --region REGION`. El script valida el retorno y preserva la configuración del cliente. El proveedor es una configuración externa a la plantilla de infraestructura y debe verificarse después de cambiar la pila.
3. Configurar la página inicial y su política pública en `/?privacidad=1`. Revisar el estado de publicación en Google Auth Platform. Para retirar el acceso de nuevas sesiones federadas quitar Google de los proveedores del cliente conservando COGNITO. Las sesiones vigentes pueden requerir suspensión adicional.
4. La aplicación pide aceptación previa, permite borrar hilos y facilita un contacto de soporte para bajas. Los registros de uso no incluyen preguntas ni respuestas. Se desactiva Langfuse para los dos perfiles públicos. El modo local es solo para desarrollo privado.

## Validación

El ensayo aislado de PostgreSQL con cuatro admisiones simultáneas y una sola consulta disponible aceptó una. Con cuatro reservas de 600 microdólares y 1000 disponibles se autorizó una. También se probaron el límite mensual, el cambio de perfil, suspensión y el presupuesto compartido por administración. El esquema efímero se retiró al terminar.

La versión 3b8fe0ebacd0924b superó 463 pruebas locales y CI. En producción, el propietario vio los límites 2 y 30, el panel y el selector de voz. Una pregunta sobre la mano inicial de SWU respondió seis cartas con dos fuentes en 7596 ms de grafo, con 4324 tokens y 8128 microdólares de consumo protegido. Son datos de un turno, no una media ni una factura.

### Comprobación final en AWS

La [integración continua](https://github.com/Janunezmendoza1980/agente-tcg-entrega/actions/runs/52630659875) y el [despliegue](https://github.com/Janunezmendoza1980/agente-tcg-entrega/actions/runs/52630826182) del commit d79ff7c6 terminaron correctamente. La web mostró la versión 50dc17808c6ebec0. Se observó un 504 transitorio durante la sustitución del contenedor. Tras la recuperación se verificaron la [política pública](https://d3q15r9f33zw25.cloudfront.net/?privacidad=1) y el cierre de sesión.

Google Auth Platform quedó en producción para público externo, en un proyecto de acceso separado de Vertex. Cognito mostró las dos opciones. Se inició sesión real con la cuenta de soporte como usuario estándar. El historial inicial estaba vacío y no aparecían administración, micrófono ni respuesta en audio. La cuenta permaneció como usuario.

| Turno de usuario | Duración del grafo | Llamadas | Tokens | USD de protección | Consultas usadas |
|---|---:|---:|---:|---:|---:|
| Ficha SOR 001, Director Krennic | 2,403 s | 0 | 0 | 0 | 0/10 |
| Mano inicial de SWU, seis cartas y dos fuentes | 6,353 s | 4 | 5.829 | 0,011296 | 1/10 |

El ensayo de Streamlit AppTest con PostgreSQL aislado guardó un presupuesto diario de 0,85 y límites de 7 y 40 consultas. Al marcar y desmarcar Colaborador la primera cuenta pasó de 7 a 40 y volvió a 7. La segunda conservó 7. Se retiró el esquema de ensayo. Producción mantiene los valores iniciales.

## Dominio de acceso de JudgeCall

La aplicación usa https://judgecall.app/ y el cliente de Cognito acepta /oauth2callback y la salida a la raíz. El dominio personalizado auth.judgecall.app usa un certificado ACM en us-east-1 y un CNAME a la distribución gestionada por Cognito. No sustituir el ALIAS de la web. Conservar los CNAME de validación y el TXT de Search Console.

Google redirige a https://auth.judgecall.app/oauth2/idpresponse. Durante la transición se admite también el retorno del prefijo original de Cognito. El emisor OIDC sigue siendo el del grupo original para preservar las identidades. El descubrimiento publica los nuevos endpoints. Tras modificar el dominio, reiniciar la aplicación para renovar la caché. El cierre usa logout_uri y devuelve al usuario a https://judgecall.app/.

Estos ajustes de dominio se aplicaron sobre la pila existente. Antes de recrearla o actualizar sus clientes, cotejar la plantilla con la configuración activa para conservar los alias, los retornos y Google. La verificación de propiedad en Search Console y la revisión de marca OAuth son independientes.

### Portada y privacidad públicas

El contenedor OIDC ejecuta web_jc.py con st.App. El middleware de publico_jc.py devuelve HTML sin JavaScript en / para visitantes y en /?privacidad=1 para cualquier sesión. El parámetro lang=en cambia el idioma. Las rutas /entrar/google y /entrar/local generan el enlace firmado de Streamlit para el proveedor elegido. La cookie solo determina la vista inicial. Streamlit y Cognito verifican la identidad y el chat sigue requiriendo autorización. Los enlaces a hilos y /?acceso=1 abren el flujo original. Probar los dos proveedores, la carga de sesión y el cierre al actualizar Streamlit.
