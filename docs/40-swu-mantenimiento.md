# Fase 7 · Catálogo bilingüe y mantenimiento de Star Wars Unlimited

> Estado histórico de esta fase. La ejecución posterior de la reserva y las pruebas de imagen se documentan en [evaluación independiente](42-swu-reserva.md) y [comparación visual](43-swu-vision.md).

**22 de diciembre de 2026** · La consulta por nombre en español alcanza las **2.560 identidades de juego** de Neon. Una traducción comparte el identificador de la carta original. Una reimpresión conserva el mismo identificador y puede consultarse por otro código.

## 7.1 · Qué ha cambiado

| Medida | Antes | Después |
|---|---:|---:|
| Identidades de juego | 2.560 | 2.560 |
| Fichas con texto en español | 2.189 | 2.560 |
| Registros de texto en ambos idiomas | 4.749 | 5.120 |
| Filas de aspectos | 3.833 | 3.833 |
| Notas de reglas y erratas | 1.774 | 1.774 |
| Aclaraciones de HMW con texto español | 0 | 154 de 157 |

| Colección | Textos ES añadidos | Anversos ES | Reversos ES |
|---|---:|---:|---:|
| HMW · Mundos de origen | 269 | 267 | 18 |
| IC27 · Icons 2027 Edition | 102 | 102 | 8 |
| **Total** | **371** | **369** | **26** |

