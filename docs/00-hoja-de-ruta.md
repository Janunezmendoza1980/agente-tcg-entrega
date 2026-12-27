# Proyecto final: agente de reglas de juegos de cartas

## Modelo documental multijuego

La [ampliación de torneos y conducta](50-swu-eventos.md) incorpora la guía oficial de eventos y el código de conducta de FFG, con [ensayos de la ruta de juego organizado](evidencias/eventos-swu.json).

La [fase 11.2](48-modelo-documental-universal.md) define las tres tablas comunes, la vigencia, la recuperación y la migración reversible. Incluye el [contrato JSON](modelo-documental/paquete-v1.schema.json) y un [ejemplo ficticio](modelo-documental/ejemplo-v1.json).

Las [fases 11.3 a 11.11](49-rag-documental.md) implementan el modelo y evalúan el piloto SWU. Consulta las [mediciones de recuperación y respuesta](evidencias/rag-fase11.json) y el procedimiento de reversión.

## Ampliación posterior a la entrega · Star Wars Unlimited

- [Fase 10, latencia, precisión y reserva v3](47-swu-latencia.md) y [mediciones agregadas](evidencias/swu-fase10.json).
- [Selección de carta y regresiones anteriores](46-swu-seleccion.md).
- [Catálogo bilingüe y actualización](40-swu-mantenimiento.md) y [contraste de fuentes](41-swu-contraste.md).
- [Evaluación reservada](42-swu-reserva.md) y [evaluación visual emparejada](43-swu-vision.md) con sus [métricas](evidencias/swu-evaluacion-20261222.json).
- [Despliegue, pruebas autenticadas y recuperación de fase 8](44-swu-produccion.md).
- [Fase 9 con aspectos por cara, precisión, reserva v2 y despliegue](45-swu-precision.md) y [mediciones](evidencias/swu-fase9.json).

## Objetivo

Evolucionar la práctica 12 hasta cumplir el ejercicio básico y el reto de la sesión 20. El dominio inicial es la consulta de reglamentos y legalidad de cartas. Se conservará una explicación de las decisiones, pruebas, resultados y limitaciones para preparar la memoria final.

## Decisiones iniciales

- Plataforma objetivo de despliegue: **AWS**, elegida por el alumno. Los créditos disponibles y sus condiciones concretas están pendientes de comprobar.
- PostgreSQL en Neon: aprovechar la base existente para el corpus y estudiar una tabla separada para las restricciones de cartas. La herramienta MCP consultará esas restricciones; la simple presencia de PostgreSQL no sustituye al protocolo MCP.
- Alcance: ejercicio básico y reto avanzado.
- Juegos: conservar los disponibles y comprobar cuáles funcionan antes de fijar la cobertura de la entrega.
- Base: copia de la práctica 12. La carpeta original no se modifica.
- Modelos y datos: la base existente usa Gemini y PostgreSQL con pgvector. Su uso final y coste quedan pendientes de evaluación. Desplegar en AWS no implica que los créditos de AWS cubran servicios de Google o Neon.
- No se han copiado credenciales, conversaciones ni resultados privados de la práctica original. La copia contiene documentación, código, pruebas y archivos de entrada de ejemplo.

## Orden de trabajo

1. **Base reproducible:** inventario, entorno aislado, configuración sin secretos y pruebas iniciales.
2. **Alcance funcional y datos:** concretar juegos, documentos y preguntas de evaluación; confirmar fuentes y disponibilidad de la base de datos.
3. **Memoria PostgreSQL:** sustituir el checkpointer SQLite por PostgreSQL y verificar continuidad y aislamiento de conversaciones.
4. **RAG y CRAG:** evaluar recuperación con preguntas y casos sin respuesta; justificar criterios de relevancia y añadir validación de la respuesta generada contra las fuentes.
5. **Herramienta MCP:** definir una herramienta útil para el dominio, exponerla por MCP e integrarla en el grafo.
6. **Router mixto:** reglas explícitas y clasificación estructurada como alternativa; probar las rutas y sus límites.
7. **Observabilidad y evaluación:** integrar LangFuse con una traza por mensaje y preparar al menos cinco preguntas de evaluación.
8. **Calidad y entrega:** pruebas automatizadas, control de secretos, CI y documentación para reproducir.
9. **Despliegue AWS:** seleccionar servicios tras revisar recursos, créditos y costes; desplegar y verificar una demo accesible.
10. **Memoria final:** describir arquitectura, desarrollo, evidencias, resultados, costes, límites y apagado de recursos.

