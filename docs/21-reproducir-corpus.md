# Preparar una base y reglamentos propios

Los reglamentos no se distribuyen en el repositorio. Usa PDF obtenidos de sus titulares y una base PostgreSQL propia con pgvector. Las llamadas a embeddings pueden generar costes.

1. Crea una base y configura `DATABASE_URL` en `.env`; el usuario debe poder crear extensión y tablas, o un administrador debe prepararlas. Para memoria PostgreSQL configura `MEMORIA_BACKEND=postgres` y, opcionalmente, `MEMORIA_DATABASE_URL`.
2. Configura Vertex mediante `GOOGLE_CLOUD_PROJECT`, `USAR_VERTEX=1` y credenciales ADC, o utiliza `USAR_VERTEX=0` y `GEMINI_API_KEY`. Para trazas añade las claves y URL de Langfuse; sin ellas no se envían trazas.
3. Inicializa el esquema, la banlist y la dependencia opcional que extrae texto de PDF:

```powershell
.\.venv\Scripts\python.exe -m pip install pypdf
.\.venv\Scripts\python.exe scripts\inicializar_corpus.py
.\.venv\Scripts\python.exe scripts\inicializar_banlist.py
```

4. Prepara y carga cada PDF. Ejemplo para un reglamento de Magic:

```powershell
.\.venv\Scripts\python.exe scripts\preparar_corpus.py .\mis-reglamentos\magic.pdf --juego magic_the_gathering --salida .\mis-reglamentos\magic-chunks.json
.\.venv\Scripts\python.exe cargar_s19.py .\mis-reglamentos\magic-chunks.json
```

El preparador no modifica la base; el cargador genera embeddings y añade documentos ausentes sin borrar los existentes. Un PDF escaneado sin texto requiere OCR previo. Los identificadores compatibles incluyen `cyberpunk_tcg`, `disney_lorcana`, `flesh_and_blood`, `magic_the_gathering`, `one_piece_card_game` y `star_wars_unlimited`. La fragmentación reproducida no es idéntica a la del corpus original y puede producir resultados diferentes.

La ingesta se verificó con un PDF ficticio, un embedding real y un esquema temporal de Neon que después se eliminó. Después de cargar, inicia Streamlit y formula una pregunta respaldada por el reglamento. Para comprobar MCP, consulta una carta registrada en la banlist; una carta no registrada devuelve legalidad desconocida.
