# Entorno base

La copia parte de la práctica 12 del alumno. Incluye código, pruebas, datos de banlist, ejemplos de entrada y el README original. Se excluyeron `.env`, `.venv`, `estado`, `salidas` y los resultados de conversaciones; `.env.example` no contiene claves.

## Arranque previsto en Windows

Desde la carpeta del proyecto:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-verificados.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Si `py` no detecta una instalación de Python, usar la ruta del ejecutable de Python 3.11 instalado en su lugar. El archivo `.env` se configura localmente y no se comparte ni se añade al repositorio. Antes de ejecutar la aplicación con servicios reales habrá que configurar credenciales y confirmar los costes.

## Preparación y resultados del 13 de diciembre de 2026

- Se creó `.venv311` con Python 3.11.9, la misma versión de la práctica de origen. Inicialmente se copiaron paquetes del entorno original; después se descargaron las distribuciones fijadas y se instalaron desde cero en otro entorno aislado para validar la reproducibilidad. Ambos entornos son locales y quedan fuera de la entrega.
- `requirements-base-verificados.txt` registra las versiones presentes en este entorno como referencia. `pip check` no detectó incompatibilidades declaradas. El archivo original `requirements.txt` se conserva.
- En `.venv311`, las pruebas sin interfaz ni módulo de errores de Google terminaron con **69 aprobadas**. Otras **5 pruebas** de tratamiento de errores pasaron por separado.
- Una primera ejecución completa fuera de las restricciones de red pasó 92 pruebas y falló una por tiempo, mientras se descargaban dependencias. La prueba del 429 pasó sola. Al repetir sin esa carga desde el entorno recién instalado, la batería completa pasó: **93 pruebas aprobadas en 11,63 segundos**, incluidas las 18 de Streamlit y el servidor HTTP local. El límite temporal de 3 segundos de la prueba del 429 es sensible a la carga y debe vigilarse en CI.
- Las pruebas de Streamlit usan AppTest y servicios simulados; no constituyen una prueba de navegador ni una demostración con servicios reales.
- Las pruebas citadas usan servicios simulados salvo el servidor HTTP local de la prueba fallida. No se han ejecutado servicios de pago ni conexiones reales a la base de datos.

## Limitaciones iniciales

- La instalación limpia se verificó en Windows con Python 3.11 a partir de las distribuciones descargadas de PyPI. Quedan por validar otras plataformas y los servicios reales. `.venv` es un intento anterior con Python 3.14; `.venv311` es el entorno de trabajo local.
- La instalación inicial y las 93 pruebas indicadas corresponden a `requirements-base-verificados.txt`, antes de añadir PostgreSQL. Tras añadir PostgreSQL y MCP, se instaló `requirements-verificados.txt` en el entorno limpio anterior: la batería completa pasó con 98 pruebas en Windows/Python 3.11. `pip check` no detectó conflictos en el entorno de trabajo. Queda por verificar la instalación en el entorno Linux de AWS.
- Los archivos copiados no incluyen la base PostgreSQL ni los documentos ya indexados en ella; hay que verificar su disponibilidad y procedimiento de carga.
- Las credenciales y cuentas de nube no se han probado. La copia no realiza despliegues ni consume créditos durante su preparación.
- Las pruebas iniciales con servicios simulados no sustituyen una prueba de integración con PostgreSQL, modelos y herramientas reales.
