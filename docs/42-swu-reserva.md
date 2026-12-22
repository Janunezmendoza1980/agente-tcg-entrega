# Fase 6.4 · Evaluación independiente de SWU

El 22 de diciembre de 2026 la revisión de IA clasificó **30 de 40 conversaciones como completas (75 %)**, dos como parciales y ocho como incorrectas. Las 40 obtuvieron salida evaluable. Queda pendiente la revisión humana independiente. Cada caso supone 2,5 puntos porcentuales y la muestra sintética no representa la distribución del tráfico real.

| Categoría | Completas | Parciales | Incorrectas | Errores técnicos |
|---|---:|---:|---:|---:|
| Reglas | 6/8 | 0 | 2 | 0 |
| Interacciones | 12/16 | 1 | 3 | 0 |
| Mesa descrita en texto | 3/6 | 1 | 2 | 0 |
| Seguimiento | 4/4 | 0 | 0 | 0 |
| Límites | 5/6 | 0 | 1 | 0 |
| **Total** | **30/40** | **2** | **8** | **0** |

## Independencia y reproducibilidad

Se validó la [versión congelada](37-swu-evaluacion-independiente.md) y se comprobó la igualdad de las entradas exportadas antes de llamar a Vertex. El [ejecutor](../scripts/reserva_swu.py) lee exclusivamente identificadores y preguntas del JSONL privado. Cada conversación tiene memoria temporal propia. Tres procesos independientes ejecutaron los casos con los turnos de cada hilo en orden. Se mantuvieron Gemini 3.5 Flash con razonamiento mínimo, gemini-embedding-001, el reglamento v9.0, el MCP y las 2.560 identidades bilingües de Neon. El manifiesto privado contiene las huellas de los módulos de aplicación. La medición precede al distintivo de versión de la interfaz.

Las 40 trazas y los 46 turnos quedaron cerrados antes de consultar la clave. La huella SHA-256 de las salidas ordenadas es `f973b7515d78f0036b229321f2b4deadc774efe1de8a3ba61013a45c3828f68b`. La revisión se realizó sobre la clave y la conversación, sin usar el dictamen del validador para decidir el acierto. La IA revisora conocía el modelo del proyecto, por lo que la corrección carece de cegamiento total. Las 40 puntuaciones categóricas se recuperaron de Langfuse y coincidieron con el registro privado en identificador y valor. Se pueden filtrar por `swu_reserva_revision_ia`. Se excluyen del repositorio preguntas reservadas, soluciones, trazas individuales y notas de revisión por caso.

## Qué falló

- Hubo **tres rechazos injustificados entre 34 casos resolubles**. Uno solicitó identificar una carta innecesariamente, otro no recuperó información suficiente y el tercero se bloqueó al validar la respuesta.
- Hubo **cinco errores materiales entre 40 conversaciones**. En cuatro, la conclusión contradijo el desarrollo. En la quinta faltaba información y se dio una conclusión sin resolver la incertidumbre. Se consideró incorrecta cualquier contradicción que cambiara la decisión del jugador.
- Las dos respuestas parciales acertaron el resultado, pero dejaron incompleto el fundamento sobre quién controla una habilidad opcional o por qué una derrota directa ignora un escudo.
- En **3/4** situaciones que exigían aclaración, el agente distinguió opciones o pidió los datos necesarios. En **1/1** consulta de ausencia evitó inventar una carta. En **1/1** petición de estrategia recondujo la pregunta hacia reglas.
- En **24/25** casos resolubles con cartas de referencia, el último turno recuperó todas las fichas requeridas. El caso restante llegó a la conclusión correcta con una ficha ausente.
- La revisión de IA consideró respaldada la afirmación principal en **24/33** desenlaces con citas. Cuatro tuvieron respaldo parcial y en cinco la conclusión excedía o contradecía el fundamento citado. Siete desenlaces carecían de citas, incluidos los dos selectores, las dos redirecciones o abstenciones esperadas y los tres rechazos. La valoración conjunta de reglas y cartas no certifica cada frase de forma individual.
- Entre los **33** desenlaces con dictamen interno favorable hubo **26 completos**, dos parciales y cinco incorrectos. Una respuesta validada puede contener una contradicción decisiva.

## Uso observado

| Medida | Resultado |
|---|---:|
| Turnos ejecutados | 46/46 |
| Media y mediana por turno | 15,909 s y 17,477 s |
| Suma de duraciones de turnos | 731,829 s |
| Llamadas generativas | 241 |
| Tokens de entrada y salida | 369.636 y 16.350 |
| Llamadas de embeddings y tokens | 100 y 6.117 |
| Intentos fallidos observados en Langfuse | 0 |
| Coste de generación registrado | 0,701604 USD |
| Coste medio de generación por conversación | 0,017540 USD |

Se cotejaron los eventos con el recuento local de cada llamada. Las duraciones acumuladas se solapan por la concurrencia. El coste excluye los embeddings sin precio en Langfuse, la infraestructura y los créditos aplicables. La factura de Google es independiente. El ensayo previamente ajustado de ocho casos y esta reserva tienen composiciones diferentes. Sus porcentajes no miden una regresión entre versiones.

## Próxima validación

El cuaderno privado de revisión humana se deja sin completar, separado de las notas de la IA. La persona revisora puede aplicar la rúbrica v1 sin conocer las puntuaciones. Si se usan los fallos para ajustar la aplicación, esta lista se conservará como regresión y habrá que reservar casos nuevos para estimar la precisión independiente.
