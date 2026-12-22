# Fase 4.1 · Imágenes de las cartas de SWU

## Uso local

Escribe **Ficha SWU Darth Vader** para comparar las cuatro opciones del piloto. Pulsa sobre una imagen para ampliarla. En los líderes, **Voltear** alterna entre las dos caras tanto en la galería como en el visor. **Elegir** reanuda la consulta. También puedes probar **Ficha SWU SOR-087** para ver la ficha individual y abrir sus seis aclaraciones, o **Ficha SWU SOR-010** para comprobar el reverso.

La galería aparece en las respuestas nuevas con cartas identificadas. Los mensajes anteriores sin esos metadatos conservan su presentación. Para las interacciones se muestran las cartas juntas sobre la respuesta. Este trabajo se refiere al inventario. La identificación de fotografías y la lectura de la mesa pertenecen a la fase 5.

## Datos y migración

El importador de la [fase 3](32-swu-fase-3.md) utiliza los campos por idioma de [Team Zura](https://github.com/Team-Zura/swu-cards-json) correspondientes a cada código de referencia. El piloto sigue reuniendo las impresiones equivalentes bajo la misma identidad. Los campos opcionales de `public.swu_texto` son `imagen_anverso_url` e `imagen_reverso_url`. Las fichas de una sola cara tienen el reverso a NULL. Los binarios de las cartas permanecen en el CDN. Los adjuntos privados del usuario siguen su propio circuito.

La migración se ejecuta con el mismo comando de importación y la captura original. Completa únicamente los campos de imagen vacíos. La comprobación de igualdad del lote y la transacción protegen los textos y atributos ya cargados. La sustitución de enlaces no vacíos que cambien en origen requerirá una revisión en la fase de sincronización.

| Comprobación | Español | Inglés |
|---|---:|---:|
| Anversos | 759 | 759 |
| Reversos | 54 | 54 |
| Respuestas HTTP 200 con tipo PNG y tamaño positivo | 813 | 813 |

Se actualizaron 1.518 filas. La segunda ejecución modificó cero y la consulta independiente confirmó que todos los reversos corresponden a cartas de doble cara. La comprobación del 22 de diciembre de 2026 usó HEAD en los 1.626 enlaces. Verifica la disponibilidad en ese momento, sin revisar visualmente la identidad de cada archivo. No se debe simplificar la doble barra que usan determinadas rutas.

## Del servidor a la pantalla

1. Las herramientas de [consulta MCP](33-swu-fase-4.md) devuelven un campo `imagenes` por candidata y ficha, agrupado por `anverso` o `reverso`, y por `es` o `en`. Se admiten únicamente rutas PNG de HTTPS bajo `cdn.starwarsunlimited.com`.
2. El nodo de selección separa los datos de presentación en `galeria_swu`. Los mensajes del modelo, la consulta del reglamento y las evidencias del validador omiten las URL de imagen. El historial web conserva la información necesaria para volver a mostrar las fichas.
3. El [componente de Streamlit](https://docs.streamlit.io/develop/api-reference/custom-components/st.components.v2.component) crea los controles en el navegador. Los valores externos se insertan como texto, las URL se validan de nuevo y las peticiones de imagen usan `no-referrer`. El CDN recibe la petición del navegador y su dirección IP. La caché se rige por las cabeceras del servidor.
4. Si el anverso o el reverso falla en español, se prueba la misma cara en inglés. Si también falla, se conserva la selección y la información textual. Para cartas corregidas se avisa de que la impresión puede diferir del texto vigente.

## Verificación y límites

- Se probó el servidor MCP local contra Neon y se usó una muestra de sus respuestas en Edge con Streamlit, el grafo y servicios de prueba. Se verificaron la selección de SOR-087, las seis aclaraciones, la ampliación y el reverso del líder JTL-006. Se probó la presentación de dos cartas a 390 píxeles de ancho y se simularon fallos de red primero en español y después en ambos idiomas.
- La integración se ha probado en local. Antes de publicar la aplicación hay que confirmar los permisos para mostrar las imágenes. La [política de Asmodee North America](https://images-cdn.fantasyflightgames.com/filer_public/51/c8/51c8035b-240e-4a12-8ab6-a7b34b97c819/ip_policy_2024_aug20.pdf) excluye la propiedad intelectual de terceros como Star Wars y no concede una licencia para utilizarla en una aplicación. La accesibilidad del CDN no demuestra autorización.
- Para reproducir las pruebas de contrato y las comprobaciones del catálogo se usan `python -m pytest -q` y `python comprobar_mcp_swu.py`. El segundo comando necesita la configuración de Neon.
