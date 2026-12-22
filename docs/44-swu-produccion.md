# Fase 8 · Despliegue de Star Wars Unlimited en AWS

## Alcance del cambio

Se incorpora el inventario a la aplicación de reglas. El código utiliza un MCP de solo lectura para recuperar fichas de Neon. La interfaz presenta el texto español disponible, la imagen del CDN, los selectores de cartas ambiguas y las aclaraciones. Las consultas sobre una misma carta pueden continuar en el hilo. Se mantienen los reglamentos y la banlist existentes, Cognito, la lista de acceso, los secretos de ejecución y la identidad federada para Vertex. Se conserva Gemini 3.5 Flash con el nivel de razonamiento mínimo.

La actualización semanal de la fase 7 es una tarea local independiente. Ni el arranque del contenedor ni la ejecución de GitHub Actions vuelven a importar el catálogo. En una instalación nueva se debe preparar el esquema de cartas y la tabla de reimpresiones antes de servir búsquedas. El proyecto de entrega ya dispone del inventario de 2.560 identidades.

## Trazabilidad de la primera publicación

| Control | Evidencia |
|---|---|
| Código de la versión | [86550e2](https://github.com/Janunezmendoza1980/agente-tcg-entrega/commit/86550e268129676b27a5d1b3299401a985c8cba7) |
| Integración continua | [Pruebas 51062093408](https://github.com/Janunezmendoza1980/agente-tcg-entrega/actions/runs/51062093408) · 310 aprobadas en 12,88 s en GitHub. Las mismas 310 pasaron en local |
| Entrega continua | [Despliegue AWS 51062323769](https://github.com/Janunezmendoza1980/agente-tcg-entrega/actions/runs/51062323769) |
| Etiqueta de ECR | `sha-86550e268129676b27a5d1b3299401a985c8cba7` |
| Digest registrado al publicar | `sha256:dcde5e7e28bad48e5784f051e4a5c3a3c53243eed8cee1dd2d7a2a2266877dad` |
| Versión de archivos | `7b26ad71beeb3fed` |

La [acción de entrega](../.github/workflows/deploy.yml) comprueba el SHA vigente de main, obtiene credenciales temporales por OIDC, publica en el registro privado, actualiza el servicio en EC2 mediante SSM y comprueba la salud local y pública. [version_app.py](../version_app.py) calcula un identificador breve a partir de los módulos, datos, recursos visuales y configuración pública. Se puede comparar el resultado de `python version_app.py` desde el código del commit con el texto de Ajustes tras iniciar sesión. La huella identifica los archivos de aplicación. El digest de ECR identifica la imagen de contenedor completa.

## Lectura del inventario

La primera prueba autenticada encontró una diferencia que el control de salud HTTP no detecta. El rol de consulta de producción tenía acceso al reglamento y a la banlist, pero las tablas de SWU se habían creado después. Se concedió únicamente SELECT sobre las cinco tablas de inventario al mismo rol. Se verificó la ausencia de INSERT, UPDATE, DELETE y TRUNCATE. No se modificaron los permisos del historial ni las identidades autorizadas. Tras el despliegue se comprobaron 2.560 cartas con claves únicas, 5.120 textos y 1.774 notas.

Para instalaciones futuras, después de preparar las tablas de [mantenimiento](40-swu-mantenimiento.md), identificar el rol de corpus previamente creado por `despliegue/preparar_neon.py`. Verificar que ya es el lector de las tres tablas de reglamentos y banlist. Ejecutar esta concesión con el propietario y la variable de psql `rol_lectura` fijada a ese identificador. No volver a crear las cuentas.

```sql
GRANT SELECT ON public.swu_carta, public.swu_texto, public.swu_aspecto,
    public.swu_nota, public.swu_referencia TO :"rol_lectura";
```

## Corrección de la galería

El primer acceso autenticado confirmó en Ajustes la versión `7b26ad71beeb3fed`. Tras habilitar el permiso de lectura, la web recuperó la ficha HMW-068, pero la galería solo admitía el CDN histórico. En ese primer seguimiento Langfuse registró un HTTP 504 de Vertex en el router. La respuesta solicitó una reformulación. Este incidente se registra por separado de la reserva de evaluación.

La corrección admite también la ruta de imágenes de cartas del CDN de Asmodee y comprueba la paridad de la lista permitida con el MCP. No cambia el modelo, la lógica de decisión, el inventario ni la autenticación.

| Control | Evidencia |
|---|---|
| Revisión de código | [7c45075](https://github.com/Janunezmendoza1980/agente-tcg-entrega/commit/7c450751a903dce40fc550919dd9e85ad5576894) |
| CI | [Pruebas 51063579819](https://github.com/Janunezmendoza1980/agente-tcg-entrega/actions/runs/51063579819) · 311 aprobadas en 11,80 s en GitHub y 311 aprobadas en local |
| CD | [Despliegue AWS 51063749144](https://github.com/Janunezmendoza1980/agente-tcg-entrega/actions/runs/51063749144) |
| Etiqueta de ECR | `sha-7c450751a903dce40fc550919dd9e85ad5576894` |
| Versión de archivos | `7ad1e55dc56b3535` |
| Digest publicado y activo | `sha256:ab4c65473150fac6812873a02cf0a71d801490873b1b781f0f28f5b342674932` |

El CD terminó correctamente. Una comprobación posterior mediante SSM verificó en el contenedor en ejecución la misma etiqueta y el mismo digest que en el registro de GitHub. El identificador de los archivos coincidió en la exportación del commit, EC2 y Ajustes. Se confirmaron el modo OIDC, Vertex con Gemini 3.5 Flash para texto y multimodal, la investigación opcional desactivada y la salud del servicio. Queda encendida la instancia que ya estaba en funcionamiento.

## Pruebas funcionales del 22 de diciembre de 2026

Se utilizó la [web de producción](https://d3q15r9f33zw25.cloudfront.net/) en sesiones de navegador aisladas con la cuenta de demostración existente. Las pruebas crearon conversaciones nuevas y terminaron con cierre de sesión. Se conservaron las conversaciones previas. Las capturas, los identificadores de sesión y los accesos quedan fuera del repositorio.

| Recorrido | Resultado |
|---|---|
| Acceso | Se mostró la pantalla pública, se completó el inicio de sesión en Cognito y se comprobó la versión visible de la aplicación |
| Ficha por título | «Ficha SWU Comandos imperiales» devolvió HMW-068, coste 6, poder 4, vida 4 y una aclaración |
| Imagen | El navegador cargó el anverso español del CDN de Asmodee con dimensiones naturales de 716 × 1.000 |
| Seguimiento | La consulta sobre derrotar a una unidad que no fuese líder con poder 4 acabó en abstención. La traza mostró enrutamiento, reformulación y tres evaluaciones de fragmentos. La respuesta era deducible de la carta. Queda como falso rechazo |
| Regla independiente | Ante tres daños de combate y una ficha de Escudo sin otros efectos, respondió que la unidad recibe cero daños y el Escudo se derrota. Citó las páginas 38 y 18 del reglamento v9.0 |
| Salida | Se comprobó el regreso al acceso público tras cerrar sesión |

El cambio de galería se verificó sin repetir la reserva ni la importación de cartas. La carpeta de evidencias públicas contiene solo [resultados agregados](evidencias/swu-evaluacion-20261222.json). La revisión de documentación posterior no altera la imagen de aplicación.

## Límites y recuperación

La [evaluación reservada](42-swu-reserva.md) dio un 75 % de respuestas completas según la revisión de IA. La [evaluación visual](43-swu-vision.md) mostró que una lectura equivocada del subtítulo puede impedir el acceso a la ficha correcta. Para comprobar una regla con precisión, conviene identificar la carta mediante su código y confirmar la ficha mostrada. La prueba con fotografías de partida física y la revisión por un experto siguen pendientes.

Si una regresión exige revertir, el último despliegue anterior verificado corresponde a [d7455f3](https://github.com/Janunezmendoza1980/agente-tcg-entrega/actions/runs/49490056922). Antes de restaurarlo, comprobar la disponibilidad de su imagen en ECR y la compatibilidad con el esquema del historial. Conservar Neon, los adjuntos, la autenticación y el catálogo, y repetir la comprobación de salud y el acceso tras el cambio. El procedimiento automático de reversión del servicio y sus límites se describen en [CI/CD](19-ci-cd.md).
