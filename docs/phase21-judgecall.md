# JudgeCall · Fase 21

## Legalidad

El router conserva cartas_swu e indices_swu para reglas y banlist. Si el juego es SWU y hay cartas, ambos recorridos comparten contexto_swu.resolver, buscar_swu y elegir_swu. La interrupción guarda las opciones y el formato. No hay dictamen antes de elegir. Tras la selección, el grafo continúa por la ruta original. La consulta de restricciones usa el código canónico de cada identidad distinta. La respuesta reutiliza la galería del chat. Las listas generales, las colecciones y los demás juegos mantienen la ruta directa.

La cobertura y la fecha siguen siendo las de legalidad_swu, con instantánea de 2026-12-31. La fase no actualiza la lista ni anticipa rotaciones. Para comprobar un caso, pregunta «En SWU, ¿es Darth Vader legal en Premier?». Selecciona una opción o cancela. Contrasta con SEC-179 y HMW.

## Visor de reglas

Cada botón numerado identifica un extracto consultado. El panel lateral cambia a hoja inferior en móvil. Incluye versión y página cuando existen, contexto, anterior y siguiente, cierre con Escape o gesto desde la cabecera. Los enlaces PDF solo se forman para ediciones conocidas de SWU. No se asigna un número de regla ficticio a los fragmentos de otros juegos que solo tienen página.

El grafo conserva en las fuentes el texto asociado a la evidencia, separado del historial que recibe el modelo. Si falla la validación se retiran las fuentes. Para conversaciones anteriores se solicita el texto bajo demanda por revisión e identificador o, en el catálogo antiguo, por documento, fragmento y páginas. El catálogo antiguo carece de garantía de inmutabilidad. Cuando falta el texto se conserva la referencia.

En español hay dos traducciones integradas de la preparación de partida para el texto exacto de la edición 9.0. Los demás extractos muestran el original. Se ha retirado el botón de traducción del dispositivo. Consultar el visor no consume cuota de JudgeCall. Las traducciones son orientativas. La respuesta y su validación usan el original.

## Pruebas

525 pruebas locales superadas. Grafo local con MCP y Neon en lectura, 12 opciones para Darth Vader, elección ASH-243 con imagen, SEC-179 suspendida con imagen, HMW como colección. Edge con Streamlit a 1400 × 850 y 390 × 844, apartados 5.2.1.d y 5.2.1.e, original y traducción, contexto, navegación, Escape y PDF página 22. El archivo oficial coincidió byte a byte con la copia del ejemplo. No se realizó una revisión arbitral ni una prueba en iPhone físico.

## Fuentes de la respuesta

Fuentes consultadas agrupa cartas y reglas. Se cuenta una vez cada código de carta y cada entrada navegable del visor. Las referencias externas se conservan. Los enlaces azules del mensaje abren el visor de ese turno sin desplegar la lista. Las citas de texto solo se enlazan si se puede identificar un único destino. Las imágenes se amplían al pulsar el nombre de la carta sin repetir la galería.

## Fase 21.6 · Legalidad y suspensiones

La consulta general agrupa las cartas por formato. El grafo solicita al catálogo MCP los códigos de las suspendidas en lote y reutiliza la galería. Las cartas de la lista no se convierten en selecciones implícitas del turno siguiente.

Se utiliza la última lista completa incorporada por formato. Premier y Eternal usan la instantánea del 31 de diciembre de 2026. Twin Suns usa la sección TR 9.3.1 de la guía 1.6 del 20 de noviembre de 2026. Las actualizaciones requieren incorporar nuevas fuentes. Una lista vacía posterior sustituye a la anterior solo para su formato.

Se superaron 532 pruebas locales. En la reproducción en español e inglés con Neon y MCP, la consulta general devolvió cinco imágenes de Premier y una de Eternal. Data Vault resultó legal en Twin Suns y suspendida en Eternal. Se verificaron los enlaces del visor y la ampliación de imágenes en Edge con anchos de 390 y 1400 píxeles.

## Fase 21.7 · Referencias compactas

El visor reúne las referencias por documento, edición y regla. Enlaza la regla principal y sus apartados en una fila. Los fragmentos consecutivos de una misma regla se ordenan antes de separar los apartados. Las citas de varias páginas generan enlaces independientes. Si una página contiene varias reglas recuperadas, el visor ofrece las candidatas. La lógica se aplica al presentar el mensaje y conserva las fuentes y respuestas originales.

Pruebas locales. Pasaron 535 pruebas. Para el caso de Darth Sion y Director Krennic se comprobaron los fragmentos de Neon de las reglas 8.11.1, 7.6.14 y 6.3.5. La continuación de la página 27 contiene el apartado e de 6.3.5. En una vista de prueba con Streamlit y Edge, los doce enlaces de reglas quedaron en tres filas. El índice de reglas midió 100 px de alto a 1400 px de ancho de pantalla y 107 px a 390 px, sin desbordamiento horizontal. También se probó una página con dos posibles destinos.

### Ajustes de lectura

El índice ordena las reglas numéricamente por documento. El visor usa texto de 15 px y separa los apartados en párrafos. «Ver regla completa» resalta el apartado elegido y «Otras reglas consultadas» permite consultar las demás referencias de esa edición. Pasaron 536 pruebas locales. En Edge a 1400 y 390 px se comprobó la navegación por las reglas 6.3.5, 7.6.14 y 8.11.1, los cinco apartados de 6.3.5, el resaltado y el selector de citas ambiguas.
