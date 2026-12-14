# Ampliación de la banlist y comprobación MCP

## Alcance y fuentes

Selección manual revisada el 14 de diciembre de 2026: 12 restricciones de Magic en Modern, nueve de Digimon (cuatro prohibidas y cinco restringidas a una copia) y seis prohibiciones individuales de One Piece para torneos oficiales y autorizados. Se conservan ocho identificadores de juegos, pero los otros cinco no tienen restricciones verificadas en esta selección. Son datos parciales, no una lista completa ni una garantía de legalidad. La fecha es la de consulta; no implica que todas las restricciones comenzaran ese día.

- Magic: https://magic.wizards.com/en/banned-restricted-list
- Digimon: https://world.digimoncard.com/rule/restriction_card/
- One Piece: https://en.onepiece-cardgame.com/news/restriction.html (ámbito inglés NA/EU/OC/LATAM/ME).

Las prohibiciones de parejas de Digimon y One Piece no se han modelado: no deben interpretarse como prohibiciones individuales y una consulta aislada no puede evaluar esas combinaciones. Otros formatos, países y juegos quedan fuera de esta selección. La lista puede cambiar; se muestra la fuente y fecha junto a cada resultado. No hay sincronización automática ni verificación de caducidad.

## Carga y consultas

`datos/banlist.json` contiene la selección revisable. `python scripts/inicializar_banlist.py` inserta los registros que falten sin reemplazar los existentes. `python scripts/inicializar_banlist.py --actualizar` aplica una actualización transaccional únicamente a los registros del archivo, respetando los que tengan una fecha de consulta posterior. No elimina registros ausentes: una retirada oficial requiere revisión y retirada explícita. No ejecutar una actualización sin revisar previamente fuentes, formatos y fechas; el script no comprueba las páginas ni detecta retiradas. La cuenta y la herramienta MCP necesitan permisos de lectura para consultas.

La búsqueda acepta nombres completos y códigos. Para cartas identificadas por código, un nombre sin código solicita aclaración, aunque haya una sola coincidencia registrada, pues puede haber otras ediciones no incluidas. Un resultado ausente significa legalidad desconocida. Las listas se filtran por formato si se solicita uno.

## Evidencia

Carga real en Neon: 27 registros insertados o actualizados. Se comprobó la herramienta MCP con el transporte de memoria del SDK y la conexión real de Neon usando `python comprobar_mcp_banlist.py`: Ancient Den prohibida en Modern, EX1-066 Analog Youth restringida a una copia, OP03-040 Nami prohibida y una carta inexistente desconocida. Esta prueba verifica el servidor y la base juntos; no sustituye una prueba pública después del despliegue. Los datos no se mantienen solos: repetir la revisión antes de presentar la práctica.


## Star Wars Unlimited: Triple Dark Raid

En respuesta a una prueba real se añadió `Triple Dark Raid` para Premier. El editor [anunció su suspensión en 2025](https://starwarsunlimited.com/articles/suspension-update-april-2025) y [explicó que Shadows of the Galaxy rota de Premier con A Lawless Time](https://starwarsunlimited.com/articles/eternally-unlimited), con excepción para una reimpresión en una colección legal. La expansión [salió el 13/03/2026](https://starwarsunlimited.com/products/set-7-a-lawless-time). El registro señala la rotación y la salvedad de reimpresión, sin extrapolar a Eternal. La lista sigue siendo parcial y debe revisarse su vigencia.
