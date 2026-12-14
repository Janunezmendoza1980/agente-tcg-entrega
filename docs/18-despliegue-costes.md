# Despliegue AWS y costes

## Resultado comprobado — 14/12/2026

La demostración está desplegada en [su URL HTTPS](https://d3q15r9f33zw25.cloudfront.net/). Las conversaciones se aíslan por identidad OIDC; el acceso se entrega por separado y las credenciales no deben incluirse en la entrega pública. No hay registro público de usuarios. Compartir una misma cuenta equivale a compartir el historial de esa identidad.

Arquitectura: CloudFront ofrece HTTPS y conecta por un origen VPC a una instancia EC2 en `eu-north-1`. El puerto 8501 de EC2 acepta entrada únicamente del grupo de seguridad administrado de CloudFront; no hay puerto SSH abierto. El tráfico entre CloudFront y el origen se realiza por HTTP dentro de la red privada de AWS: no se ha configurado cifrado adicional en ese tramo. Systems Manager administra la instancia. Cognito proporciona autenticación OIDC. Se pueden autorizar identidades adicionales explícitamente; la prueba con dos cuentas y su limpieza se describe en `16-acceso-privacidad-borrado.md`.

La aplicación obtiene un secreto cifrado de AWS Secrets Manager al arrancar; no hay contraseñas en la imagen. ECR aloja imágenes privadas identificadas por el SHA del commit. La instancia usa IMDSv2 y su rol tiene acceso al secreto de esta demo y lectura de la imagen de este repositorio. Vertex se autentica mediante Workload Identity Federation: el proveedor de Google acepta únicamente el rol de esta instancia y permite suplantar una cuenta de servicio dedicada con permisos de usuario de Vertex, sin claves de servicio permanentes. Neon sigue fuera de AWS; se usa un usuario de solo lectura para reglamentos y banlist, y otro usuario limitado a un esquema de memoria independiente.

## Pruebas reales

- Pantalla no autenticada, redirección a Cognito, inicio de sesión y cierre de sesión comprobados en navegador. El cierre requiere una adaptación específica de Streamlit 1.68 para los parámetros de salida de Cognito; existe prueba automatizada y una prueba real.
- Prueba completa desde la web: Ancient Den en Modern se consultó mediante MCP y devolvió la prohibición, fuente y fecha; una consulta sobre la mano inicial de Magic devolvió siete cartas con fuentes del reglamento.
- Desde el contenedor se verificaron MCP/Neon, una llamada mínima a Vertex e identidad federada temporal. La memoria y un adjunto temporal se probaron en el esquema aislado, incluyendo eliminación.
- Langfuse recibió 31 observaciones en dos trazas correspondientes a las consultas de prueba. Se eliminó el hilo de prueba de Neon; las trazas externas se conservan como evidencia y no se borran automáticamente.
- El puerto 8501 no respondió a una conexión directa desde Internet durante la prueba. El servidor respondió en HTTPS a través de CloudFront. Las comprobaciones no sustituyen una auditoría de seguridad.
- Las pruebas y el despliegue continuos se han ejecutado correctamente en GitHub y AWS. Plantilla validada con CloudFormation y cfn-lint. Ver `19-ci-cd.md` para el alcance y las limitaciones.

## Operación y reproducción

La plantilla está en `despliegue/aws.yaml`; `despliegue/publicar_imagen.py` construye y publica una etiqueta en ECR; `despliegue/preparar_neon.py` genera el esquema y los roles con permisos mínimos; `despliegue/crear_secreto.py` guarda o renueva la configuración en Secrets Manager; `despliegue/iniciar_instancia.sh` obtiene los secretos y ejecuta el contenedor sin escribirlos en la imagen. Los scripts de preparación requieren variables y recursos específicos de la cuenta y no deben ejecutarse a ciegas: generan o modifican recursos reales.

La regla de entrada del puerto 8501 se creó después de la pila, cuando CloudFront generó el grupo `CloudFront-VPCOrigins-Service-SG`; al reproducir, hay que añadir al grupo del servidor una regla TCP 8501 cuyo origen sea exclusivamente ese grupo administrado. No abrir el puerto al mundo. El servicio `agente-tcg.service` vuelve a recuperar la configuración y arranca el contenedor tras reiniciar la instancia.

La identidad federada de Google utiliza el pool `tcg-final-aws`, el proveedor `aws-instancia` y la cuenta `tcg-final-vertex`. Antes de borrar la demo hay que revocar sus permisos y retirar o deshabilitar esos recursos de Google, además de gestionar el esquema y los roles de Neon. La pila de CloudFormation no elimina automáticamente el repositorio ECR, los recursos de Google ni los datos externos. No borrar esos datos mientras se necesite conservar la demostración o sus evidencias.

## Costes y créditos

La instancia y otros servicios siguen activos y pueden generar costes. La consulta de créditos `aws billing get-credits` fue denegada por una política de organización (SCP); el saldo, caducidad y servicios cubiertos no están verificados. El Cost Explorer consultado durante el despliegue no mostraba todavía consumo de EC2 ni CloudFront; los datos pueden llegar con retraso y no prueban que el coste sea cero.

El catálogo público de AWS devolvió para una instancia Linux t3.small bajo demanda en Estocolmo 0,0216 USD/hora (fecha efectiva 01/12/2026). Son 0,5184 USD por 24 horas solo de cómputo; se añaden EBS, IPv4, transferencia, Secrets Manager y posibles cargos de otros servicios. Los créditos de AWS no cubren automáticamente Vertex, Gemini API, Neon ni Langfuse. Al terminar la presentación, detener la instancia reduce el coste de cómputo, aunque almacenamiento y otros servicios pueden seguir facturando; eliminar recursos requiere revisar qué datos deben conservarse.

La misma batería se ejecutó dentro de la imagen Linux, sin acceso a red externa: **161 pruebas aprobadas**. Esta ejecución reproduce el entorno de contenedor y no equivale a una ejecución remota de GitHub Actions.

Para reproducir la regla privada una vez creado el origen VPC y su grupo administrado, ejecutar `python despliegue/autorizar_origen.py --profile <perfil> --region <región> --stack <pila>`. El script comprueba si la regla ya existe antes de añadirla y se detiene si no encuentra exactamente un grupo administrado.

Desde el entorno local con AWS CLI autenticado se puede consultar el estado o detener y arrancar exclusivamente la instancia de esta pila:

```powershell
python despliegue/control_demo.py estado
python despliegue/control_demo.py detener
python despliegue/control_demo.py arrancar
```

Detener EC2 no elimina EBS, Secrets Manager, ECR, CloudFront, Cognito, Google ni Neon; algunos pueden seguir facturando. El script comprueba la etiqueta de proyecto y no borra datos. El 14/12/2026 se detuvo y arrancó la instancia de prueba; el servicio volvió a estar activo y la URL HTTPS respondió correctamente. La instancia se dejó encendida al terminar la comprobación.

Identificadores de la demo para una futura retirada controlada: esquema Neon `tcg_demo_9fc044d7`, rol de memoria `tcg_memoria_9fc044d7` y rol de lectura `tcg_lectura_9fc044d7`. Contienen o permiten acceder a datos de la demo; no deben eliminarse hasta que se decida conservar o borrar esos datos. La retirada de roles requiere revocar primero sus permisos y dependencias.

En la versión v6 se comprobaron 163 pruebas en Windows y en el contenedor Linux. El grafo desplegado resolvió con MCP una pregunta de prueba sobre Triple Dark Raid; se cerró su hilo temporal. La memoria usa un pool que reemplaza conexiones cerradas por Neon.

La versión v7 añade un reintento limitado de la validación tras fallos transitorios. En Windows y en el contenedor Linux pasaron 167 pruebas.
