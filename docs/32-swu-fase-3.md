# Star Wars Unlimited · Fase 3
## Carga piloto en Neon · 21 de diciembre de 2026

El objetivo es resolver dudas sobre reglas e interacciones entre cartas. El catálogo contiene datos de juego compartidos. Las fotos y las observaciones sobre daños, fichas o controladores pertenecen a cada conversación y se mantienen separadas. Quedan fuera las recomendaciones de jugadas y la simulación de partidas.

## Resultado confirmado

Se tomó la [exportación de SWU API](https://api.swuapi.com/export/all) de las 22:03:38 UTC, con datos de [Team Zura](https://github.com/Team-Zura/swu-cards-json) y contraste de [SWU-DB](https://www.swu-db.com/api). Las capturas se conservaron localmente fuera del repositorio. La selección estándar incluye 254 registros de SOR, 264 de SHD y 266 de JTL.

| Tabla de PostgreSQL | Primera carga | Repetición con la misma captura |
|---|---:|---:|
| `swu_carta` | 759 | 0 |
| `swu_texto` | 1.518 | 0 |
| `swu_aspecto` | 1.089 | 0 |
| `swu_nota` | 665 | 0 |

Una conexión de solo lectura confirmó 759 claves y códigos distintos, con una fila en inglés y otra en español para cada carta. El inventario incluye 461 unidades, 158 eventos, 54 líderes, 50 mejoras, 32 bases y 4 fichas de juego. En 27 filas de aspectos se conserva una cantidad doble.

Hay 607 aclaraciones y 58 erratas. De las 665 notas en inglés, 589 cuentan con versión española asociada. Las otras 76 se conservan en inglés. La coincidencia entre fuentes no constituye verificación oficial ni revisión lingüística completa.

## Identidad y criterios editoriales

- La clave de agrupación combina título inglés, subtítulo y tipo normalizados. Se asigna un UUID determinista. Las 784 entradas se reducen a 759 identidades. En los 23 grupos repetidos se conserva un solo código siguiendo el orden SOR, SHD, JTL. Los códigos de fichas conservan la T. La identificación por códigos alternativos aislados queda fuera del piloto.
- Se revisaron las diferencias de Experience, Mercenary Company, Snapshot Reflexes, Surprise Strike, Snowtrooper Lieutenant, Death Trooper y Cargo Juggernaut. Se conserva el texto de referencia y se combinan las notas sin duplicados literales normalizados. Dos redacciones distintas de una aclaración pueden coexistir.
- La fuente para nombres y atributos de referencia es SWU API, validada en nombre, subtítulo, tipo y estadísticas principales con Team Zura. Se corrigió la errata tipográfica «Oscuiro» del subtítulo español de SOR-010. Los modificadores de las mejoras y pilotos proceden de Team Zura. La columna `accion_epica` también contiene pilotaje.
- Los textos originales permanecen separados de `correcciones`. Para JTL-047, JTL-086, SHD-012, SHD-163, SHD-204, SHD-226 y SOR-088 se prepararon correcciones por zona en los dos idiomas. Se preservaron el pilotaje y el contrabando fuera del fragmento enmendado. Las otras 51 actualizaciones de terminología permanecen como notas. Al consultar, la corrección por zona prevalece sobre el texto de referencia.
- Para alinear notas en dos idiomas se cotejan contenido inglés, número de filas y fechas. Se admitieron las erratas del 5 de marzo de 2025 que figuran en español el día 6. Se excluyeron dos notas contradictorias sobre [Force Lightning](https://swu.fan/cards/sor-force-lightning/) y [SpecForce Soldier](https://swu.fan/cards/sor-specforce-soldier/) en favor de las entradas fechadas del 31 de octubre de 2025, presentes también en las tablas de Team Zura. Una fecha desconocida permanece nula. El estado «contrastada» indica coincidencia con una entrada fechada en inglés de Team Zura.

## Discrepancias de SWU-DB

| Referencia de entrada | Campo | Valor de SWU API y Team Zura | SWU-DB |
|---|---|---|---|
| JTL-222 | Nombre | Kimogila Heavy Fighter | Kimoglia Heavy Fighter |
| SHD-118 | Nombre | Kihraxz Heavy Fighter | Kihrazx Heavy Fighter |
| SOR-238 | Nombre | C-3PO | C-3P0 |
| SHD-165 | Coste | 2 | 3 |
| SHD-214 | Vida | 2 | 3 |
| SHD-043 | Vida | 2 | 3 |
| SHD-085 | Vida | 1 | 3 |
| SOR-215 | Tipo | Upgrade | Event |

Estos valores proceden del cruce de fuentes secundarias. Si se plantea una discrepancia de reglas, contrastar con el [catálogo oficial](https://www.starwarsunlimited.com/es/card-database). La fase 4 deberá recuperar las evidencias con su procedencia y distinguir el contenido leído en una imagen del texto vigente.

## Reproducción y comprobaciones

Desde la raíz del proyecto con sus dependencias instaladas, usar una carpeta nueva fuera de Git para las descargas. La configuración de Neon se lee solo al aplicar. Es posible omitir `--env` si `DATABASE_URL` ya está definida.

```powershell
python scripts/importar_swu.py ../captura-swu --descargar
python scripts/importar_swu.py ../captura-swu
python scripts/importar_swu.py ../captura-swu --aplicar --env .env
python -m pytest -q
```

El informe de previsualización incluye las huellas SHA-256 de los ficheros. Para repetir exactamente el piloto se usa la captura local original sin volver a descargarla. El script comprueba la presencia de SWU en la banlist del proyecto, usa una sola transacción y compara el lote con las filas guardadas en los dos sentidos antes de confirmar. Ante una diferencia, incluso de fecha de captura, cancela la transacción. No actualiza fichas publicadas ni elimina datos. La sincronización de nuevas capturas y la gestión de cambios de nombre quedan para la fase 7.

La prueba real confirmó seis aclaraciones para la unidad SOR-087, una ficha distinta para el líder SOR-010 con reverso, el pilotaje de JTL-094 y el título español de SHD-082. La suite local pasó las 215 pruebas, incluidas nueve del importador. La lectura desde el chat y la exposición por MCP siguen pendientes. No se modificaron el grafo, el servicio de banlist ni el despliegue.
