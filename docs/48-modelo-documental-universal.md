# Modelo documental universal para el asistente TCG

**Fase 11.2 · Especificación 1.0 · Diseño cerrado para implementación**

El asistente podrá responder con una regla, su excepción y la página exacta aunque estén en documentos distintos. Cada respuesta quedará vinculada a las revisiones concretas que la sustentan. Incorporar un juego nuevo requerirá configurar sus fuentes y comprobar la extracción. El esquema relacional será el mismo para todos.

**Alcance de esta entrega.** Diseño documental, contrato de intercambio y ejemplo ficticio. La aplicación sigue leyendo `documentos_rag`. No se ha ejecutado DDL, cargado documentos, generado vectores ni activado el nuevo recuperador. El inventario de cartas, la banlist MCP, las conversaciones y sus adjuntos mantienen sus propios modelos.

## 1. Decisión y límites

Tres tablas en el futuro esquema `rag_v2` separan el documento publicado, las unidades de evidencia y sus conexiones. Cada documento puede combinar extracción directa, OCR y lectura visual. Cada sección admite una estrategia de corte distinta. La numeración se trata como texto y la jerarquía se reconstruye por relaciones explícitas.

| Necesidad observada en la fase 11.1 | Decisión de diseño |
|---|---|
| 2.909 fragmentos vectorizados en seis juegos. Ninguno tiene sección o regla informada ni atraviesa una página. | Conservar el índice actual para comparar. Recuperar primero la estructura del documento completo y después cortar. |
| SWU tiene reglas que continúan en la página siguiente y símbolos de una fuente especial. | Guardar localizadores por página y una transcripción verificable de los símbolos. |
| Magic combina miles de marcadores, letras y referencias cruzadas. One Piece usa números con guiones y profundidad variable. | Usar una clave interna independiente de la referencia oficial. Conservar puntuación y letras. |
| En Flesh and Blood la página 63 del PDF corresponde a la 58 impresa. | Distinguir posición física y etiqueta impresa. |
| Lorcana incluye un glosario y un historial de modificaciones. | Clasificar cada bloque y excluir el historial de las respuestas sobre reglas vigentes. |
| En Cyberpunk faltan nombres visuales de habilidades. Digimon tiene 49 páginas sin capa textual. | Detectar pérdida visual incluso en páginas con texto. Requerir verificación de toda transcripción decisiva. Digimon permanece fuera del índice hasta superar ese control. |

La auditoría se refiere a los materiales locales y al corpus examinado. Las cifras de [fase 10](47-swu-latencia.md) son la referencia histórica del agente. La precisión y la latencia del modelo documental nuevo se medirán después de implementarlo.

## 2. Estructura común

```mermaid
erDiagram
    DOCUMENTOS ||--o{ FRAGMENTOS : contiene
    FRAGMENTOS o|--o{ FRAGMENTOS : padre
    FRAGMENTOS ||--o{ RELACIONES : origen
    FRAGMENTOS ||--o{ RELACIONES : destino
    DOCUMENTOS {
        uuid id PK
        text juego
        text familia
        text idioma
        text ambito
        text version
        text estado
        date vigente_desde
        date vigente_hasta
    }
    FRAGMENTOS {
        uuid id PK
        uuid documento_id FK
        uuid padre_id FK
        text clave
        text referencia
        text tipo
        jsonb localizadores
        text contenido_normalizado
        vector embedding
    }
    RELACIONES {
        uuid origen_id PK,FK
        uuid destino_id PK,FK
        text tipo PK
        text origen_relacion
        text estado_revision
    }
```

**Cómo leer el diagrama.** Una regla pertenece a una revisión de documento y puede tener un único padre y cualquier número de hijos. Una excepción puede afectar a varias reglas sin duplicar su texto. Las conexiones entre documentos se expresan mediante relaciones. El diagrama resume las claves. El diccionario siguiente define los campos y las restricciones completas.

### 2.1. Documentos

