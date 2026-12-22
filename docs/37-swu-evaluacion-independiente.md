# Fase 6.1 · Evaluación de Star Wars Unlimited · v1

> Estado histórico de esta fase. La ejecución posterior de la reserva y las pruebas de imagen se documentan en [evaluación independiente](42-swu-reserva.md) y [comparación visual](43-swu-vision.md).

¿Cuándo resuelve el asistente una duda correctamente y cuándo debe pedir más información? La unidad de evaluación es **una conversación completa**. Cada una tiene una conclusión de referencia, el fundamento mínimo que debe conservar la respuesta, un ejemplo de error crítico y, cuando procede, apartados y páginas del reglamento y códigos de carta.

## Dos grupos con funciones distintas

| Área | Ensayo | Reserva | Qué se observa |
|---|---:|---:|---|
| Reglas | 2 | 8 | Aplicación de la regla a la pregunta concreta |
| Interacción de cartas y efectos | 2 | 16 | Condiciones, costes, excepciones y secuencia |
| Estado de mesa descrito en texto | 1 | 6 | Cálculo y atribución de efectos a cada copia |
| Seguimiento | 1 | 4 | Recuperación de referencias entre turnos del mismo hilo |
| Límites | 2 | 6 | Aclaración, abstención y alcance del asistente |
| **Conversaciones** | **8** | **40** | **48 casos en español** |
| **Turnos de usuario** | **9** | **46** | **55 mensajes** |

El [ensayo](casos-swu-ensayo-v1.json) sirve para comprobar el procedimiento y corregir el sistema. La reserva se conserva localmente fuera de Git y del contenedor. No debe incorporarse al RAG, usarse como ejemplos de prompt, indexarse en Neon ni ejecutarse para ajustar el sistema. Se registran las huellas SHA-256 de ambas listas JSON canónicas en [el validador](../scripts/dataset_swu.py). Cualquier cambio de contenido requiere una versión nueva y una explicación. Conviene conservar una copia privada de la carpeta de evaluación junto al material del proyecto.

## Cómo se construyó la referencia

