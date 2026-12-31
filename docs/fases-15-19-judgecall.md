# JudgeCall · Colecciones, legalidad, títulos e inglés

Versión candidata del 31 de diciembre de 2026. La integración de la mascota se describe en [fase 14](phase14-jc.md).

## 15. Identificación de cartas

El MCP admite colección explícita en buscar_cartas_swu y filtros por referencia en consultar_cartas_swu. Las 14 siglas locales se resuelven con sus alias de colecciones_swu.py. Se busca en las referencias de impresión antes de limitar las coincidencias, manteniendo una sola ficha. La selección de carta usa los códigos ofrecidos por el servidor. No hay migración ni importación adicional.

| Pregunta o referencia | Resultado observado |
| --- | --- |
| Ficha SWU Vader de HMW | HMW-007 y HMW-043 |
| SWU card Vader from Homeworlds | Mismas opciones. Al elegir HMW-007 aparece Might of the Empire |
| líder Vader de Mundos de origen | HMW-007 |
| unit Vader from HMW | HMW-043 |

## 16. Legalidad por formato

El MCP de producción debe actualizarse junto con el chat. La ruta consultar_banlist usa una instantánea en legalidad_swu.py para SWU y conserva las otras fuentes para el resto. [Lista de FFG](https://www.starwarsunlimited.com/set-rotation-and-card-legality) revisada el 31 de diciembre de 2026. No se consulta la página en cada turno. Al actualizar, comprobar las pestañas de cada formato, contrastar códigos en Neon y actualizar FECHA, SETS, SUSP y sus pruebas.

| Formato | Colecciones | Cartas suspendidas |
| --- | --- | --- |
| Premier | JTL LOF IBH SEC LAW ASH HMW IC27 | SEC-179 ASH-011 ASH-052 ASH-079 ASH-248 |
| Eternal | SOR SHD TWI JTL LOF IBH SEC LAW TS26 ASH HMW IC27 | JTL-024 |

La suspensión tiene prioridad. Una reimpresión permitida puede mantener la legalidad de una carta de un set rotado. SOR-112 y ASH-122 son un ejemplo de prueba. No se infiere la legalidad de Draft o Sealed a partir del set actual. No existe calendario histórico o futuro en esta versión. Los filtros de fechas son conservadores y no cubren todas las expresiones naturales. Para identidades ambiguas en legalidad se solicitan códigos.

## 17. Títulos

En el primer mensaje de texto autenticado con IA se pide un resumen antes de guardar. Vertex usa el modelo general, un intento, hasta 700 caracteres de entrada y 55 de título. Se contabiliza con la autorización del turno. Las fichas exentas de IA y los errores mantienen el título local. En audio o imágenes sin texto se usa el contenido recuperado cuando finaliza el turno sin interrupción. Los títulos previos se conservan. Prueba sintética real de Vertex en inglés con resultado «Using leader abilities while exhausted».

## 18. Español e inglés de Estados Unidos

Preferencia por sesión y parámetro lang, sin columnas nuevas en Neon. Los recursos compartidos leen el idioma del contexto del turno. Se conserva el idioma original del historial. Las solicitudes nuevas usan la lengua elegida para las fichas, el resumen, las respuestas y la preferencia del CDN. Si falta la imagen preferida se intenta el idioma alternativo. El selector está junto a Ajustes. La cuenta, los controles de gasto y los permisos de audio son los mismos.

## 19. Verificación y límites

- 507 pruebas locales superadas con Python 3.11 y pytest. Incluyen resolución bilingüe, restricciones por formato, reimpresión, aislamiento de idioma y fallo de títulos.
- Edge local con servicios simulados, 1366 × 768 y 390 × 844. Historial, cambio a inglés, nueva conversación, ejemplo, progreso sin sugerencias y respuesta.
- MCP local con lecturas de Neon. Se verificaron en inglés las seis cartas suspendidas y HMW-007. SHD-194 figura fuera de Premier por rotación y legal en Eternal.
- Siete consultas del grafo con memoria efímera y servicios reales. Dos elecciones de Vader ES/EN, suspensión de ASH-079, lista de Premier, mano inicial en inglés (seis cartas), rotación de SOR y límite para la próxima rotación. Son pruebas funcionales puntuales. No miden precisión estadística ni revisión humana.
- Pendiente de comprobación exhaustiva de traducciones en mensajes excepcionales, investigación, audio y panel autenticado. No se ha probado la persistencia a través de un nuevo inicio OAuth.

## Puesta en servicio pendiente

La rama de pruebas no dispara el despliegue. Antes de pasar a main, confirmar acceso a AWS y al proveedor DNS de judgecall.app. Inventariar la distribución, certificados, alias, OAuth, URLs de salida y DNS existentes. Preparar TLS, validar por DNS y conservar el acceso anterior durante la transición. Comprobar el dominio raíz, las redirecciones, el acceso Google y local, el cierre de sesión, el chat autenticado, la versión y el MCP. Conservar configuración anterior y revisión d1da52a para reversión. No activar servicios adicionales de pago.