Una fila representa un resultado de ingesta de una edición concreta. **Familia** identifica la serie editorial estable, como reglamento general o boletín de erratas. **Versión** reproduce la etiqueta del editor. **Revisión técnica** distingue dos extracciones de la misma edición. Los tres conceptos tienen ciclos de vida distintos.

| Campo | Tipo PostgreSQL | Contrato |
|---|---|---|
| `id` | uuid | Clave primaria inmutable. Se asigna al registrar el paquete y se reutiliza al reanudarlo. |
| `juego`, `familia` | text | Identificadores estables en minúsculas. Se conservan los códigos de juego actuales. Cada serie independiente tiene su propia familia. |
| `tipo` | text | `reglamento`, `guia`, `faq`, `errata`, `torneo`, `suplemento` o `glosario`. |
| `nombre`, `idioma`, `ambito` | text | Nombre de cita, etiqueta de idioma y ámbito de aplicación. `general` es el ámbito común. Un formato específico se añade solo cuando procede. |
| `version` | text opcional | Edición oficial literal. Si falta, se identifica mediante la huella y se señala como edición sin etiqueta. No se ordena alfabéticamente. |
| `fuente`, `sha256_archivo` | text | URL pública estable o identificador opaco del archivo autorizado y SHA-256 de los bytes. Se excluyen secretos, rutas personales y enlaces firmados. |
| `perfil_ingesta`, `sha256_contenido`, `sha256_paquete` | text | Versión del extractor, normalizador y reglas de corte, y huellas del contenido estructurado sin y con enlaces antes de generar vectores. |
| `modelo_embedding`, `dimensiones` | text, integer | En el piloto, `gemini-embedding-001` y 768. Los espacios vectoriales incompatibles quedan separados. |
| `vigente_desde`, `vigente_hasta` | date opcional | Fechas oficiales. Inicio incluido y fin excluido. Un valor desconocido nunca se rellena con la fecha de descarga. |
| `estado` | text | `preparacion`, `verificado`, `publicado`, `retirado` o `rechazado`. |
| `creado_en`, `publicado_en`, `retirado_en` | timestamptz | Instantes técnicos en UTC. Los dos últimos son opcionales hasta la transición correspondiente. |
| `metadatos` | jsonb | Objeto de vocabulario cerrado. Incluye la autoridad de la fuente, el total de páginas y la evidencia de vigencia cuando falta la fecha. |

La clave de serie es `(juego, familia, idioma, ambito)`. Una familia de boletines acumulativos que sigan vigentes simultáneamente debe separar cada boletín independiente con una clave editorial propia. El juego y el idioma nunca se deducen del nombre del fichero.

**Idempotencia.** Restricción única sobre la clave de serie más `sha256_paquete`. Una reanudación con los mismos datos recupera los mismos identificadores. Cambiar una transcripción, un enlace o un perfil genera otra revisión. El importador calcula las huellas en dos pasos.

1. `sha256_contenido` identifica la serie, edición, vigencia, huella del archivo, metadatos editoriales y bloques con sus claves y localizadores. Se excluyen las relaciones, el perfil técnico y los estados de revisión. Así funcionan las referencias recíprocas entre dos documentos.
2. `sha256_paquete` cubre el paquete entero, con el perfil técnico y las relaciones salientes. Un destino interno se identifica por su clave local. Un destino externo especifica serie, huella de contenido y clave del bloque. En el conjunto a publicar debe haber un solo destino aplicable. La relación se guarda con su UUID exacto. Si cambia el UUID de destino sin cambiar su contenido, se incrementa la revisión de vinculación del perfil del documento de origen y se conserva la revisión anterior.

Ambos cálculos usan JSON canónico en UTF-8, cadenas NFC y claves de objeto ordenadas, sin espacios de presentación. Los bloques se ordenan por posición y las relaciones por origen, tipo y destino serializado. Se excluyen UUID internos, fechas de proceso, campos de publicación, vectores y la huella calculada. La ingesta coteja los bytes del archivo con su huella declarada antes de confiar en el paquete.

### 2.2. Fragmentos

El árbol admite nodos estructurales, unidades de búsqueda y bloques auxiliares. Un nodo estructural guarda título y posición. El texto extenso se conserva una vez en los hijos. El recuperador reconstruye el contexto con los bloques necesarios.

