# Fase 11 · Reglamento por unidades de significado

**Decisión.** Activar el nuevo índice únicamente para Star Wars Unlimited (SWU). El agente recupera con más frecuencia el pasaje esperado y contestó bien dos preguntas adicionales de la reserva. La mediana de tiempo empeoró. Se mantiene el objetivo de bajar de ocho segundos. La revisión de respuestas la hizo una IA.

[Diseño y criterios](48-modelo-documental-universal.md) · [Mediciones agregadas](evidencias/rag-fase11.json) · [Pruebas](../tests/test_documental.py)

## 11.3 · Persistencia y reversibilidad

El [esquema independiente](../scripts/rag_v2.sql) de Neon separa documentos, fragmentos y relaciones. Una edición puede tener varias revisiones técnicas. Se comparan las huellas del contenido y del paquete completo. Las [vistas](../scripts/rag_v2_lectura.sql) permiten al lector de producción consultar revisiones publicadas y retiradas que estuvieron publicadas. Una consulta nueva exige una única revisión publicada aplicable. El turno en curso conserva la suya.

Se comprobaron en transacciones la inmutabilidad, el rechazo de un manifiesto desactualizado, la espera de un segundo publicador por el bloqueo del juego, el cambio de revisión y la reversión. Se verificaron los privilegios de lectura y la ausencia de permisos de escritura en las vistas. El índice anterior mantiene 2.909 fragmentos, incluidos 303 de SWU. El inventario mantiene 2.560 cartas.

## 11.4 y 11.5 · Extracción y control

El [extractor](../scripts/extraer_documental.py) genera el mismo [contrato](modelo-documental/paquete-v1.schema.json) para los siete documentos. El [validador](../scripts/documental.py) controla origen, orden de padres, claves, páginas, regiones, vigencia, enlaces y revisión. OCR y material visual requieren constancia de revisión humana para su publicación. Los resultados incluyen nodos estructurales. Las cifras de páginas corresponden al contenido procesado.

| Juego | Páginas | Con OCR | Nodos | Enlaces | Uso |
|---|---:|---:|---:|---:|---|
| Star Wars Unlimited | 53 | 0 | 658 | 57 | Piloto v2 |
| Cyberpunk | 51 | 48 | 915 | 30 | Borrador, revisar rótulos |
| Digimon | 49 | 49 | 49 | 0 | Borrador, revisar diagramas y orden de lectura |
| Flesh and Blood | 125 | 0 | 1.767 | 166 | Borrador |
| Disney Lorcana | 56 | 0 | 849 | 78 | Borrador |
| Magic | 313 | 0 | 3.822 | 219 | Borrador |
| One Piece | 28 | 0 | 501 | 0 | Borrador, revisar enlaces |

El OCR local de Windows usó el idioma disponible es-ES incluso en páginas inglesas. En Cyberpunk se reforzó el contraste de etiquetas. La cobertura de páginas no demuestra que todos los símbolos y diagramas sean correctos. Los borradores quedan fuera del índice publicado. Los cinco juegos ya disponibles mantienen su buscador y Digimon sigue fuera. En las sondas de recuperación del índice anterior, los diez resultados de cada juego pertenecían al juego solicitado.

## 11.6 · Piloto SWU

Se usó la edición inglesa 9.0 del proyecto, páginas 4 a 56. Se conservaron texto original, forma normalizada, símbolos, ruta y localizadores. Hay 149 nodos estructurales, 508 de evidencia y uno de apoyo. Se contabilizaron 627 referencias distintas y 18 unidades multipágina. Se vectorizaron 509 unidades con Gemini Embedding 001 a 768 dimensiones, con 49.655 tokens de ingesta. El [importador](../scripts/ingerir_documental.py) reutiliza vectores y detecta paquetes ya procesados.

El paquete contiene 46 remisiones explícitas, un ejemplo, una excepción y nueve remisiones inferidas por discrepancias de numeración y título. Las inferencias quedan fuera de la expansión automática. Se comprobó que la regla de Centinela incorpora la excepción de Saboteador, §§ 7.5.10 y 7.5.11. El vínculo expreso entre esas dos reglas no implica cobertura exhaustiva de todas las excepciones del manual.

## 11.7 y 11.8 · Búsqueda y CRAG

