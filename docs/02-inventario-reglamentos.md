# Inventario inicial de reglamentos

La intención acordada es conservar los juegos disponibles y verificar cuáles funcionan. Este inventario distingue archivos presentes de documentos realmente indexados y consultables.

| Juego o documento | Archivo en `entradas/` | Páginas | Comprobación inicial |
| --- | --- | ---: | --- |
| Digimon | `digimon_manual.pdf` | 49 | Las tres primeras páginas no devolvieron texto extraíble en la comprobación realizada. El README anterior indica que el documento se descartó; haría falta revisar OCR o conseguir otra versión. |
| Flesh and Blood | `flesh and blood manual.pdf` | 125 | Las tres primeras páginas contienen texto extraíble. |
| Disney Lorcana | `lorcana rules.pdf` | 56 | Las tres primeras páginas contienen texto extraíble. |
| Magic: The Gathering | `MagicCompRules 20261106.pdf` | 313 | Las tres primeras páginas contienen texto extraíble. |
| One Piece | `rule_comprehensive_one_piece.pdf` | 28 | Las tres primeras páginas contienen texto extraíble. |
| Cyberpunk TCG | `CBP_Comp_Rules_v1.pdf` | Pendiente | Copiado de la práctica CRAG original; consta en Neon. |
| Star Wars: Unlimited | `SWH_Comp_Rules_v9_0.pdf` | Pendiente | Copiado de la práctica CRAG original; consta en Neon. |

La comprobación de tres páginas es orientativa: no acredita la calidad de extracción del PDF completo, el estado de las versiones ni el funcionamiento del RAG. El extractor avisó de limitaciones con fuentes de uno de los documentos; conviene revisar la extracción completa al preparar el corpus.

Los reglamentos de Star Wars: Unlimited y Cyberpunk se han copiado de la práctica original a `entradas/`, para acompañar a los demás en la copia de trabajo.

## Base de datos

La primera consulta falló por enviar `statement_timeout` como parámetro de arranque a una conexión agrupada de Neon, que no lo admite. La conexión se repitió sin ese parámetro, con transacción de solo lectura, y funcionó. No se modificaron datos ni se mostraron credenciales.

| Juego indexado | Fragmentos | Páginas indicadas en los metadatos |
| --- | ---: | --- |
| Cyberpunk TCG | 132 | 2–51 |
| Disney Lorcana | 307 | 1–56 |
| Flesh and Blood | 542 | 1–125 |
| Magic: The Gathering | 1.521 | 1–313 |
| One Piece | 104 | 1–28 |
| Star Wars: Unlimited | 303 | 3–56 |

Son 2.909 fragmentos en total. La consulta confirma que existen registros, no que la recuperación y las respuestas funcionen correctamente. Digimon no aparece entre los reglamentos indexados consultados.

## Futura herramienta MCP de banlist

El usuario ha indicado que se puede usar Neon para almacenar los datos de cartas baneadas. La práctica actual utiliza una selección parcial en JSON. En el paso MCP habrá que diseñar un esquema separado con juego, carta, formato, estado, fuente y fecha de consulta, conservar la condición de datos parciales y exponer una consulta de solo lectura mediante un servidor MCP. La ausencia de una carta no deberá interpretarse como que está permitida. Todavía no se ha creado ninguna tabla ni cargado ningún dato.

El script heredado `cargar_s19.py` añade documentos ausentes y genera embeddings mediante Google; no se ha ejecutado. Antes de usar cualquier proceso de ingesta hay que comprobar datos existentes, preparar un procedimiento seguro y estimar el consumo.