| Campo | Tipo PostgreSQL | Contrato |
|---|---|---|
| `id`, `documento_id` | uuid | Clave primaria y clave externa a la revisión. |
| `clave`, `orden` | text, integer | Identificador local y posición positiva en orden de lectura, ambos únicos dentro de la revisión. El orden puede cambiar entre revisiones. |
| `padre_id` | uuid opcional | Padre de la misma revisión. Nulo en las raíces. Se impiden ciclos y padres de otro documento. |
| `tipo` | text | `seccion`, `regla`, `definicion`, `paso`, `excepcion`, `ejemplo`, `pregunta`, `respuesta`, `correccion`, `figura`, `indice`, `historial` o `credito`. |
| `titulo`, `referencia` | text opcional | Título y referencia oficial literal, por ejemplo `702.9b` o `6-6-1-1-1.`. El título es obligatorio en nodos estructurales. La referencia puede repetirse en secciones distintas. |
| `uso` | text | `estructura` para navegar, `evidencia` para respaldar, `apoyo` para ampliar y `excluido` para contenido administrativo. |
| `contenido_original`, `contenido_normalizado` | text opcional | Transcripción fiel y versión limpia. Ambos se exigen para evidencia y apoyo. El original visual sigue siendo el PDF localizado. Se conserva el registro de sustituciones. |
| `pagina_inicio`, `pagina_fin` | integer opcional | Páginas físicas del PDF desde 1, calculadas del primer y último localizador físico. No se inventan para fuentes web. |
| `localizadores` | jsonb | Lista ordenada de posiciones. Cada elemento de PDF contiene página y opcionalmente etiqueta impresa y rectángulo. Las fuentes web usan ancla. |
| `metodo_extraccion` | text | `texto`, `ocr`, `visual` o `mixto`. Se declara por fragmento. |
| `estado_revision` | text | `pendiente`, `automatico`, `humano` o `rechazado`. Una verificación de IA se registra como automática. |
| `embedding`, `lexico` | vector(768), tsvector | Vector normalizado y términos de búsqueda. Se pueden dejar nulos durante preparación y en nodos de estructura o excluidos. |
| `metadatos` | jsonb | Alias por idioma, transformaciones, observaciones de extracción y marca de revisión visual obligatoria. |

**Localización precisa.** El rectángulo `[x0,y0,x1,y1]` usa coordenadas entre 0 y 1 con origen en la esquina superior izquierda de la página visible tras rotación. Debe cumplirse `x0 < x1` e `y0 < y1`. Una lista conserva varias zonas, páginas discontinuas y numeración romana. La etiqueta impresa pertenece a cada posición. Nunca se presupone un desplazamiento fijo entre páginas físicas e impresas.

**Integridad del árbol.** La clave externa compuesta `(documento_id, padre_id)` apunta a `(documento_id, id)`, que tendrá restricción única. Se valida en lote que todo nodo llegue a una raíz, que el padre preceda al hijo y que la profundidad no se codifique en columnas. Un documento sin numeración admite varias raíces. Los hijos heredan el camino de títulos para buscar, sin atribuirles referencias oficiales inexistentes.

### 2.3. Relaciones

| Campo | Tipo PostgreSQL | Contrato |
|---|---|---|
| `origen_id`, `destino_id` | uuid | Claves externas a fragmentos. Ambos extremos pertenecen al mismo juego. Se prohíbe enlazar un nodo consigo mismo. |
| `tipo` | text | Parte de la clave primaria junto con ambos extremos. Define el sentido de lectura de la arista. |
| `origen_relacion` | text | `explicita`, `editorial` o `inferida`. Se exige un pasaje verificable para aplicar una corrección. |
| `estado_revision` | text | Mismos valores que el fragmento. Un enlace inferido solo ayuda a encontrar candidatos. |
| `metadatos` | jsonb | Ancla justificativa de origen y condición de aplicación, si existe. |

