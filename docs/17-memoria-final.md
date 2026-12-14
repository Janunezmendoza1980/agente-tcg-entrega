# Memoria del proyecto final

## Asistente conversacional para juegos de cartas

**Autor:** Janunezmendoza1980. **Fecha:** 14 de diciembre de 2026. **Base:** práctica 12 del curso AI Engineer. **Repositorio:** https://github.com/Janunezmendoza1980/agente-tcg-entrega . **Demo:** https://d3q15r9f33zw25.cloudfront.net/ . El acceso está protegido y se facilita por separado.

## 1. Objetivo y alcance

El proyecto desarrolla un agente que responde preguntas sobre reglamentos y consultas de restricciones de cartas. Se ha conservado la base de la práctica 12 y se han añadido memoria persistente, una herramienta MCP respaldada por PostgreSQL, observabilidad, validación de respuestas, router mixto, aislamiento por usuario y despliegue automatizado en AWS. El alcance incluye el ejercicio básico y el reto avanzado de la sesión 20.

## 2. Arquitectura y flujo

La interfaz Streamlit recibe una pregunta y, opcionalmente, imágenes o audio. Cognito autentica al usuario y el catálogo identifica al propietario mediante emisor y sujeto OIDC. LangGraph dirige el turno. El router aplica primero reglas y utiliza una clasificación estructurada del modelo cuando no son suficientes. Las preguntas de reglamento recorren el CRAG: generan un embedding, recuperan fragmentos en Neon/pgvector, evalúan su relevancia y pueden realizar búsquedas correctivas. Un nodo adicional comprueba la respuesta contra la evidencia. Si no puede validarla por un error técnico, no la presenta como verificada. Las consultas de banlist utilizan una herramienta MCP de solo lectura conectada a tablas PostgreSQL.

La interfaz se ha renovado con un diseño oscuro de estilo torneo y una ilustración original de universos de fantasía, ciencia ficción y cyberpunk. La cabecera es compacta y permanece visible durante la conversación; la barra lateral reúne las conversaciones y sitúa el cierre de sesión al final. Es una imagen decorativa y no representa personajes ni cartas oficiales. Riftbound es una referencia visual solicitada para el diseño, pero su reglamento no está indexado y la ilustración no implica soporte funcional.

La memoria de LangGraph, el historial y los bytes de imágenes y audios se guardan en PostgreSQL. Las operaciones de acceso comprueban el propietario; los medios se entregan en la sesión autorizada. Langfuse registra trazas cuando está habilitado. Los modelos y embeddings usados en las pruebas se ejecutan en Vertex AI.

El acceso público HTTPS termina en CloudFront y se dirige mediante un origen VPC a Streamlit en una instancia EC2 sin SSH público. El tráfico entre CloudFront y el origen utiliza HTTP en la red privada de AWS. La instancia obtiene configuración de Secrets Manager y usa identidad federada para Vertex, sin clave privada persistente de Google. Neon permanece fuera de AWS; se utilizan roles separados para lectura del corpus y para memoria.

## 3. Datos y herramienta MCP

La base contiene seis reglamentos indexados: Cyberpunk TCG, Disney Lorcana, Flesh and Blood, Magic: The Gathering, One Piece y Star Wars: Unlimited. El reglamento de Digimon presente en la práctica no quedó indexado porque no se extrajo texto útil. El repositorio no redistribuye los PDF: cada persona debe obtener los documentos de sus titulares. Se incluyen herramientas para inicializar una base propia, fragmentar PDF con texto y generar embeddings; se comprobó la ingesta con un PDF ficticio y un esquema temporal de Neon.

La banlist es una selección parcial con referencias oficiales y fecha de consulta. Incluye datos de Magic, Digimon, One Piece y Star Wars: Unlimited. No se actualiza automáticamente y no modela prohibiciones por parejas. La ausencia de una carta se comunica como legalidad desconocida, no como permiso para jugarla.

## 4. Evaluación y resultados

El dataset inicial de Langfuse contiene seis casos de reglas, banlist y ambigüedad. En el experimento inicial la ruta esperada coincidió en 6/6 casos y el nombre de documento esperado apareció en 3/3 casos de reglamento. Estas métricas comprueban señales mecánicas; no miden por sí solas la corrección semántica completa.

