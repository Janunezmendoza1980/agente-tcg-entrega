# Fase 4 · Consulta de cartas de Star Wars Unlimited por MCP

El servidor existente `mcp_banlist.py` conserva las herramientas de banlist y ofrece dos consultas de solo lectura sobre el piloto de SOR, SHD y JTL. Tanto el transporte local por stdio como el HTTP privado usan el mismo registro de herramientas y la configuración previa de MCP. El inventario contiene 759 identidades, con las limitaciones de [la importación inicial](32-swu-fase-3.md).

## Probar la elección en el chat

Con el entorno del proyecto activo y `DATABASE_URL` configurada, ejecutar `python -m streamlit run app.py`. En el chat escribir **Ficha SWU Darth Vader**. También se admite `/carta swu Darth Vader`. Estas dos formas de consulta evitan la clasificación generativa. La aplicación conserva los requisitos de configuración del asistente.

| Opción del piloto | Tipo | Coste | Código |
|---|---|---:|---|
| Jefe del Escuadrón Victor | Líder | 6 | JTL-006 |
| Azote de escuadrones | Unidad | 6 | JTL-142 |
| Lord Oscuro de los Sith | Líder | 7 | SOR-010 |
| Al mando de la Primera Legión | Unidad | 7 | SOR-087 |

La interfaz muestra un botón por opción y permite cancelar. Tras elegir SOR-087, la respuesta conserva el código, título, atributos y texto de esa unidad. Con **Ficha SWU SOR-087** se recupera directamente. En la terminal se puede escribir el número, el código o 0 para cancelar. Las coincidencias parciales también requieren confirmación, aunque haya un solo resultado. Si la lista se trunca, se indica el total y se puede cancelar y precisar el nombre.

## Contrato de lectura

| Herramienta | Parámetros | Respuesta |
|---|---|---|
| `buscar_cartas_swu` | `consulta`, `idioma` (es/en), `tipo` opcional (p. ej. unidad o líder), `limite` (1–12, 8 por defecto) | Estado, total y candidatas con referencia, subtítulo, tipo, coste y coincidencia exacta. |
| `consultar_cartas_swu` | `referencias` (texto o lista de 1–12), `idioma` (es/en), `detalle` (ficha, notas o completo) | Resultados en orden de entrada y fichas por UUID. Dos referencias a una carta comparten la ficha. |

Se aceptan nombres en los dos idiomas, subtítulos, códigos como SOR-087, SOR_087 y SOR-T001, y UUID del inventario. La búsqueda ignora acentos, espacios, signos y mayúsculas. La consulta en lote prioriza los títulos exactos. Los cuatro estados son `identificada`, `ambigua`, `parcial` y `sin_coincidencia`. Una ausencia en el piloto no indica prohibición ni inexistencia. No se almacenan códigos alternativos de todas las impresiones.

El modo `ficha` incluye el texto de juego con las correcciones aplicables y las erratas. El modo `notas` incluye las aclaraciones y erratas sin el bloque de habilidades. El modo `completo` combina ambos. Los datos se leen con consultas parametrizadas en una transacción de solo lectura. Las notas se filtran por fecha de vigencia. Cada zona identifica su idioma y si se ha corregido. Una corrección inglesa prevalece sobre una traducción desactualizada. Se conserva el idioma de respaldo de cada nota. El pilotaje puede aparecer en `accion_epica`.

Ejemplo con el cliente del proyecto en Python, tras cargar la configuración local.

```python
import config
from cliente_mcp_banlist import buscar_cartas_swu, consultar_cartas_swu

opciones = buscar_cartas_swu("Darth Vader", tipo="unidad")
cartas = consultar_cartas_swu(["SOR-087", "Vanguardia de TIE Forasteros"])
notas = consultar_cartas_swu("JTL-094", detalle="notas")
```

## Integración con LangGraph

1. El router conserva la ruta de reglas. Para SWU recoge las referencias explícitas y distingue una petición de ficha de una interacción de reglas. Los comandos de ficha usan el router local.
2. El nodo `buscar_swu` realiza una única consulta MCP para el lote. El resultado se guarda antes de interrumpir. El nodo `elegir_swu` solicita con `interrupt` las elecciones pendientes en el orden de entrada. Solo acepta una opción ofrecida o la cancelación.
3. Streamlit reanuda el mismo hilo con `Command(resume=...)`. Si hay varias referencias dudosas, pide una decisión por cada una. La consulta por UUID recupera en conjunto las fichas que faltan. La pregunta queda en el mismo turno y el historial de LangGraph incluye las identidades elegidas.
4. Si solo se pide la ficha, se presenta directamente con su fuente. Para dudas de reglas se envían las fichas al CRAG y al validador separadas del reglamento y de las imágenes. El catálogo no acredita por sí solo una cita del reglamento. La banlist conserva su ruta independiente.
5. La selección pendiente queda vinculada al hilo. El siguiente turno reinicia los campos de trabajo. El reconocimiento visual especializado y la resolución general de referencias entre turnos siguen pendientes de la fase 5.

## Evidencias locales

- Suite de 234 pruebas superada, con 19 casos nuevos. Incluye la selección de dos referencias, el rechazo de códigos ajenos, la cancelación, el aislamiento de hilos, el cambio de juego y la interacción de Streamlit con el grafo.
- `python comprobar_mcp_swu.py` prueba el cliente real contra el inventario configurado. Se comprobó stdio con Neon, un lote de 12 referencias, búsqueda bilingüe, UUID, notas, fichas, aspectos dobles, reverso, pilotaje y contrabando.
- Una prueba de Streamlit con el grafo y el servidor MCP reales, historial de prueba y acceso de lectura a Neon presentó cuatro botones de Vader. Elegir SOR-087 recuperó el texto con el símbolo de Maldad sin repetir la pregunta. Se aisló la llamada al modelo y se usó la ruta determinista.
- Se comprobó localmente el formato de las 759 fichas de la captura. Esto no evalúa la exactitud de las traducciones ni el razonamiento de Gemini. No se ha desplegado esta versión en AWS.