El [recuperador](../rag_documental.py) fija la revisión por turno y limita el piloto al reglamento general inglés de SWU. Combina distancia vectorial y coincidencia léxica, prioriza el número de regla si se indica y reúne continuaciones y excepciones explícitas. Las remisiones ordinarias no arrastran capítulos enteros. Conserva las exclusiones al reformular. La caché incluye la revisión. Si falta una revisión válida el agente se abstiene.

[CRAG](../reglas_crag.py) conserva el orden híbrido, evalúa los bloques vinculados y desduplica las fuentes. El generador y el revisor independiente mantienen el límite de una corrección. La interfaz y la terminal muestran la regla y la página en las fuentes. El texto puede citar solo documento y página. Se conserva la lectura del historial anterior.

## 11.9 · Recuperación

La [comparativa](../scripts/comparar_indices.py) usa 38 preguntas con un pasaje de referencia y deja aparte dos controles. Se compara el mismo vector de consulta en orden alterno. Para cada pregunta se pide cubrir al menos el 90 % de las ventanas de cinco palabras del ancla. MRR es la media del inverso del primer rango que alcanza esa cobertura, con cero si no se alcanza.

| Índice | Entre los 5 primeros | Entre los 10 primeros | MRR | Mediana de búsqueda |
|---|---:|---:|---:|---:|
| Anterior | 18/38 | 23/38 | 0,2864 | 46,5 ms |
| Nuevo antes de expandir | 30/38 | 33/38 | 0,6032 | Misma consulta |
| Nuevo expandido | 32/38 | 35/38 | 0,6295 | 47,0 ms |

El ancla mide recuperación textual. En R002 se perdió el ancla § 1.2.3 y la respuesta fue correcta con evidencia alternativa. En las cuatro series de texto v2 se cotejaron 197 apariciones de fuentes con su regla y localizadores. Las 159 citas del reglamento coincidieron en documento y paginación con las fuentes del turno, incluidas las seis citas con un intervalo de páginas. Esta comprobación de integridad no evalúa por sí misma la interpretación de cada cita.

## 11.10 · Respuestas, tiempo y coste

Se mantuvieron Gemini 3.5 Flash, el inventario y los criterios por caso. A corresponde a la versión anterior `6f9eddc611a7c464`, B al nuevo índice y C al ajuste posterior de recuento de eventos. Los tiempos se expresan en segundos por caso, incluidos los turnos asociados. Se usaron tres procesos en las series de texto. El p95 se calcula por rango superior. Langfuse contiene las 266 trazas calificadas como revisión de IA bajo `swu_fase11_revision_ia`.

| Serie | Completas | Media | Mediana | p95 | Tokens entrada / salida | USD generativos |
|---|---:|---:|---:|---:|---:|---:|
| A4 · reserva nueva | 37/40 | 10,69 | 9,62 | 17,66 | 229.922 / 10.962 | 0,4435 |
| B4 · reserva nueva | 39/40 | 10,63 | 10,99 | 12,53 | 223.469 / 11.007 | 0,4343 |
| A2 · regresión | 40/40 | 10,12 | 10,43 | 15,55 | 216.107 / 12.218 | 0,4341 |
| B2 · primera pasada | 39/40 | 10,59 | 11,52 | 15,64 | 239.220 / 12.336 | 0,4699 |
| C2 · regresión tras ajuste | 40/40 | 10,08 | 10,57 | 14,91 | 242.740 / 12.493 | 0,4765 |
| A3 · conocida | 24/24 | 9,12 | 8,45 | 14,05 | 112.179 / 6.519 | 0,2269 |
| B3 · conocida | 24/24 | 9,80 | 9,16 | 15,73 | 127.177 / 6.698 | 0,2510 |
| AV · visual | 9/9 | 12,50 | 11,36 | 16,03 | 65.891 / 4.937 | 0,1433 |
| BV · visual | 9/9 | 12,87 | 11,78 | 17,09 | 72.200 / 5.117 | 0,1544 |