Para la entrega se ejecutó una pregunta por cada uno de los seis reglamentos indexados con recuperación y Vertex reales. Las seis respuestas principales coincidieron con las referencias anotadas y fueron marcadas como respaldadas. La ruta y el juego se fijaron para aislar el CRAG; las preguntas ya se habían usado para evaluar la recuperación, por lo que la muestra no es independiente ni representativa. Los tiempos oscilaron entre 33,2 y 120,3 segundos. Hubo errores 504 transitorios y, en un caso, la respuesta advirtió de que no se pudo completar una búsqueda adicional. Los resultados detallados figuran en `20-comprobacion-entrega.md` y en la evidencia JSON correspondiente.

Se midió un umbral vectorial exploratorio de 0,35: en una segunda muestra cuatro de seis preguntas sobre cartas ficticias recuperaron algún candidato dentro de ese umbral. Por ello no se activó como filtro automático; una distancia pequeña no demuestra que un fragmento responda la pregunta. La evaluación semántica y la validación posterior se mantienen separadas.

El aislamiento se probó con la cuenta original y otra cuenta Cognito temporal en sesiones distintas. Cada una vio su propio historial y no pudo abrir por URL la conversación ajena. En ambos sentidos se bloquearon lectura, escritura, borrado y acceso a imagen y audio ajenos sobre datos sintéticos. El control de audio inició la reproducción de un archivo silencioso. Se retiraron cuenta y datos de prueba; se verificó la conservación de la conversación original, sus dos imágenes y 48 checkpoints. Estas pruebas no son una auditoría de seguridad completa.

## 5. Integración y despliegue continuos

GitHub Actions ejecuta pruebas en cada push y pull request. Tras un push a `main` que supera CI, otro flujo autentica en AWS mediante OIDC, construye una imagen etiquetada con el SHA y actualiza la instancia mediante Systems Manager. La confianza IAM restringe el repositorio y la rama. El usuario autorizó expresamente los permisos de Systems Manager, que permiten ejecutar comandos en esa instancia y deben mantenerse protegidos. La canalización y la salud local y pública se han comprobado en ejecuciones reales.

La batería local completa finalizó con 174 pruebas aprobadas; incluye comprobaciones del preparador de documentos y de la interfaz. CI ejecuta la misma batería en Linux.

El reinicio intenta restaurar la imagen anterior si falla la actualización o la salud local; no garantiza recuperación ante una instancia inaccesible ni ante un fallo únicamente de salud pública. Volver a una imagen antigua no revierte la migración de base de datos. El flujo no sustituye una prueba funcional de inicio de sesión y preguntas reales.

## 6. Reproducción, costes y apagado

El README describe instalación, variables de entorno y arranque. `21-reproducir-corpus.md` explica cómo preparar una base pgvector y cargar documentos autorizados. Los secretos se configuran fuera del repositorio. La reproducción exige cuentas, credenciales y acceso a modelos y documentos propios; los resultados pueden diferir por modelo, versión, extracción y fragmentación.

La instancia y otros servicios pueden generar cargos. La consulta del saldo de créditos de AWS fue denegada por una política de organización, por lo que no se puede afirmar que el coste final sea cero. Como referencia histórica documentada durante el proyecto, se consultó un precio de 0,0216 USD/h para una instancia Linux t3.small en la región elegida, sin incluir almacenamiento, red ni otros servicios. Vertex, Neon y Langfuse tienen condiciones y facturación propias.

Con AWS CLI autenticado, `python despliegue/control_demo.py estado` consulta la instancia; las acciones `detener` y `arrancar` controlan exclusivamente la instancia identificada por la pila y su etiqueta. Detenerla reduce el coste de cómputo, pero no elimina EBS, CloudFront, Cognito, ECR, Secrets Manager ni recursos de Google o Neon. La retirada completa requiere revisar los recursos y datos descritos en `18-despliegue-costes.md`.

## 7. Limitaciones

La demo requiere una identidad autorizada y el acceso se proporciona por separado. La banlist es parcial y no se mantiene automáticamente. Digimon no dispone de reglamento indexado. Las muestras de evaluación son pequeñas y el router no se evaluó en la prueba aislada de seis juegos. Pueden producirse errores 504 y latencias elevadas. El borrado en Neon no elimina automáticamente trazas en Langfuse, copias de seguridad ni datos retenidos por otros proveedores. El umbral vectorial, las pruebas bajo carga y una revisión de seguridad más amplia quedan como trabajo futuro.