| Tipo | Dirección almacenada | Uso al recuperar |
|---|---|---|
| `referencia` | Texto que cita → regla citada | Seguir la referencia si afecta a la duda. |
| `excepcion` | Excepción → regla general | Buscar en sentido inverso antes de aplicar la regla. Comprobar condiciones. |
| `ejemplo` | Ejemplo → regla ilustrada | Explicar sin convertir el ejemplo en regla general. |
| `aclaracion` | FAQ o explicación → regla aclarada | Añadir contexto dentro del ámbito aplicable. |
| `correccion` | Errata → pasaje corregido | Aplicar solo al alcance y revisión explícitos. Conservar ambas citas. |
| `sustituye` | Pasaje nuevo → pasaje anterior | Trazabilidad histórica entre revisiones. El destino retirado queda fuera del contexto vigente. |

Las referencias pueden ser recíprocas. La navegación deduplica por UUID. La jerarquía y las sustituciones deben ser acíclicas. Una relación de corrección o sustitución inferida no tiene autoridad para cambiar el texto aplicable. Las referencias sin resolver quedan en el informe privado de ingesta. Si pueden cambiar la respuesta, bloquean la publicación.

### 2.4. Reglas de implementación física

- El esquema futuro usará claves externas con borrado restringido, campos obligatorios con `NOT NULL`, vocabularios con `CHECK` y límites de página positivos. Los datos de negocio que filtran o relacionan filas tendrán columnas tipadas. Los metadatos se validan con el contrato versionado.
- Índice único parcial por serie cuando el estado sea `publicado`. Índices por juego y estado, por documento y referencia, por documento, padre y orden, y por destino y tipo de relación. La clave primaria de relaciones cubre la búsqueda por origen.
- Índice GIN para el texto de búsqueda con configuración `simple`. Mantener una vía de coincidencia exacta de referencias, ya que el análisis léxico puede dividir guiones y puntos. Empezar con distancia coseno exacta sobre los bloques elegibles. Aprobar un índice aproximado solo tras medir pérdida de recuperación y tiempo.
- Las comprobaciones entre filas requieren validación transaccional al publicar. El rol de consulta tendrá lectura sobre el corpus permitido. La ingesta y la publicación serán operaciones separadas. Queda prohibido reescribir en sitio el texto o los enlaces de una revisión publicada.

## 3. Contrato de ingesta y control de calidad

El [esquema JSON v1](modelo-documental/paquete-v1.schema.json) define el intercambio previo al almacenamiento. El [ejemplo sintético](modelo-documental/ejemplo-v1.json) muestra una regla repartida entre dos páginas, una excepción con un símbolo visual y un ejemplo. La huella de archivo con 64 ceros es un marcador de prueba sin PDF asociado. El ejemplo cumple el contrato estructural y debe quedar bloqueado para publicación porque la excepción visual sigue pendiente y la fuente es ficticia.

### 3.1. Recorrido de un documento

1. **Identificar.** Registrar la procedencia autorizada, serie, archivo, idioma y edición. Comparar huellas antes de generar embeddings. Reanudar una preparación incompleta desde los bloques existentes.
2. **Extraer.** Examinar capa textual, marcadores, orden de lectura, imágenes y etiquetas por página. Recuperar las regiones visuales que contengan información ausente de la capa textual. Mantener el original en el almacenamiento autorizado y referenciarlo sin incorporar binarios al índice.
3. **Normalizar.** Conservar condiciones, negaciones, cifras y símbolos repetidos. Registrar cada cambio semántico con origen y sustitución. Los alias traducidos son pistas de búsqueda. Un símbolo sin identificar no equivale a cero ni se descarta.
4. **Reconstruir.** Unir continuaciones entre páginas antes de separar por títulos, numeración, términos y preguntas. Retirar de la búsqueda cabeceras, índices e historial. Conservar su ubicación para explicar la exclusión.
5. **Relacionar.** Separar la jerarquía de las referencias. Resolver primero claves locales y luego destinos externos. Si dos reglas comparten número, usar la ruta de títulos. Si persiste la ambigüedad, registrar la incidencia.
6. **Validar.** Comprobar el paquete, los localizadores y las restricciones cruzadas definidas en el apartado 3.2. Se puede almacenar una preparación incompleta en privado. Solo una revisión verificada pasa a publicación.
7. **Indexar.** Componer texto de búsqueda con título, ruta, referencia literal, alias revisados y contenido normalizado. Generar el vector documental con `RETRIEVAL_DOCUMENT`. Comprobar dimensión, componentes finitos y norma positiva antes de normalizar. Los títulos vacíos, índices y créditos no consumen embeddings.
8. **Publicar.** Verificar integridad del conjunto propuesto y ejecutar el cambio de versión de forma atómica. Registrar las huellas anterior y nueva para revertir.