El orden podrá ajustarse si una dependencia técnica lo requiere. La implementación de cada punto se contrastará con el enunciado antes de considerarla terminada.

## Estado inicial

- Existe un grafo LangGraph, interfaz Streamlit, CRAG con pgvector, memoria local SQLite, herramienta de banlist, tratamiento multimodal y pruebas.
- Falta comprobar el comportamiento real en esta copia y la conexión a los servicios externos. La documentación anterior no constituye prueba de una ejecución actual.
- Pendientes identificados: memoria PostgreSQL, MCP, LangFuse, CI, despliegue, evaluación y componentes adicionales del reto.
- El proyecto incluye funcionalidades multimodales e investigación que exceden el mínimo de la sesión 20. Su inclusión final se decidirá según utilidad, funcionamiento y coste.

## Registro de cambios

| Fecha | Paso | Resultado |
| --- | --- | --- |
| 2026-12-13 | Preparación | Copia inicial de práctica 12 y hoja de ruta. AWS y reto avanzado elegidos. |
| 2026-12-13 | Alcance | Se decide conservar los juegos disponibles y verificar su funcionamiento. |
| 2026-12-13 | Entorno base | Python 3.11 con dependencias locales; 74 pruebas aprobadas. Instalación limpia, prueba HTTP e interfaz pendientes; ver `01-entorno-base.md`. |
| 2026-12-13 | Entorno base | Instalación limpia con versiones fijadas y 93 pruebas aprobadas; ver límites y resultado previo sensible al tiempo en `01-entorno-base.md`. |
| 2026-12-13 | Documentos | Inventario inicial de PDF. La consulta de solo lectura a PostgreSQL agotó el tiempo de conexión; no se puede confirmar su contenido. |
| 2026-12-13 | Documentos | Confirmada mediante consulta de solo lectura la presencia de seis juegos en Neon; recuperados los PDF de Star Wars y Cyberpunk. Se identificó un parámetro de inicio incompatible con el pool de Neon. |
| 2026-12-13 | Memoria PostgreSQL | Checkpointer de LangGraph integrado en CLI y Streamlit. Persistencia y aislamiento comprobados en Neon con hilos de prueba eliminados; catálogo web local pendiente antes del despliegue. |
| 2026-12-13 | RAG y CRAG | Ocho consultas iniciales ejecutadas en Neon y Vertex. Se documentan resultados, latencia y límites; quedan calibración y validación posterior de la respuesta. |
| 2026-12-13 | Banlist y MCP | Tablas creadas en Neon, cuatro restricciones iniciales; consultas por MCP stdio y HTTP y recorrido con router real verificados. Quedan actualización de datos y despliegue privado. |
| 2026-12-13 | Validación CRAG | Nodo posterior añadido; pruebas simuladas y comprobaciones reales de aceptación y contradicción. El proveedor presentó un 504; permanecen pendientes la evaluación amplia y la latencia. |
| 2026-12-13 | Evaluación de recuperación | 18 consultas, 12 con referencias y 6 ajenas; análisis exploratorio de distancia. No se activa un umbral sin validación independiente. |
| 2026-12-13 | Router mixto | Reglas conservadoras primero y clasificación estructurada como alternativa; errores piden aclaración. Prueba real de los dos caminos y 126 pruebas automáticas aprobadas. |
| 2026-12-13 | LangFuse | Dos trazas reales verificadas: banlist y RAG, con grafo, MCP, recuperación y llamadas al modelo. 129 pruebas locales aprobadas; dataset de evaluación pendiente. |
| 2026-12-13 | Dataset LangFuse | Seis casos y primer experimento registrados. Las rutas esperadas coinciden 6/6 y los nombres de documento 3/3; revisión semántica completa y conjunto independiente pendientes. |
| 2026-12-13 | Interfaz persistente | Catálogo y mensajes nuevos en PostgreSQL; AppTest y prueba real en Neon con reinicio y borrado. Adjuntos, autenticación y borrado transaccional pendientes. |
| 2026-12-13 | Medios persistentes | Imágenes y audio de entrada y salida guardados en PostgreSQL para web y terminal; recuperación, separación por hilo, cascada y rollback probados. Autenticación y política integral de borrado pendientes. |
| 2026-12-13 | Evaluación ampliada | Segundo conjunto de 12 búsquedas: 4/6 preguntas de cartas ficticias pasaron el umbral exploratorio. Validador: 12 pares sencillos correctos; tres consultas completas sin evidencia no inventaron respuesta. |
| 2026-12-14 | Latencia | Reintentos acotados y clasificados, caché de juegos MCP y embeddings correctivos perezosos. Tres consultas repetidas y 154 pruebas aprobadas; falta medición bajo carga. |
| 2026-12-14 | Banlist ampliada | Selección parcial revisada: 27 restricciones para tres juegos, cargadas en Neon y consultadas por MCP; faltan parejas, actualización automática y más cobertura. |
| 2026-12-14 | Privacidad y borrado | Protección OIDC de propietario preparada y bloqueo por configuración incompleta; borrado transaccional en Neon comprobado. Pendientes configuración y prueba OIDC real, trazas y copias externas. |
| 2026-12-14 | Pruebas y CI | 159 pruebas aprobadas; flujo GitHub Actions preparado, sin ejecución remota todavía. |
| 2026-12-14 | Evaluación del validador | 12 casos adicionales: rechazadas 6 citas inventadas y 6 respuestas parcialmente respaldadas; ejemplos derivados y no independientes. |
| 2026-12-14 | Despliegue | Contenedor construido y probado localmente; AWS y Google con sesión. Despliegue pendiente de arquitectura y acceso; saldo de créditos no consultable por SCP. |
| 2026-12-14 | Despliegue AWS | URL HTTPS protegida operativa; Cognito, Neon aislado, MCP y Vertex mediante identidad federada probados de extremo a extremo. 161 pruebas; saldo de créditos no verificable por SCP. |
| 2026-12-14 | Verificacion Linux | 161 pruebas aprobadas dentro del contenedor de despliegue, sin red externa; GitHub Actions remoto pendiente. |
| 2026-12-14 | Preparacion CD | Workflow preparado para desplegar el commit que supera CI mediante OIDC y SSM. Falta repositorio, rol restringido y verificacion remota. |
| 2026-12-14 | Control de costes | Probados detener y arrancar la instancia de la demo; el servicio y la URL HTTPS volvieron a responder. Otros recursos siguen activos. |
| 2026-12-14 | Reconexión | Corregida conexión de memoria persistente cerrada mediante pool con comprobación; reconexión y lectura de hilo existente verificadas en Neon y AWS. Añadido Triple Dark Raid en Premier con la salvedad de rotación. |
| 2026-12-14 | Validador | Un 504 de Vertex en una traza real motivó permitir un reintento transitorio, distinguir fallos técnicos y anotar el código en Langfuse. |
| 2026-12-14 | Aislamiento | Aislamiento por propietario implementado y comprobado con dos identidades y un esquema temporal en Neon. Pendientes despliegue, migración real y prueba de navegador con dos usuarios. |
| 2026-12-14 | CI/CD | Repositorio privado creado y primera ejecución de CI aprobada en GitHub. Proveedor OIDC y rol de confianza creados; CD sin activar tras rechazo automático de la política SSM privilegiada. |
| 2026-12-14 | CI/CD y aislamiento | Tras autorización expresa, CD ejecutado correctamente en AWS. Migración real conservó una conversación, dos adjuntos y 48 checkpoints; imágenes comprobadas en navegador. Falta probar dos usuarios OIDC reales y audio. |
| 2026-12-14 | Prueba integral de aislamiento | Dos cuentas Cognito reales en sesiones distintas: historial y URL cruzada aislados; lectura, archivos, escritura y borrado cruzados bloqueados en Neon. Control de audio sintético probado. Cuenta y datos temporales retirados; historial original intacto. |
| 2026-12-14 | Comprobación para entrega | Se ejecutó una consulta CRAG por cada uno de los seis reglamentos indexados, fijando juego y ruta. Las respuestas principales coincidieron con las referencias; hubo 504 transitorios y una búsqueda adicional incompleta. Digimon no está indexado como reglamento. Ver `20-comprobacion-entrega.md`. |
| 2026-12-14 | Interfaz | Aplicado el diseño oscuro de torneo y una ilustración original de universos TCG. Vista local comprobada y 172 pruebas aprobadas; la referencia visual a Riftbound no implica que su reglamento esté indexado. |
| 2026-12-14 | Interfaz | Cabecera compacta y fija durante la conversación; barra lateral simplificada y cierre de sesión al final. Vista local y 174 pruebas aprobadas. |
