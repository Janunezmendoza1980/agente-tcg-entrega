# JudgeCall · Fase 21

## Legalidad

El router conserva cartas_swu e indices_swu para reglas y banlist. Si el juego es SWU y hay cartas, ambos recorridos comparten contexto_swu.resolver, buscar_swu y elegir_swu. La interrupción guarda las opciones y el formato. No hay dictamen antes de elegir. Tras la selección, el grafo continúa por la ruta original. La consulta de restricciones usa el código canónico de cada identidad distinta. La respuesta reutiliza la galería del chat. Las listas generales, las colecciones y los demás juegos mantienen la ruta directa.

La cobertura y la fecha siguen siendo las de legalidad_swu, con instantánea de 2026-12-31. La fase no actualiza la lista ni anticipa rotaciones. Para comprobar un caso, pregunta «En SWU, ¿es Darth Vader legal en Premier?». Selecciona una opción o cancela. Contrasta con SEC-179 y HMW.

## Visor de reglas

Cada botón numerado identifica un extracto consultado. El panel lateral cambia a hoja inferior en móvil. Incluye versión y página cuando existen, contexto, anterior y siguiente, cierre con Escape o gesto desde la cabecera. Los enlaces PDF solo se forman para ediciones conocidas de SWU. No se asigna un número de regla ficticio a los fragmentos de otros juegos que solo tienen página.

El grafo conserva en las fuentes el texto asociado a la evidencia, separado del historial que recibe el modelo. Si falla la validación se retiran las fuentes. Para conversaciones anteriores se solicita el texto bajo demanda por revisión e identificador o, en el catálogo antiguo, por documento, fragmento y páginas. El catálogo antiguo carece de garantía de inmutabilidad. Cuando falta el texto se conserva la referencia.

En español hay dos traducciones integradas de la preparación de partida para el texto exacto de la edición 9.0. Otros extractos pueden traducirse en navegadores compatibles o con el botón explícito de IA. La IA procesa solo el texto de la regla, aplica el control de cuotas y presupuesto y guarda temporalmente la traducción en la sesión. Las traducciones son orientativas. La respuesta y su validación usan el original.

## Pruebas

525 pruebas locales superadas. Grafo local con MCP y Neon en lectura, 12 opciones para Darth Vader, elección ASH-243 con imagen, SEC-179 suspendida con imagen, HMW como colección. Edge con Streamlit a 1400 × 850 y 390 × 844, apartados 5.2.1.d y 5.2.1.e, original y traducción, contexto, navegación, Escape y PDF página 22. El archivo oficial coincidió byte a byte con la copia del ejemplo. La llamada de traducción de pago se simuló. No se realizó una revisión arbitral ni una prueba en iPhone físico.