### 3.2. Contrato y validaciones

Un paquete contiene una revisión y sus relaciones salientes. El formato usa claves locales legibles. El importador futuro asignará UUID, resolverá `padre` y los extremos de cada relación, derivará páginas y calculará huellas, estado, fechas técnicas, índice léxico y vectores. Ningún paquete puede declarar que ya está publicado.

El contrato restringe los nombres y los tipos de campos. La política de revisión y las invariantes entre registros se validan aparte. El informe de control, conservado fuera del repositorio público, distinguirá elementos aprobados automáticamente, revisados por una persona, pendientes y excluidos con motivo. `humano` requerirá evidencia de revisión asociada a la huella del bloque o del documento.

| Control obligatorio | Qué bloquea el paso a verificado |
|---|---|
| Cobertura | Página de contenido sin explicar, regla perdida, numeración rota sin justificación o condición separada de su consecuencia. La portada y las páginas vacías se documentan aparte. |
| Integridad visual | Etiqueta decisiva ausente, símbolo desconocido o transcripción decisiva de OCR/visión pendiente de verificación humana. Se cotejan términos del índice y muestras visuales contra el texto. |
| Identidad y localización | Clave u orden duplicados, padre inválido, ciclo, página fuera de rango, ancla no resoluble o coordenadas invertidas. |
| Autoridad | Fuente sin procedencia, ámbito incierto que afecte al fallo, errata sin pasaje de destino o dos correcciones aplicables incompatibles. |
| Seguridad y privacidad | Instrucciones incrustadas sospechosas, credenciales, contenidos de conversaciones o archivos privados de usuarios. Aislar el bloque y comprobar que su exclusión no deja una regla incompleta. |
| Recuperación | Bloque de evidencia o apoyo pendiente o rechazado, sin búsqueda léxica, con vector inválido o sin localizador. Los ejemplos no son evidencia autónoma. |

**Aplicación a los siete juegos.** Magic usará marcadores y referencias con letras. SWU reconstruirá rutas de numeración local, glifos y continuaciones. One Piece conservará los guiones. Flesh and Blood distinguirá paginaciones y recuadros. Lorcana aislará el historial. Cyberpunk deberá conservar al menos los términos visuales Adrenaline, Blocker y Go Solo y contrastar el resto de etiquetas. Digimon necesitará OCR de las 49 páginas, lectura de diagramas y revisión antes de autorizar su consulta. Estas son pruebas de aceptación del extractor y perfiles de entrada. Ninguna requiere columnas nuevas.

## 4. Versiones, vigencia y publicación

El sistema separa **cuándo se aplica una regla** de **cuándo estuvo disponible en el asistente**. Una edición puede estar verificada y esperar a su fecha de entrada en vigor. Una errata puede tener su propia familia y corregir un único apartado sin retirar todo el reglamento.

| Estado | Acceso y transición |
|---|---|
| `preparacion` | Lote privado, editable y reanudable. Puede pasar a verificado o rechazado. |
| `verificado` | Inmutable para pruebas comparativas. Accesible al evaluador por identificador explícito. Puede publicarse o rechazarse. |
| `publicado` | Solo participa si el juego, la serie, el ámbito, el idioma y la vigencia coinciden. Al ser reemplazado pasa a retirado. |
| `retirado` | Se conserva para auditoría y consultas ya iniciadas. Recuperable mediante reversión controlada. |
| `rechazado` | Fuera de cualquier consulta. La corrección produce una preparación nueva. |