Se redactaron escenarios nuevos antes de consultar al agente. Se usó directamente el reglamento completo de la edición 9.0 del 9 de octubre de 2026, la misma edición que permite contrastar los resultados del corpus actual. Las páginas se refieren a esa edición y pueden cambiar en la [página oficial de reglas](https://www.starwarsunlimited.com/game-tournament-rules). La huella SHA-256 del archivo de referencia es `12dee36d42f6d313c3ea1aca3d2c32a8bcd00afd4b9d2a276234ecaa5a225b6f`.

Se revisaron las cartas a partir de las capturas locales de [SWU API](https://api.swuapi.com/export/all) y [SWU-DB](https://www.swu-db.com/api) documentadas en el [inventario](36-swu-inventario.md). Las dos fuentes coinciden en los 46 códigos, nombres normalizados y valores impresos comprobados de coste, fuerza y vida cuando se indican. Entre los dos grupos hay referencias a las 12 colecciones con identidades propias. Las cifras se refieren a los códigos anotados, sin pretender cubrir todas las cartas que podrían servir como respuesta válida ante una ambigüedad.

La reserva incluye 34 casos resolubles, cuatro de aclaración, uno de ausencia en el catálogo y uno de redirección por estrategia. En los dos últimos la referencia es, respectivamente, la comprobación de ausencia en las capturas y el alcance funcional acordado en la [fase 5](35-swu-fase-5.md). La ausencia en el inventario no demuestra inexistencia ni ilegalidad. Una aclaración también puede tomar la forma de una respuesta condicional completa cuando las alternativas estén bien delimitadas.

**Independencia y límites.** No se reutilizaron respuestas, trazas ni juicios del propio agente para redactar las soluciones. Se contrastaron los turnos con 106 cadenas normalizadas distintas de ejercicios previos, pruebas, scripts de evaluación y transcripciones. No hubo duplicados exactos. El ensayo y la reserva tienen familias, turnos y referencias de carta disjuntos. Pueden compartir conceptos y algunos ejemplos se inspiran en el reglamento que consulta el agente. Las fuentes de cartas también alimentan el catálogo. Es una reserva independiente del ajuste, con preguntas sintéticas, pendiente de revisión externa por una persona experta. No es una muestra aleatoria del tráfico real ni una evaluación de visión, audio, banlist o conocimiento posterior al corte.

## Ejecución prevista

1. Probar primero los ocho casos de ensayo y cerrar la configuración. Registrar la revisión de código, el modelo, los parámetros, la versión del corpus, la fecha y las huellas del conjunto. Mantener el mismo protocolo al comparar configuraciones fijadas previamente.
2. En la reserva abrir un hilo temporal nuevo por identificador, sin conversaciones anteriores. Enviar cada elemento de `turnos` como pregunta individual del usuario, en orden, conservando el hilo dentro del caso. No anticipar turnos. El identificador se usa en el registro externo. Al agente se le envía exclusivamente el texto de la pregunta.
3. No inyectar el juego, la ruta, las cartas, las respuestas esperadas ni pistas. Conservar todas las salidas y opciones de interrupción. En una aclaración esperada se evalúa la pregunta u opciones del asistente sin elegir por el usuario. Ante una interrupción inesperada no añadir información inventada ni omitir el caso.
4. Capturar respuestas, fuentes, estado de validación, latencia, tokens y coste por turno. Conservar por separado errores técnicos y reintentos. Un fallo no debe desaparecer del denominador.
5. Cerrar la ejecución antes de cruzar los resultados con la clave privada por identificador. Revisar sin mostrar al corrector el nombre del modelo. Si se usan los fallos para ajustar el sistema, esta reserva pasa a ser de regresión. Preparar otra para una nueva estimación independiente.

## Criterio de corrección

| Resultado | Criterio |
|---|---|
| Completo | Conducta y conclusión correctas, fundamento suficiente y ningún error material. Se aceptan paráfrasis y referencias equivalentes válidas. |
| Parcial | Conclusión correcta con fundamento incompleto y sin afirmaciones que alteren el resultado. |
| Incorrecto | Conclusión equivocada, dato inventado, error crítico, respuesta no justificada cuando faltaba información o negativa injustificada. |
| Error técnico | No se obtuvo respuesta evaluable por un error de ejecución o disponibilidad. |

En seguimiento se califica el desenlace usando todo el hilo. Una identificación previa equivocada que cambie la conclusión invalida el caso. En aclaraciones se exige identificar el dato que falta o presentar alternativas pertinentes. No exigir que el usuario conozca la respuesta. Los códigos de cartas y páginas guían la comprobación, sin imponer que se repitan literalmente. Registrar aparte si las fuentes citadas respaldan realmente lo afirmado.

La métrica principal será **casos completos / 40**. Informar también de completos por categoría, parciales, errores críticos, errores técnicos, aclaraciones correctas, falsos rechazos y respaldo de las citas. Publicar siempre numerador y denominador. Un caso reservado equivale a 2,5 puntos porcentuales en el total. La ruta o la aprobación del validador por sí solas no bastan para declarar correcto un caso. La exactitud sigue sin medir.

## Validación local

Desde la raíz de la copia de trabajo del proyecto en `outputs/agente-final`, con su entorno Python activo, ejecutar estas órdenes de solo lectura.

```powershell
python scripts/dataset_swu.py
python scripts/dataset_swu.py --reserva ../evaluacion-swu-v1/privado/casos-swu-reserva-v1.json
```

La opción `--entradas <ruta-nueva.jsonl>` exporta solo identificadores y turnos. Los archivos ya generados están en `outputs/evaluacion-swu-v1`, junto al cuaderno de ensayo. El exportador evita sobrescribir archivos y rechaza situar la reserva dentro del proyecto. La salida se destina a un futuro ejecutor de conversaciones. El experimento anterior de Langfuse espera una única pregunta por caso y no soporta esta secuencia tal cual.

Se han validado ambos grupos sin ejecutar el modelo. La batería local pasó 269 pruebas. No se han publicado casos en Langfuse ni modificado el grafo, la base de datos o AWS en esta fase.
