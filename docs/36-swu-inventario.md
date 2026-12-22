# Inventario de Star Wars Unlimited · 22 de diciembre de 2026

> Esta es la fotografía inicial de la ampliación. La [fase 7](40-swu-mantenimiento.md) completó las 371 fichas pendientes de español y [resolvió las discrepancias](41-swu-contraste.md).

El catálogo de Neon pasó de **759 a 2.560 fichas únicas**. Una ficha representa una identidad de juego, incluidas las fichas de unidad, mejora, Fuerza y crédito. Los códigos de reimpresión se resuelven localmente. Las imágenes del catálogo se solicitan al CDN mediante las URL permitidas, sin almacenar los binarios de las ilustraciones. Los adjuntos privados de cada conversación mantienen el tratamiento descrito en la [fase 5](35-swu-fase-5.md).

## Conciliación por colección

«Compartidas» indica cuántas impresiones estándar se resuelven mediante otra ficha, incluso dentro de la misma colección. «Final» cuenta cartas por su código de referencia. Se conservó la prioridad del piloto para mantener los identificadores de las conversaciones anteriores.

| Colección | Estándar | Compartidas | Antes | Altas | Final |
|---|---:|---:|---:|---:|---:|
| SOR · Spark of Rebellion | 254 | 0 | 254 | 0 | 254 |
| SHD · Shadows of the Galaxy | 264 | 17 | 247 | 0 | 247 |
| JTL · Jump to Lightspeed | 266 | 8 | 258 | 0 | 258 |
| TWI · Twilight of the Republic | 259 | 10 | 0 | 249 | 249 |
| LOF · Legends of the Force | 267 | 6 | 0 | 261 | 261 |
| IBH · Intro Battle: Hoth | 104 | 53 | 0 | 51 | 51 |
| SEC · Secrets of Power | 266 | 5 | 0 | 261 | 261 |
| G25 · 2025 Gift Box | 2 | 2 | 0 | 0 | 0 |
| P25 · 2025 Promo | 10 | 10 | 0 | 0 | 0 |
| LAW · A Lawless Time | 267 | 6 | 0 | 261 | 261 |
| TS26 · 2026 Twin Suns | 88 | 4 | 0 | 84 | 84 |
| ASH · Ashes of the Empire | 267 | 4 | 0 | 263 | 263 |
| HMW · Homeworlds | 277 | 8 | 0 | 269 | 269 |
| IC27 · Icons 2027 Edition | 196 | 94 | 0 | 102 | 102 |
| **Total** | **2.787** | **227** | **759** | **1.801** | **2.560** |

## Fuentes y alcance

Se utilizó la [exportación de SWU API](https://api.swuapi.com/export/all) del 22 de diciembre de 2026 a las 01:47 UTC. Sus 10.817 registros abarcan 33 colecciones, 14 con impresiones estándar. Se excluyeron los acabados alternativos. Se incluyó [Icons 2027 Edition](https://www.starwarsunlimited.com/set/icons-2027-edition) por su publicación en noviembre de 2026 y [2026 Twin Suns](https://www.starwarsunlimited.com/set/2026-twin-suns-partner). El inventario refleja la cobertura de las fuentes en la fecha de captura.

- La identidad combina nombre inglés, subtítulo y tipo normalizados. Se reutilizan los UUID deterministas del piloto. Las 227 equivalencias de [códigos estándar](../datos/reimpresiones_swu.json) funcionan en el MCP y en la identificación por imagen. Un código de acabado especial puede quedar fuera.
- [Team Zura](https://github.com/Team-Zura/swu-cards-json) aporta traducciones y contraste para 1.430 altas. Las 371 restantes de HMW e IC27 cuentan con texto e imagen en inglés. Para esas fichas conviene utilizar el código o el título inglés. Hay 2.189 fichas bilingües en total.
- El cruce por identificador con [SWU-DB](https://www.swu-db.com/api) dio 34 diferencias de campo. Se priorizó SWU API y se conservaron los aspectos repetidos. En mejoras sin datos de Team Zura se usaron los modificadores de SWU-DB cuando estaban disponibles. Los valores divergentes de HMW-006, HMW-068, HMW-088 y HMW-263 siguen pendientes de contraste editorial independiente.
- Las erratas parciales conservan las habilidades ajenas a la corrección. Se comprobaron, entre otras, la Treta de SEC-033, la Ocultación de LOF-010, el rasgo de TWI-096 y la búsqueda por las dos grafías de Zeb Orrelios en LAW-045. Las fuentes comunitarias pueden contener errores.

## Integridad y reproducción

| Tabla | Antes | Altas | Final | Altas al repetir |
|---|---:|---:|---:|---:|
| swu_carta | 759 | 1.801 | 2.560 | 0 |
| swu_texto | 1.518 | 3.231 | 4.749 | 0 |
| swu_aspecto | 1.089 | 2.744 | 3.833 | 0 |
| swu_nota | 665 | 1.109 | 1.774 | 0 |

La carga usó una sola transacción con el bloqueo del piloto y exclusivamente inserciones. Se compararon las huellas de las filas previas en las cuatro tablas antes de confirmar. Una conexión posterior de solo lectura verificó los códigos, claves, UUID, recuentos por set y el contenido de todas las filas nuevas en ambas direcciones. Las altas incluyen 1.073 aclaraciones y 36 erratas.

Para reproducir el análisis se necesita el [piloto](32-swu-fase-3.md) y una carpeta externa con la captura de SWU API en `api.json`, la de Team Zura en `zura.json` y los ficheros de SWU-DB nombrados por código de colección, como `TWI.json`, para los nueve sets con altas. Desde la raíz del proyecto y con el entorno activo, la primera orden simula el lote sobre el piloto y la segunda consulta el MCP. La captura local se conserva en `work/swu-sets5` fuera del repositorio.

```powershell
python scripts/ampliar_swu.py ../../work/swu-sets5
python comprobar_mcp_swu.py
```

La opción explícita `--aplicar --env .env` calcula las altas pendientes en Neon. En la base actual el lote está vacío. El importador interrumpe la operación ante conjuntos inesperados o conflictos de identidad. Las comprobaciones se completaron con 264 pruebas automatizadas y consultas reales por MCP de una ficha por cada colección con altas. La búsqueda de **Nala Se — Clone Engineer** devolvió **TWI-001**, y **IC27-194** compartió UUID con **SOR-246**.