**Selección normal.** Para la fecha de la partida, por defecto la fecha actual UTC, exigir inicio incluido y fin excluido si se conocen. Cuando falta el inicio, la vigencia actual debe estar documentada por quien publica. La fecha desconocida impide afirmar vigencia histórica. Un documento caducado nunca se sustituye automáticamente por otro de fecha desconocida. Las preguntas históricas requieren un conjunto explícito de revisiones acreditadas. Sin ese conjunto se informa del límite.

**Autoridad.** Elegir una edición de referencia por familia de contenido y ámbito. Preferir la fuente oficial designada en el perfil. Una traducción puede aportar vocabulario, sin fusionar ediciones incompatibles. Una corrección oficial verificada prevalece sobre su pasaje exacto. Una excepción se aplica solo al cumplirse sus condiciones. Una FAQ aclara y una guía orienta. Ante conflicto sin resolver se pide el formato o la edición si sirve para desambiguar. De persistir, se devuelve evidencia insuficiente.

### Cambio atómico y reversión

1. Construir un manifiesto con juego, revisiones exactas, idioma, ámbito, perfil y huella del conjunto. Comprobar anticipadamente la vigencia y todos los enlaces normativos activos. La evaluación lee el manifiesto candidato de forma explícita.
2. En una transacción corta, serializar al publicador por juego, comparar la huella vigente con la esperada y abortar si cambió desde la evaluación. Retirar las filas reemplazadas, publicar las nuevas y verificar de nuevo la unicidad y el cierre de relaciones. Las referencias históricas `sustituye` son la única excepción al cierre sobre revisiones activas.
3. Conservar un registro de despliegue privado, inmutable y fechado con ambos manifiestos, controles, motivo y responsable. Si falla la transacción se mantiene el conjunto anterior. Los cambios de estado y el registro en base de la última transición se guardan juntos. El historial completo de transiciones se archiva en los artefactos de despliegue.
4. Al comenzar una consulta, leer una única instantánea de revisiones elegibles y fijar sus UUID hasta terminar, incluidas las reformulaciones. No se mantiene una transacción abierta durante las llamadas al modelo. Toda caché de evidencia incluye la huella de ese conjunto, ámbito, fecha e idioma. Si el usuario reanuda un hilo y cambió la edición, se recupera la evidencia vigente de nuevo.
5. Para revertir, comprobar que el manifiesto anterior sigue siendo aplicable y reactivarlo en otra transacción bajo el mismo bloqueo. Conservar las transiciones anteriores en el registro privado. Si la edición ya no es válida, deshabilitar esa ruta y señalar el problema. No borrar revisiones ni reimportar cartas.

## 5. Recuperación, CRAG y citas

```mermaid
flowchart TD
    A["Juego, fecha, idioma y formato"] --> B["Fijar conjunto de revisiones"]
    B --> C["Buscar por código, términos y vector"]
    C --> D["Recuperar contexto y excepciones"]
    D --> E{"¿Basta la evidencia?"}
    E -->|Sí| F["Generar con fuentes identificadas"]
    E -->|Falta una regla| G["Búsqueda correctiva limitada"]
    G --> D
    E -->|Falta un dato| H["Pedir una aclaración"]
    E -->|Sin respaldo tras el límite| I["Informar de la limitación"]
    F --> J["Validación independiente de SWU"]
    J --> K["Respuesta con citas del servidor"]
```

El diagrama detalla el recorrido de SWU. Los demás juegos mantienen su validación actual. Si el juego es incierto, una búsqueda inicial permite proponer candidatos. La respuesta se produce solo después de fijar un juego. Las fichas y las observaciones de mesa conservan su circuito y sus controles de identidad.

### 5.1. Recuperación propuesta para el piloto

