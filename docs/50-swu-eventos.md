# SWU · Preguntas de torneos y conducta

## Alcance

La ruta `eventos_swu` consulta dos [publicaciones de Fantasy Flight Games](https://www.starwarsunlimited.com/game-tournament-rules). El índice general de partida conserva sus 509 vectores. La carga solo utiliza los dos PDF oficiales en inglés. No requiere ninguna operación sobre el inventario de cartas.

| Fuente | Páginas utilizadas | Estructura | Secciones con texto |
|---|---:|---:|---:|
| [Comprehensive Event Guide v1.6](https://cdn.svc.asmodee.net/production-payload-swu/media/IC27%20Comprehensive%20Event%20Guide%20v1.6_FINAL.pdf) | 9–103 | 16 | 185 |
| [Code of Conduct](https://cdn.svc.asmodee.net/production-payload-swu/media/Fantasy_Flight_Games_Code_of_Conduct_EN.pdf) | 2–6 | 2 | 18 |

Se excluyen portadas e índices. Las secciones de varias páginas conservan sus excepciones, ejemplos y procedimientos. Las referencias incluyen un prefijo porque se repite la numeración. Por ejemplo, TR 5.7 corresponde a las apelaciones durante el torneo y CPG 5.7 se refiere a trampas. CoC 4.3 trata los recursos disciplinarios.

| Pregunta | Fuentes pertinentes |
|---|---|
| ¿Cómo apelo la decisión del juez de mesa en SWU? | TR 5.7, página 33 |
| ¿Qué ocurre si llego seis minutos tarde a un torneo competitivo de SWU sin permiso? | CPG 4.1, páginas 80–81 |
| En una presentación de SWU he robado una carta de más y sabemos cuál es. ¿Qué hacemos? | RPG Common Disruptions y TR A |
| ¿Cómo recurro una suspensión de SWU? | CoC 4.3, página 6 |
| ¿Cómo comunico un incidente en un evento de SWU? | CoC 5, página 6 |

## Recorrido del turno

```mermaid
flowchart LR
  D[Decidir] -->|Torneo o conducta| E[eventos_swu]
  D -->|Partida| G[Reglas de juego]
  E -->|Juego desconocido| P[Preguntar el juego]
  E -->|SWU| B[Buscar en Neon]
  B --> TR[TR · Regulaciones generales]
  B --> C[CPG · Competitivo y Master]
  B --> R[RPG · Relajado]
  B --> F[CoC · Conducta]
  TR & C & R & F --> A[Generar con fuentes]
  A --> V[Validar respuesta]
  G --> V
  P & V --> S[Voz y cierre]
```

El grafo aplica el filtro de seguridad y reconoce expresiones de arbitraje. El router de lenguaje puede seleccionar la misma ruta en otras formulaciones. Si falta el juego, la respuesta «SWU» permite retomar la duda. El estado guarda `ambito_evento` y `consulta_resuelta`. La entrada de usuario conserva `consulta_evento` para repreguntas inmediatas en ese hilo.

Una consulta SQL selecciona las ediciones publicadas y vigentes del ámbito organizado por huella. Los temas conocidos priorizan secciones concretas y la distancia vectorial completa hasta ocho candidatos. El nivel explícito filtra la política aplicable. Si se desconoce, el modelo debe distinguir supuestos o pedir precisión. El código de conducta se puede consultar por separado o junto a la guía. La ruta evita la resolución de cartas y la investigación web.

El generador indica identificadores de los pasajes utilizados. El servidor rechaza identificadores inexistentes y construye citas con documento, sección y páginas. El validador independiente recibe la consulta resuelta y las secciones citadas. Si falla la comprobación, el grafo oculta la conclusión. El árbitro del evento conserva la decisión final.

## Reproducción y actualización

El [extractor](../scripts/extraer_eventos_swu.py) exige la huella exacta del PDF. Con PyMuPDF 2.2 y los archivos descargados en un directorio privado, ejecutar desde la raíz del proyecto.

```sh
python scripts/extraer_eventos_swu.py eventos ../privado/eventos.pdf ../privado/eventos.json
python scripts/extraer_eventos_swu.py conducta ../privado/conducta.pdf ../privado/conducta.json
```

En una base de pruebas con el esquema de [fase 11](49-rag-documental.md), el importador existente genera vectores y registra revisiones verificadas. La activación usa el publicador transaccional con el manifiesto completo de SWU, conservando el reglamento general. El despliegue no requiere nuevas tablas. Al cambiar una edición, revisar los títulos, tablas y rangos de página, actualizar las huellas en el extractor y [recuperador](../eventos_swu.py) y repetir las pruebas antes de activarla. Una edición distinta queda fuera de esta ruta hasta su revisión.

## Comprobaciones

- Se generaron 203 vectores con Gemini Embedding 001 y 48.673 tokens de ingesta informados por el proveedor. En las vistas de Neon se verificaron los recuentos de las tres familias.
- Pasaron 437 pruebas locales, incluidas 21 nuevas de [enrutamiento, validación, seguridad y extracción](../tests/test_eventos_swu.py).
- Se comprobó que la regla de enrutamiento local no desvió ninguno de los 112 turnos históricos de SWU. Esta comprobación solo mide la selección determinista de la ruta.
- En la primera serie de diez casos se observó un 504 recuperado tras reintento y una respuesta sobre notas con una restricción más amplia que el texto de la guía. Se ajustaron las instrucciones de generación y validación.
- En la [serie final de 12 preguntas](evidencias/eventos-swu.json), Gemini 3.5 Flash respondió y el validador aceptó 12/12. Las 26 referencias correspondían a secciones existentes. La mediana fue de 7,04 segundos y el máximo de 8,64. Se midió el grafo local con dos hilos, Neon y Vertex, lista de juegos fijada a SWU y sin inventario ni interfaz. Son ensayos dirigidos con revisión de IA. La muestra no permite estimar la precisión general ni la latencia web.
- Se probó un hilo con consulta de notas, aclaración del juego y regreso al reglamento de partida. La pregunta sobre recursos propios recuperó § 1.7.3 y § 4.5.2.

## Verificación en producción

El [commit 569ca6e](https://github.com/Janunezmendoza1980/agente-tcg-entrega/commit/569ca6e8d9dfe3d6d188a750e5fd558752f2c875) superó [437 pruebas en Linux en 18,80 s](https://github.com/Janunezmendoza1980/agente-tcg-entrega/actions/runs/52166088140). El [despliegue de GitHub Actions](https://github.com/Janunezmendoza1980/agente-tcg-entrega/actions/runs/52166215429) publicó en ECR la imagen `sha256:0abe96d453135662c3dbbde459e1b4be8867842d08c289c81d40737a9ed5a4bc` y actualizó la instancia de AWS mediante Systems Manager.

CloudFront respondió con HTTP 200 y cuerpo `ok`. Tras iniciar sesión mediante Cognito, Ajustes mostró `b1f58b4191aaa2b7`, la misma versión calculada en local. Se hicieron dos consultas en un hilo de prueba y se verificó el cierre de sesión.

| Consulta | Resultado observado | Fuentes visibles |
|---|---|---|
| Duración de la ronda suiza al mejor de tres en nivel competitivo | 55 minutos | Guía v1.6, TR 5.2.4 (pp. 28–29) y TR C.1 (p. 60) |
| Recurso de suspensión disciplinaria | 14 días desde la recepción de la suspensión | Código de conducta, CoC 4.3 (p. 6) |

La espera hasta que aparecieron las fuentes fue de 6,97 s y 4,91 s, respectivamente. Estas comprobaciones verifican la ruta en producción y se mantienen separadas de las métricas de los ensayos locales.