- Se cerraron las entradas de la reserva antes de valorar respuestas. Mejoraron los recursos propios boca abajo y los líderes de Twin Suns. Persiste una aclaración innecesaria sobre una carta oculta genérica en R031. La reserva ya se ha utilizado y debe tratarse como conocida en experimentos futuros.
- En la regresión se detectó una interpretación errónea de Peli Motto. Cuando se recupera § 8.8, generación y revisión distinguen el ordinal global del ordinal de los eventos válidos. Se repitieron los 40 casos de regresión. Solo N015 incluía esa sección entre las fuentes de texto de v2. La reserva y la serie visual no se repitieron tras el ajuste.
- Las imágenes son siete cartas y dos composiciones controladas. Siguen pendientes las fotografías reales y la revisión humana.
- Los costes son estimaciones generativas de Langfuse por serie. Quedan fuera los embeddings sin precio y la infraestructura. A4 registró tres intentos fallidos del proveedor. El JSON recoge llamadas, reformulaciones y huellas. No se separaron estadísticamente arranques en frío. La muestra no permite atribuir todas las diferencias al índice ni prometer menor latencia.

## 11.11 · Activación y vuelta atrás

La huella de paquete publicada en Neon es `7fe1f1fdad533a188f42cca93b6f5dbb47093a93c75906f26013ca4ff2949ac5`. El contenedor selecciona `RAG_MODO_STAR_WARS_UNLIMITED=v2`. La ejecución directa de Python usa `actual` por defecto. En una instalación sin el esquema nuevo se debe pasar `-e RAG_MODO_STAR_WARS_UNLIMITED=actual` al contenedor. Para volver al índice anterior basta con fijar esa variable a `actual` y reiniciar la aplicación. Se puede restaurar también la imagen anterior sin retirar el paquete ni modificar cartas, usuarios o conversaciones.

Para reproducir el piloto en una base de pruebas con pgvector y un lector preparado, ejecutar los dos SQL una sola vez dentro de una transacción de propietario. Instalar PyMuPDF en el entorno de ingesta y usar directorios privados fuera del repositorio. La extracción no llama a Vertex. La ingesta sí consume embeddings si no hay caché.

```sh
python scripts/extraer_documental.py ../privado/SWH_Comp_Rules_v9_0.pdf ../privado/swu.json
python scripts/ingerir_documental.py ../privado/swu.json ../privado/SWH_Comp_Rules_v9_0.pdf --ejecutar
```

Antes de publicar, usar `comparacion` y `RAG_REVISION` con la huella verificada en un entorno de ensayo. El [publicador](../scripts/publicar_documental.py) exige el manifiesto activo con `--actual` y el conjunto deseado con `--nueva`. Sin `--ejecutar` revierte la operación. Para la primera publicación el conjunto actual está vacío. El parámetro `--lector` concede lectura en las vistas al rol de aplicación identificado. Mantener fuera del repositorio originales, OCR, vectores, respuestas completas y credenciales.

## Verificación en producción

| Control | Evidencia |
|---|---|
| Código desplegado | [2e8c22b](https://github.com/Janunezmendoza1980/agente-tcg-entrega/commit/2e8c22b71592ddce2eae4305fe4535f9d40c57c2) |
| Pruebas | 416 en local y [416 en Linux en 17,42 s](https://github.com/Janunezmendoza1980/agente-tcg-entrega/actions/runs/51569806897) |
| Despliegue | [GitHub Actions en AWS](https://github.com/Janunezmendoza1980/agente-tcg-entrega/actions/runs/51569973095) |
| Imagen | `sha256:f7041c823bc8de48f7dafe8b9addc8009a09c08aa4926bbeb9a95df4593619be` |
| Versión de aplicación | `1c8f87ea778145b6` en local y en Ajustes de [producción](https://d3q15r9f33zw25.cloudfront.net/) |

CloudFront devolvió HTTP 200 y cuerpo `ok`. Tras iniciar sesión en Edge con Cognito se abrió un hilo y se preguntó si se pueden mirar los recursos propios boca abajo durante el turno rival. La respuesta fue afirmativa, con las reglas § 1.7.3 (página 6) y § 4.5.2 (página 20) visibles en «Fuentes consultadas». Se verificó el cierre de sesión. La espera hasta las fuentes fue de 9,53 segundos en esta consulta aislada, fuera de las series de evaluación.

Se comprobó la reproducibilidad de la extracción con PyMuPDF 2.2. Una nueva ejecución local con el PDF original produjo el mismo paquete de SWU. Las 40 preguntas de la reserva son distintas entre sí y no coinciden literalmente, tras normalizar, con los 44 turnos de v2 ni los 28 de v3. La comparación de respuestas se hizo por series, primero A y después B. Solo la medición específica de recuperación alternó el orden por caso. Se preparó una hoja privada con las 80 respuestas de la reserva en orden aleatorio por pregunta para su futura revisión humana.