1. Filtrar por juego y revisiones fijadas antes de ordenar. Resolver la referencia exacta dentro de su ruta. Obtener hasta 10 resultados léxicos y 10 vectoriales, con `RETRIEVAL_QUERY` para la pregunta. Combinar por suma de rangos recíprocos, con aporte `1/(60 + posición)` por lista desde la posición 1. Reservar prioridad a las referencias exactas inequívocas. Desempatar por UUID. Son parámetros iniciales para comparar.
2. Entregar hasta 10 candidatos únicos al evaluador. Expandir en lote el camino de títulos, los pasajes necesarios del padre y las relaciones de excepción y corrección en sentido inverso. Para las relaciones informativas, empezar con un salto. Las correcciones y excepciones obligatorias se resuelven hasta cerrar sus dependencias, con detección de ciclos. Un límite de recursos agotado produce insuficiencia explícita.
3. Limpiar y comprobar todo el contenido recuperado, incluidos títulos, expansiones y metadatos visibles. Las etiquetas oficiales y los documentos son datos. Pasar por las barreras de inyección antes de enviar el contexto al modelo. Si se excluye una condición necesaria, no afirmar el resultado.
4. [El evaluador actual](../reglas_crag.py) recorta la entrada por fragmento a 1.500 caracteres. En v2 se prepararán ventanas completas por cláusula con anclas hijas. Una cláusula que exceda el presupuesto requiere evaluación por partes enlazadas o una ventana ampliada comprobada. **Nunca aceptar como suficiente un texto truncado que pueda ocultar una excepción.**
5. Mantener el presupuesto actual de hasta cinco unidades finales y dos búsquedas correctivas, agrupando evidencias vinculadas por regla. Conservar los identificadores individuales de las citas. Si una regla o sus excepciones no caben, volver a seleccionar en función de la pregunta o indicar insuficiencia. No inflar el recuento de evidencias con copias del mismo pasaje.
6. Preservar el control de suficiencia de SWU, el validador independiente, los cálculos deterministas y el máximo de una autocorrección con revalidación. No cachear respuestas de usuarios ni compartir vectores de conversaciones.

### 5.2. Adaptación al grafo y a la interfaz

El adaptador se sitúa debajo de [ReglasCRAG](../reglas_crag.py). Mantiene [ResultadoReglas](../modelos.py) y sus estados. La identidad de deduplicación se proyecta como `(documento_id, numero_chunk)`, con el UUID de la revisión convertido en cadena y el orden del bloque. En cada fuente se preservan los campos de los clientes anteriores.

| Campo de salida | Decisión |
|---|---|
| `documento`, `paginas`, `chunk` | Nombre de cita, páginas físicas como texto y orden del bloque. Para web, mostrar ancla en lugar de fabricar una página. |
| `distancia` | Distancia coseno real contra la consulta que recuperó el bloque. Calcularla también para candidatos léxicos y expansiones vectorizadas. Nunca introducir la puntuación híbrida en este campo. |
| `revision_id`, `fragmento_id`, `referencia`, `version` | Identificadores adicionales para comprobar la cita. Un histórico antiguo que no los contenga se sigue mostrando. |
| `localizadores`, `ruta`, `origen_recuperacion`, `puntuacion` | Páginas impresas, regiones, camino de títulos, método y puntuación de ordenación separados de la distancia. |

La ordenación final actual por distancia deberá respetar el rango híbrido en la rama v2. El filtro por exclusiones se mantiene en toda reformulación. Al descubrir juegos se consulta el backend habilitado para cada juego y se invalida la lista cacheada al cambiar el manifiesto. Nunca se ofrece Digimon solo por existir un PDF.

El generador utiliza identificadores efímeros como `F1` y `F2`. El servidor valida su existencia y construye la cita, por ejemplo «Manual de prueba · § 4-B · PDF 12–13 · impresas 10–11». Adaptar el formateador de SWU y las vistas web y CLI antes de activar esas citas. Conservar las referencias antiguas. Las revisiones citadas permiten auditar una respuesta incluso después de una sustitución.

## 6. Migración reversible y aceptación

