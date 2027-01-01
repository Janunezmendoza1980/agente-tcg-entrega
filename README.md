# Agente conversacional para juegos de cartas

### JudgeCall · fase 20

La web pública admite únicamente Google mediante Cognito. El administrador se identifica por el emisor y `APP_OIDC_ADMIN_SUBJECT`. El propietario histórico solo sirve para aislar registros antiguos. El modo local de desarrollo queda fuera del acceso público. En Cognito el cliente de producción debe conservar sus URL de retorno y admitir solo Google y la renovación de sesión.

Para instalar desde Safari, abre la portada y selecciona Compartir → Añadir a pantalla de inicio. La portada y el chat incluyen el icono de 180 px y el manifiesto. Pendiente de comprobación en un iPhone físico.

Las fichas muestran el catálogo, el nombre y la referencia de la carta. Se ocultan las direcciones técnicas también en el historial.

Proyecto final basado en la práctica 12. Combina un grafo LangGraph, memoria PostgreSQL, recuperación CRAG, una banlist expuesta por MCP, observabilidad en Langfuse y entrada y salida multimodal. La documentación y las evidencias del trabajo están en [`docs/00-hoja-de-ruta.md`](docs/00-hoja-de-ruta.md).

**Estado:** demostración desplegada en [AWS](https://d3q15r9f33zw25.cloudfront.net/) con acceso mediante Cognito. Se han probado inicio y cierre de sesión, una consulta MCP de banlist y una consulta de reglamento. El aislamiento de conversaciones por identidad se ha comprobado con dos cuentas Cognito reales y datos sintéticos. La [fase 13](docs/fase-13.md) incorpora la federación con Google, las cuotas, la voz exclusiva para administración y el presupuesto global de IA. Las credenciales locales son privadas.

La memoria final está disponible en [Markdown](docs/Memoria_proyecto_final.md) y [PDF](docs/Memoria_proyecto_final.pdf), con arquitectura, evaluación, costes y limitaciones.

JudgeCall utiliza una cabecera fija adaptable, un búho naranja como favicon e identificador de las respuestas y un fondo azul oscuro. Las conclusiones se destacan en naranja. La identidad visual se define en `marca_judgecall.py` y `assets/judgecall.css`. Se mantienen los identificadores técnicos de autenticación y despliegue. Riftbound todavía no dispone de reglamento indexado en esta versión.

## Star Wars Unlimited

Para probar la [ruta de torneos y conducta](docs/50-swu-eventos.md), pregunta **En SWU, ¿cómo puedo apelar la decisión de un juez de mesa?** o **¿Qué plazo tengo para recurrir una suspensión de SWU?**. La aplicación cita los apartados de la guía de eventos o del código de conducta correspondientes.

La [fase 11](docs/49-rag-documental.md) incorpora la búsqueda por regla, con continuaciones y excepciones. En la reserva nueva pasó de 37 a 39 respuestas completas sobre 40 según revisión de IA. La mediana subió de 9,62 a 10,99 s. [Mediciones](docs/evidencias/rag-fase11.json). En Docker sin el nuevo esquema de Neon, añade `-e RAG_MODO_STAR_WARS_UNLIMITED=actual` para usar el índice anterior.

La [fase 10](docs/47-swu-latencia.md) conserva los 24 aciertos en la reserva nueva y reduce el tiempo medio de 12,38 a 8,31 segundos. La regresión conocida obtuvo 39/40 y la visual 9/9 según revisión de IA. Tras ajustar una aclaración parcial, los dos controles específicos pasaron por separado. Consulta los [resultados agregados](docs/evidencias/swu-fase10.json). Quedan pendientes las fotografías reales y la revisión humana.

La [versión desplegada y verificada](docs/51-swu-latencia.md#verificación-en-producción) es `aaa57bb1af8886ad`. Prueba **En SWU, ¿puedo mirar mis propios recursos boca abajo durante el turno contrario?** y abre «Fuentes consultadas» para ver § 1.7.3. También puedes probar **Ficha SWU Darth Vader**. El chat [baja al final cuando eliges una carta](docs/46-swu-seleccion.md), muestra la etapa de la consulta y presenta el resultado.

La [fase 9](docs/45-swu-precision.md) incorporó los aspectos por cara, la distinción de símbolos repetidos y una corrección con revalidación. Prueba **Ficha SWU TWI-017** y pregunta qué cara permite robar.

La [guía de mantenimiento](docs/40-swu-mantenimiento.md) describe la sincronización. Verifica los [permisos de lectura de SWU](docs/44-swu-produccion.md#lectura-del-inventario) y las dos caras de cada líder nuevo. La [evaluación reservada v1](docs/42-swu-reserva.md) y la [comparación visual inicial](docs/43-swu-vision.md) se conservan como antecedentes.

Escribe **Ficha SWU TWI-001** o **Ficha SWU Nala Se** para recuperar una carta. Con **Ficha SWU Darth Vader** se puede elegir entre las coincidencias. En una foto de mesa el asistente distingue copias y pide aclaración si le falta un dato decisivo para aplicar las reglas.

El [recorrido de la fase 5](docs/35-swu-fase-5.md) describe la lectura de imágenes y el seguimiento por hilo. El [inventario de Neon](docs/36-swu-inventario.md) reúne 2.560 fichas únicas, con los recuentos por colección, las limitaciones de idioma y las comprobaciones del MCP. Esta ampliación es posterior a la entrega académica.

La [fase 6.1](docs/37-swu-evaluacion-independiente.md) define 8 casos de ensayo y 40 reservados para medir la exactitud. Ejecuta `python scripts/dataset_swu.py` para validar el ensayo sin llamar a servicios externos. La reserva se conserva fuera del repositorio.

La [fase 6.2](docs/38-swu-langfuse-ensayo.md) documenta la ejecución de los ocho casos de ensayo en Langfuse, las dos consultas de carta fallidas y cómo verificar las mediciones sin repetir las llamadas al modelo.

La [fase 6.3](docs/39-swu-comparacion-ensayos.md) compara los mismos ocho casos tras las correcciones de búsqueda, aclaraciones de pago y citas del reglamento.

La [fase 7](docs/40-swu-mantenimiento.md) completa la búsqueda en español de las 2.560 cartas, incorpora 154 aclaraciones oficiales y automatiza el mantenimiento de Neon. El [anexo de contraste](docs/41-swu-contraste.md) recoge las 42 diferencias entre fuentes y el valor verificado en cada caso.

## Arquitectura

```text
Navegador ── HTTPS ── CloudFront ── origen VPC ── EC2 / Streamlit
                                                   │
                                      Cognito ── LangGraph
                                                   │
                         ┌─────────────────────────┼──────────────────────┐
                         │                         │                      │
                    CRAG / pgvector          MCP banlist          Modelos Vertex
                         └────────────────── Neon ─┘             identidad federada
                                                   └── Langfuse (opcional)
```

CloudFront termina HTTPS; el tramo hacia el origen utiliza HTTP dentro de la red privada de AWS. La instancia solo acepta el tráfico del grupo administrado de CloudFront y no tiene SSH abierto. Vertex utiliza una cuenta de servicio de Google mediante identidad federada, sin clave privada persistente. Las imágenes y los audios de las conversaciones se guardan en PostgreSQL. El acceso a Neon en la demo usa dos roles limitados y un esquema de memoria independiente.

El router aplica reglas y, si no bastan, clasificación estructurada. El CRAG evalúa fragmentos y valida respuestas contra las fuentes. Se midió un umbral de distancia experimental, pero **no se activa** porque dejó pasar preguntas ficticias; falta una calibración independiente. La banlist es una selección parcial de Magic, Digimon, One Piece y Star Wars Unlimited; una carta no registrada no se considera automáticamente legal y no se modelan las prohibiciones por parejas.

Para preparar la base desde cero y cargar PDF propios, consulta [reproducir el corpus](docs/21-reproducir-corpus.md). La ingesta se ha comprobado con un PDF ficticio y un embedding real en un esquema temporal.

## Instalación local

Requisitos: Python 3.11, PostgreSQL compatible con pgvector y credenciales configuradas para los servicios que se quieran utilizar. Los créditos de AWS, Google Cloud, Neon y Langfuse tienen condiciones independientes.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-verificados.txt
Copy-Item .env.example .env
# Edita .env y prepara la base y el corpus como indica la guía enlazada arriba.
# Después inicia la aplicación; nunca subas .env al repositorio.
.\.venv\Scripts\python.exe -m streamlit run app.py
```

En Linux/macOS, sustituye `.\.venv\Scripts\python.exe` por `.venv/bin/python` y usa `cp .env.example .env`. Por defecto, Streamlit escucha únicamente en `127.0.0.1`; el modo local no autentica y **no debe exponerse a Internet**. Para configurar y comprobar OIDC, consulta [`docs/16-acceso-privacidad-borrado.md`](docs/16-acceso-privacidad-borrado.md). Los reglamentos de origen no están incluidos en una distribución pública de código: deben obtenerse de sus titulares y cargarse en la base siguiendo la documentación del proyecto.

La aplicación emplea `DATABASE_URL` para reglamentos y banlist. `MEMORIA_DATABASE_URL` puede apuntar a otra base o esquema para la memoria; debe tener permisos de creación y escritura. La banlist se inicializa con `python scripts/inicializar_banlist.py`; `--actualizar` aplica únicamente los registros revisados del JSON y no detecta retiradas automáticas. Revisar la fecha y las fuentes antes de ejecutar la actualización.

## Pruebas y evaluación

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

La batería pasó con 311 pruebas en local y se ejecuta en cada push y pull request mediante GitHub Actions. El dataset Langfuse inicial contiene seis casos. Se ha comprobado una consulta real por cada uno de los seis reglamentos indexados, fijando juego y ruta; las respuestas principales coincidieron con las referencias. Digimon dispone de banlist parcial, pero su reglamento no está indexado. Las pruebas, resultados y límites figuran en [`docs/20-comprobacion-entrega.md`](docs/20-comprobacion-entrega.md) y [`docs/10-dataset-langfuse.md`](docs/10-dataset-langfuse.md). Los scripts reales pueden consumir créditos de Vertex y acceder a Neon y Langfuse.

La [comparación de modelos multimodales](docs/23-resultados-comparacion-modelos.md) documenta 86 mediciones de velocidad y calidad, sus datos de prueba sintéticos y la decisión de conservar el modelo desplegado.

La investigación web Deep Research está desactivada por defecto. Sin activación explícita y sin su clave, el grafo devuelve un aviso y no inicia la investigación. Para un entorno controlado, consulta el [control de costes](docs/30-control-coste-investigacion.md); el resto de llamadas e infraestructura pueden generar cargos.

El [funcionamiento de LangGraph](docs/25-langgraph-estado-y-contexto.md) describe sus nodos, campos de estado y recuperación del contexto de cartas de turnos anteriores.

La [protección básica frente a inyección de instrucciones](docs/24-seguridad-prompt-injection.md) detalla las barreras, pruebas y limitaciones; no garantiza bloquear todos los ataques.

## Despliegue, privacidad y costes

La plantilla y scripts de AWS se encuentran en `despliegue/`. La arquitectura, comprobaciones, recursos en las tres plataformas, operaciones y límites están en [`docs/18-despliegue-costes.md`](docs/18-despliegue-costes.md). La instancia, el almacenamiento y otros servicios pueden generar cargos mientras permanezcan activos. No se ha podido verificar el saldo de créditos de AWS porque la política de la organización deniega la consulta.

Como referencia histórica, se consultó para EC2 t3.small Linux en la región elegida un precio de 0,0216 USD/h (0,5184 USD por 24 horas) solo de cómputo, sin almacenamiento, red ni otros servicios. No es una factura ni una garantía del precio actual. Vertex, Neon y Langfuse tienen condiciones y costes propios.

Borrar una conversación en PostgreSQL elimina transaccionalmente su historial, adjuntos y estado del grafo, pero no borra automáticamente trazas en Langfuse, copias de seguridad ni datos retenidos por otros proveedores. Consulta [`docs/16-acceso-privacidad-borrado.md`](docs/16-acceso-privacidad-borrado.md).

## Limitaciones y operación

- La demo requiere una identidad autorizada; el acceso se proporciona por separado.
- Las evaluaciones usan muestras pequeñas y el umbral vectorial experimental no se aplica.
- La banlist no es exhaustiva ni se actualiza automáticamente; las prohibiciones por parejas no están modeladas.
- Vertex puede devolver errores transitorios 504. La reversión de la imagen no deshace migraciones de base de datos.
- La integración y el despliegue continuos funcionan en GitHub y AWS; ver [`docs/19-ci-cd.md`](docs/19-ci-cd.md).
- Para consultar, detener o arrancar la instancia usa `python despliegue/control_demo.py estado`, `detener` o `arrancar`. Detenerla no elimina almacenamiento ni otros recursos facturables; consulta [`docs/18-despliegue-costes.md`](docs/18-despliegue-costes.md).

El modelo generativo y multimodal predeterminado es `gemini-3.5-flash`; la migración y sus límites se documentan en [la evaluación](docs/31-resultados-flash35.md). TTS y embeddings mantienen su configuración.