La [base pública del editor](https://back.starwarsunlimited.com/api/card-database/cards?locale=es&cardLocale=es) proporcionó 369 fichas completas. Se cotejaron colección, número, identificador anterior cuando existía, tipo y estadísticas. El importador convierte los iconos en palabras y respeta los párrafos. Solo incorpora el reverso de una carta de doble cara. En HMW-043 e IC27-063 el editor incluía contenido residual de otra carta en ese campo.

Las otras dos fichas carecen de habilidad impresa. Se verificaron los nombres **Debilidad** mediante [HMW-002](https://www.starwarsunlimited.com/es/card/6abb9a86ec4dc2579c2843ca) y [HMW-003](https://www.starwarsunlimited.com/es/card/6abb9a87ec4dc2579c2843d5), y **Bestia** mediante [HMW-010](https://www.starwarsunlimited.com/es/card/6abb9a8eec4dc2579c2844c4) y [HMW-038](https://www.starwarsunlimited.com/es/card/6abb9acb38fc0c9b065771dc). El MCP permite buscarlas en español y mostrar la imagen inglesa.

Se guardan únicamente las URL del catálogo. La lista permitida incorpora la ruta de imágenes de cartas del CDN de Asmodee y conserva el CDN anterior. Los adjuntos privados del chat siguen su propio circuito.

## 7.2 · Contraste de fuentes

El [anexo de comprobaciones](41-swu-contraste.md) documenta las 42 diferencias entre [SWU API](https://api.swuapi.com/docs) y [SWU-DB](https://www.swu-db.com/api). Las 16 diferencias de nombre, 18 estadísticas y un tipo se cotejaron con el editor. Para siete cartas de IC27 se verificaron los dos símbolos impresos en cada imagen. Se mantienen los valores que ya tenía Neon.

| Carta | Dato | SWU-DB | Editor y Neon |
|---|---|---:|---:|
| HMW-006 · Omega | Poder | 5 | 2 |
| HMW-068 · Comandos imperiales | Poder | 6 | 4 |
| HMW-088 · Numa | Vida | 5 | 4 |
| HMW-263 · Wrecker | Coste | 5 | 6 |

Las notas se enlazan por carta, identificador de nota, fecha y coincidencia del texto inglés. El proceso completó el campo español, la fecha y la fuente de 154 aclaraciones de HMW. Dos notas de [Jar Jar](https://www.starwarsunlimited.com/es/card/6abb9a88ec4dc2579c284409) llegan en inglés en ambas consultas. En una de [Osha](https://www.starwarsunlimited.com/es/card/6abb9a93ec4dc2579c284565) el texto de referencia especifica Heroísmo y el del editor omite esa condición. Las tres siguen disponibles en inglés. La cobertura de las aclaraciones es independiente de la de los nombres y habilidades.

## 7.3 · Mantenimiento automático

El programa [actualizar_swu.py](../scripts/actualizar_swu.py) lee la exportación de SWU API y las páginas del [catálogo editorial](../scripts/catalogo_swu.py). Los importadores del [piloto](32-swu-fase-3.md) y de la [ampliación](36-swu-inventario.md) conservan sus recuentos de referencia.

1. Descarta acabados estéticos y compara las cantidades históricas. Para una colección nueva exige fecha efectiva del editor, listado coincidente de cartas ordinarias y exportación completa. El 22 de diciembre los dos adelantos de SKY carecían de fecha efectiva en el catálogo, por lo que quedaron fuera.
2. Contrasta las altas con SWU-DB. El nombre inglés, subtítulo y tipo normalizados determinan el UUID. Valida características y texto antes de vincular una reimpresión. Las referencias nuevas pasan a `swu_referencia`. Las 227 equivalencias históricas siguen en el [archivo de alias](../datos/reimpresiones_swu.json).
3. Busca notas nuevas en las impresiones estándar y unifica las que solo difieren en espacios o comillas. Recupera el detalle bilingüe para las nuevas aclaraciones disponibles y vuelve a comprobar las pendientes de HMW, IC27 y futuras colecciones. Respeta las notas superadas del piloto.
4. Registra las erratas terminológicas como notas. Para una nueva enmienda de juego sobre una ficha existente, exige que el texto coincida con una zona inglesa completa e inequívoca del editor. Conserva el original, registra la corrección por zona e incrementa la revisión. El MCP da preferencia al texto corregido. Una enmienda parcial o contradictoria, una nota retirada o una modificación incierta pasa al informe de revisión. No se elimina contenido automáticamente.
5. Prepara el lote antes de escribir. Bajo el mismo bloqueo transaccional del piloto vuelve a leer el estado y comprueba las altas. Si detecta una colisión, una descarga incompleta o una divergencia de identidad, interrumpe la operación. Las esperas por publicación y las revisiones editoriales aparecen en el informe.

### Ejecución local

Desde la raíz del proyecto con el entorno virtual activo y la conexión de Neon en el archivo local `.env`, la primera orden simula. La segunda confirma los cambios validados. La tercera consulta el MCP.

```powershell
python scripts/actualizar_swu.py --informe ../swu-fase7/simulacion.json
python scripts/actualizar_swu.py --aplicar --informe ../swu-fase7/ultima-ejecucion.json
python comprobar_mcp_swu.py
```

Para repetir la comprobación histórica desde la copia de trabajo se puede añadir `--captura ../../work/swu-fase7` en la carpeta de entrega. La captura externa contiene la exportación, páginas españolas, detalles de las notas y contrastes de SWU-DB. Las ejecuciones ordinarias usan una carpeta temporal. En una instalación anterior se debe ejecutar el mantenimiento con escritura antes de usar el MCP actualizado para crear la tabla de referencias.

### Programación en este equipo

La tarea de Windows **AsistenteTCG-SWU-Semanal** se registró para los lunes a las **09:00**, hora local, con recuperación de inicios perdidos. La primera ejecución prevista es el 28 de diciembre de 2026. Requiere este equipo, la sesión del usuario iniciada, conectividad y la carpeta de entrega en su ubicación actual. Se ejecuta con privilegios limitados mediante el Python del entorno. Lee la conexión local en cada ejecución. El proceso no necesita arrancar AWS ni llamar a Vertex o Langfuse.

El informe `outputs/swu-fase7/ultima-ejecucion.json` se genera en la primera ejecución y se renueva en cada ciclo. Revisar `espera`, `revision` y el código de salida. Un valor distinto de cero indica fallo. Si se mueve el proyecto, actualizar las rutas de la tarea. El [instalador](../scripts/programar_swu.ps1) simula por defecto y acepta `-Aplicar` para habilitar escritura. Evita reemplazar una tarea existente.

```powershell
Get-ScheduledTaskInfo -TaskName 'AsistenteTCG-SWU-Semanal'
Disable-ScheduledTask -TaskName 'AsistenteTCG-SWU-Semanal'
```

La primera orden consulta el estado y la segunda permite pausarla. Para reanudarla se utiliza `Enable-ScheduledTask` con el mismo nombre.

## 7.4 · Evidencia de validación

- La simulación y el ensayo con reversión dieron 371 altas de texto y 154 notas completadas. Una lectura independiente posterior al guardado cotejó cada fila afectada con las fuentes. Tanto la repetición desde captura como la consulta en directo dieron cero operaciones pendientes.
- El [lote de integración](../comprobar_mcp_swu.py) identificó las once referencias nuevas de prueba, incluidas búsquedas por título español, las dos fichas de juego y dos códigos de una misma carta. También comprobó las estadísticas, los aspectos, la aclaración de Omega y el idioma de las imágenes.
- Se probaron las altas y las correcciones en tablas temporales aisladas de Neon. La [batería de mantenimiento](../tests/test_swu_fase7.py) incluye una colección ficticia, una reimpresión, una aclaración duplicada y una segunda ejecución sin cambios. La suite del proyecto superó 310 pruebas.
- Los informes locales de verificación, repetición y simulación en directo se guardaron en `outputs/swu-fase7`. Las mediciones corresponden a integridad y recuperación del catálogo. Los 40 casos reservados de evaluación permanecen sin ejecutar.
