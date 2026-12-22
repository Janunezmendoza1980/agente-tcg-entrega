# Fases 6.5 y 6.6 · Costes y reconocimiento visual

**El flujo con inventario gastó un 36,0 % menos en generación y tardó un 15,8 % menos en conjunto. Resolvió cuatro de nueve preguntas frente a siete de nueve en la versión anterior.** Una parte del ahorro procede de respuestas que terminan antes de resolver la consulta.

El 22 de diciembre de 2026 se ejecutaron nueve pares de consultas con [el comparador](../scripts/comparar_vision_swu.py), un hilo nuevo por pregunta y las mismas imágenes verificadas por SHA-256. A corresponde al código [f40eabd](https://github.com/Janunezmendoza1980/agente-tcg-entrega/commit/f40eabd68eeeccc54d262da53b9dc23c2aaf8871) sin inventario. B corresponde a la versión que identifica la carta, la consulta mediante MCP y recupera su ficha de Neon. Se mantuvieron Gemini 3.5 Flash con razonamiento mínimo, el reglamento y el entorno de ejecución. El orden A/B se alternó por caso. La comparación incluye cambios del grafo y de recuperación entre las versiones. Una ejecución por entrada no permite separar sus efectos ni garantizar mejoras de latencia. Algunas mediciones coincidieron con otros ensayos.

| Magnitud | A · Anterior | B · Inventario |
|---|---:|---:|
| Tokens de entrada en la lectura visual | 12.392 | 12.582 |
| Tokens de salida de la lectura visual | 4.748 | 778 |
| Entrada de generación en todo el grafo | 117.578 | 85.863 |
| Salida de generación en todo el grafo | 7.929 | 3.300 |
| Llamadas generativas | 67 | 53 |
| Embeddings, llamadas y tokens | 26 y 5.359 | 20 y 1.790 |
| Tiempo acumulado | 178,704 s | 150,499 s |
| Mediana | 19,094 s | 17,860 s |
| Generación registrada en Langfuse | 0,247728 USD | 0,1584945 USD |

La lectura visual reduce un 83,6 % la salida, aunque la entrada visual sube un 1,5 %. La entrada de generación del grafo completo cae un 27,0 % y la salida un 58,4 %. Se conciliaron las 18 trazas con los recuentos locales, sin intentos fallidos observados. Langfuse no aporta precio para los embeddings. Quedan fuera infraestructura y créditos. Se conserva el fichero local de tarifas original.

| Material | A · s | B · s | A · USD | B · USD | Resultado de la revisión IA |
|---|---:|---:|---:|---:|---|
| Cal Kestis | 16,812 | 22,796 | 0,019272 | 0,015294 | Ambas se abstienen |
| The First Legion | 25,438 | 16,391 | 0,0224715 | 0,014865 | A resuelve, B se abstiene |
| Improvised Identity | 19,094 | 8,312 | 0,0252225 | 0,005001 | A resuelve, B confunde el rasgo con el subtítulo |
| Arena Nexu | 19,828 | 20,406 | 0,0274665 | 0,0241515 | Ambas resuelven |
| Outland TIE Vanguard | 23,844 | 19,578 | 0,025590 | 0,0219375 | Ambas resuelven |
| Darth Vader | 16,547 | 15,703 | 0,0188025 | 0,015450 | Ambas se abstienen |
| Triple Dark Raid | 16,828 | 9,125 | 0,024030 | 0,0050415 | A resuelve, B pide confirmación |
| Dos cartas | 18,766 | 20,328 | 0,0398265 | 0,0291585 | Ambas resuelven |
| Mesa simulada | 21,547 | 17,860 | 0,0450465 | 0,0275955 | Ambas resuelven |

## Dónde se pierde precisión

Para comprobar cuánto influye el abandono temprano se analizaron por separado los cuatro escenarios que ambas versiones resolvieron. El coste pasó de 0,1379295 a 0,102843 USD (−25,4 %) y el tiempo conjunto de 83,985 a 78,172 segundos (−6,9 %). Esta selección posterior al ensayo permite interpretar el ahorro, con el sesgo inherente a elegir solo aciertos comunes. El [registro agregado](evidencias/swu-evaluacion-20261222.json) conserva las cifras de los dos análisis.

Se evaluaron siete imágenes individuales, una composición con dos cartas y una mesa simulada con tres posiciones. El criterio de identificación exige coincidencia de la identidad recuperada con la referencia, incluso para copias repetidas. La versión B recuperó 5/7 cartas individuales y las 5/5 posiciones de las dos composiciones, **10/12 posiciones** en total. En ASH-230 y SHD-194 interpretó los rasgos Gambit y Tactic como subtítulos. En los dos casos evitó atribuir una ficha incorrecta. Tres consultas adicionales recuperaron la carta, pero no llegaron a una respuesta de reglas. Conviene distinguir las abstenciones de los fallos de lectura.

En la mesa controlada se observaron correctamente los tres contadores de daño (1, 2 y 3) y las posiciones de ambas unidades derrotadas. La fotografía de una partida física sigue sin evaluar. La carpeta de entradas, los adjuntos disponibles de la práctica original y la sesión indicada aportaban imágenes de cartas sueltas. Las dos composiciones son sintéticas. Para evaluar mesas reales hacen falta fotos con permiso, una anotación previa de cartas, copias, orientación y daños, y dudas concretas sobre una interacción. Deben registrarse reflejos, solapamientos, zonas ilegibles y solicitudes de aclaración. No se asigna una puntuación a esa prueba pendiente.

La evaluación visual no usa las 40 conversaciones reservadas. Los datos brutos quedan fuera del repositorio. El comparador recibe la versión anterior, la actual, un JSON local con las rutas de imágenes en el orden de las preguntas y una carpeta de salida externa. Requiere la opción explícita `--ejecutar`.