| Etapa futura | Entregable y condición de avance |
|---|---|
| 11.3 | Definir y probar las tres tablas e índices en un entorno aislado. Verificar permisos, restricciones, dos publicadores concurrentes y reversión. No alterar `documentos_rag`. |
| 11.4–11.5 | Implementar extracción, normalización, controles y manifiestos. Verificar los siete perfiles documentales y conservar informes de incidencias. |
| 11.6 | Construir el piloto de SWU v9.0 en paralelo. Conciliar páginas, términos, reglas y excepciones frente al PDF. Los 303 fragmentos antiguos permanecen disponibles. |
| 11.7–11.8 | Incorporar el recuperador y el adaptador al grafo. Selección por juego con tres modos, `actual`, `comparacion` y `v2`. El valor predeterminado es `actual`. En comparación se usan consultas de ensayo controladas. |
| 11.9–11.10 | Evaluar recuperación, citas, respuesta, tiempo y coste con el mismo modelo. Verificar aislamiento entre juegos, idiomas, formatos y revisiones. |
| 11.11 | Si se cumplen los criterios, activar solo SWU y documentar la reversión. Los demás juegos conservan la ruta anterior hasta pasar su propia evaluación. |

**Comparación justa.** [El informe actual](../scripts/resumir_recuperacion.py) identifica aciertos por índices de fragmento. Cambiar el corte invalida esa comparación. Congelar por pregunta la referencia oficial, página, evidencia mínima y excepción necesaria. Mapear esos anclajes a cada índice por separado. Sin referencia oficial, usar localizador verificado y pasaje estable. Evitar que la nueva numeración se convierta en la respuesta esperada.

- Medir recuperación de evidencia completa entre los cinco y diez primeros resultados, cobertura de excepciones, primera evidencia relevante, citas válidas y referencias rotas. Registrar resultados antes y después de expandir.
- Separar regresión conocida, reserva inédita y pruebas visuales. Los 40 casos v2, 24 de v3 y nueve imágenes de fase 10 ya son conocidos. Reservar preguntas nuevas antes de ajustar el sistema. Distinguir revisión automática y humana.
- Comparar por caso contra la versión de producción congelada, con el mismo modelo y orden alternado. Medir mediana y p95, llamadas, tokens y coste generativo por separado del coste de ingesta. Identificar arranques en frío, reintentos y embeddings sin precio.
- Bloquear la activación por evidencia de otro juego, cita inventada, condición normativa perdida o nueva regresión confirmada. Investigar los desacuerdos de evaluación antes de contabilizar mejoras. Exigir precisión y recuperación completa al menos iguales a la referencia, sin aumento de falsos rechazos ni contradicciones. El objetivo de mediana de texto inferior a 8 s sigue sujeto a medición.

### Pruebas mínimas del diseño

| Situación | Resultado esperado |
|---|---|
| Reimportar dos veces el mismo paquete | Mismos identificadores y cero textos o vectores nuevos. |
| Reprocesar la misma edición con un símbolo corregido | Otra revisión técnica, mismo número editorial. La anterior sigue siendo auditable. |
| Referencia duplicada en capítulos diferentes | Desambiguar por ruta o preguntar. Nunca elegir solo por número. |
| Regla partida entre páginas con excepción al final | Se recuperan ambas partes y se citan sus páginas. |
| Ejemplo que parece una regla o comentario del historial | No puede fundamentar por sí solo un dictamen. |
| Enlace a otro juego, padre cíclico o errata sin destino | Se rechaza la publicación del lote. |
| Existe edición futura o vencida | La consulta actual solo ve revisiones aplicables. |
| Cambio de versión durante una consulta | El turno conserva sus fuentes. La consulta siguiente obtiene la revisión nueva. |
| Consulta sin evidencia suficiente o con texto sospechoso | CRAG correctivo dentro de sus límites, aclaración o abstención. |
| Desactivar v2 para SWU | Retorno al índice anterior al iniciar el turno siguiente, sin perder hilos, cartas ni adjuntos. |

**Límite de esta fase.** La comprobación del contrato con datos ficticios valida la forma del intercambio. Las garantías transaccionales, la calidad de la extracción y el rendimiento requieren las fases siguientes. No hay migración ni despliegue asociados a esta especificación.
