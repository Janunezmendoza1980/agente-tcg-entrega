# SWU · Protección de autocorrecciones

Base 528cd6a. Cambio local en dictamen_swu.py. Se mantiene Gemini 3.5 Flash.
Solo afecta a dictámenes SWU que usan validar. No cambia fichas directas, eventos,
legalidad, búsquedas, persistencia ni el número máximo de correcciones (una).

El generador declara el tipo de veredicto además de conclusión, fundamentos con
fuentes y operaciones. La revisión habitual recibe las referencias de regla, la
equivalencia existente Formidable/Overwhelm cuando procede y, en la segunda
revisión, la decisión anterior. Clasifica los fallos por identidad, cara,
habilidad, condición, excepción, secuencia, operandos, resultado, coherencia,
citas y alcance. El programa comprueba códigos, fuentes existentes, polaridad
explícita, algunas confusiones de términos, dominios y aritmética. La aplicabilidad
de la cara, premisas, citas y excepciones sigue requiriendo juicio semántico.

Ante inversión de clase, cambio de operaciones o cantidades, inversión semántica
detectada por la segunda revisión o contradicción con evidencia, se permite
un contraste de hasta 350 tokens y un solo intento. Puede ratificar el primer
texto tras refutar el rechazo, autorizar la corrección revalidada o abstenerse.
Exige fuente del turno y extracto literal de al menos 12 caracteres de la regla
o texto/nota de la carta. Una coincidencia literal garantiza procedencia, no
implicación lógica. Un fallo determinista no se revoca. Sin resolución el grafo
conserva su mensaje de incertidumbre y retira fuentes. Ante un fallo de servicio
se mantiene el tratamiento de error técnico. El contraste usa el mismo modelo,
por lo que puede compartir sesgos. No se garantiza detectar toda inversión implícita.

El span Control de dictamen SWU usa la política de privacidad existente y
registra categorías inicial/final, motivo, controles fallidos, inversión, contraste
y resultado. No adjunta borradores, extractos, razonamientos ni datos personales.
El registro se comprobó con un doble local, sin exportar trazas.

## Evidencia local

549 pruebas pasaron en 23,85 s con Langfuse desactivado. Para repetir, ejecutar
python -m pytest -q tests desde el entorno del proyecto. Los 13 casos de
tests/test_control_dictamen.py cubren las protecciones. Se adaptaron cuatro
archivos de pruebas existentes al contrato nuevo, incluida la prueba de inversión
que ahora aporta una regla para autorizar el cambio.

Comparación local contra 528cd6a con respuestas de modelo prefijadas, misma
pregunta sobre Formidable, un fragmento sintético y 300 repeticiones por caso.
Cada tiempo es la mediana en ms de validar con pedir sustituido, sin red.
Las llamadas son solicitudes lógicas a partir de la primera revisión.

| Escenario | Antes | Ahora | Llamadas | ms antes → ahora |
|---|---|---|---|---|
| Acierto directo | acepta | acepta | 1 → 1 | 0,0037 → 0,0101 |
| Falso rechazo y Abrumar | cambia | ratifica con prueba | 3 → 3 | 0,0573 → 0,0856 |
| Inversión sin prueba | cambia | duda | 3 → 4 | 0,0573 → 0,0854 |
| Inversión justificada | cambia | cambia | 3 → 4 | 0,0576 → 0,0881 |
| Ampliación compatible | amplía | amplía | 3 → 3 | 0,0575 → 0,0798 |
| Cambio de destinatario sin prueba | cambia | duda | 3 → 4 | 0,0581 → 0,0873 |

Decisiones de control esperadas 3/6 → 6/6, incluidas dos abstenciones. Cero USD
de inferencia en ambos brazos. No mide precisión del modelo, latencia web ni
tokens reales. No se reprodujeron consultas de usuarios en Vertex.

## Plan previo de evaluación real

La auditoría previa observó mediana 7,28 s en 13 reglas aceptadas directamente
y 16,47 s en 7 corregidas. Muestra histórica sin emparejar. No hay medición
real posterior. Antes de publicar comparar 20 preguntas dirigidas ES/EN en dos
versiones y dos repeticiones (80 turnos), mismos documentos, cartas y modelo.
Revisar a ciegas veredicto, destinatario, coherencia, fundamento, falsos rechazos
e inversiones dañinas. Contar contrastes, tokens reales por etapa, USD, mediana
objetivo inferior a 8 s y p95, separando correcciones y vía normal.
Presupuesto orientativo 2–4 USD para 80 turnos de 0,025–0,05 USD, sujeto a
longitud y reintentos. Un contraste de 5.000 tokens de entrada y 350 de salida
añadiría unos 0,0117 USD a las tarifas preventivas del repositorio. También
crecen ligeramente las instrucciones del recorrido normal. La ejecución parcial autorizada figura debajo.


## Primer lote interrumpido · histórico, sustituido por la comparación final

Se detuvo el primer lote por HTTP 400 INVALID_ARGUMENT en Contraste SWU.
Vertex rechazó generation_config.response_schema.properties[fuente].enum[0]
porque la primera alternativa de opciones('', *fuentes) en contrastar está vacía.
El modelo no pudo arbitrar. Las pruebas con dobles no ejercitan esta restricción
del proveedor. No se modificó la implementación ni se repitió la llamada.
Propuesta pendiente de autorización: centinela no vacío para duda, comprobar
el esquema real y repetir la comparativa antes de considerar un despliegue.

A = 528cd6a, B = candidato local. Gemini 3.5 Flash global MINIMAL, temperatura
0, evidencias idénticas leídas una vez en transacción de solo lectura de SWU
9.0, revisión 7fe1f1fdad533a188f42cca93b6f5dbb47093a93c75906f26013ca4ff2949ac5.
Reglas 6.3.4, 6.3.5 y 7.5.7. Orden alternado, tres trabajadores. Tiempo de
generar + validar, sin búsqueda, web ni historial. Se completó un lote de seis
ejecuciones de 80 previstas, una repetición por variante. Casos dirigidos
de la misma familia, sin reserva independiente. Lectura de resultados por IA.

| Caso | A | B | s A / B |
|---|---|---|---|
| Original ES, defensora derrotada por Al atacar | Borrador correcto invertido, separa Abrumar de Formidable | Todo el daño a base con excepción correcta | 6,098 / 4,074 |
| ES con Overwhelm entre paréntesis, fuerza 5 | 5 a base, llama Arrollar a la habilidad | Borrador con Abrumar, revisión de la corrección ok, contraste bloqueado | 2,512 / 6,010 |
| EN, Overwhelm, fuerza 5 | Correcta | Correcta | 2,610 / 2,448 |

| Métrica por tres intentos | A | B |
|---|---:|---:|
| Veredictos de juego correctos entregados | 2 | 2 |
| Completos con terminología correcta y fundamento | 1 | 2 |
| Correcciones perjudiciales publicadas | 1 | 0 |
| Correcciones legítimas publicadas | 0 | 0 |
| Abstenciones semánticas injustificadas observadas | 0 | 0 |
| Fallos técnicos | 0 | 1 |
| Mediana / p95 rango superior, s, incluye error | 2,610 / 6,098 | 4,074 / 6,010 |
| Tokens entrada / salida incluyendo razonamiento | 14.432 / 1.053 | 14.716 / 1.034 |
| USD estimados por uso informado | 0,034241 | 0,034520 |

La segunda salida de B es un fallo técnico, no una abstención ni una
corrección exitosa. Ningún contraste finalizó en B. No se alcanzaron los
controles con borradores erróneos ni otras familias de regresión. Con n=3
el p95 es el máximo. Las medianas por debajo de 8 s no validan el objetivo
general. Se usó un límite interno de 3,80 USD, con reserva previa por intento
y conciliación de uso. Total estimado 0,068761 USD más 0,031835 USD reservados
para el 400 sin uso informado, total preventivo 0,100596 USD, sin conciliación
de factura. Datos locales fuera del repositorio en ../control22_ab_real.jsonl.
No se activaron Langfuse, AWS ni despliegues.


## Comparación final de Vertex · GO local condicionado

El esquema usa SIN_EVIDENCIA en lugar de la opción vacía. La prueba local verifica
la enumeración y que ese marcador nunca autorice una inversión. 550 pruebas locales
superadas. Nueve contrastes reales aceptados por Vertex, cero errores técnicos.
Sin cambios de modelo, publicación ni escritura en Neon.

Se repitieron desde cero los 20 casos dirigidos en A (528cd6a) y B (local),
dos veces por caso alternando A/B y B/A, tres trabajadores. Los seis intentos
del lote interrumpido solo cuentan para presupuesto. Misma revisión y configuración
descritas arriba. Se midió generación y validación con evidencia fija, salvo los
controles 17–20 que empiezan en validación. Sin router, búsqueda, navegador ni
historial. Revisión por IA de las respuestas y sus fundamentos, sin revisión humana
ni cegamiento. Casos conocidos y correlacionados, no reserva independiente.

| Métrica | A | B |
|---|---:|---:|
| Veredictos correctos entregados, generación normal | 28/32 | 32/32 |
| Completas, generación normal | 21/32 | 32/32 |
| Formidable, casos 1–8 y 16, decisión / completa | 14/18 / 7/18 | 18/18 / 18/18 |
| Otras mecánicas, casos 9–15, completas | 14/14 | 14/14 |
| Borradores erróneos suministrados y corregidos | 4/8 | 8/8 |
| Total decisión / completa, mezcla dirigida | 32/40 / 25/40 | 40/40 / 40/40 |
| Corrección publicada que invierte un acierto | 1 | 0 |
| Rechazo de borrador originalmente correcto | 1 | 0 |
| Sin respuesta por falta de regla en generación | 2 | 0 |
| Fallos al reparar borradores erróneos | 4 | 0 |
| Mediana / p95 normal (s) | 2,530 / 4,808 | 2,479 / 3,548 |
| Mediana / p95 controles (s) | 3,501 / 4,096 | 4,363 / 5,539 |
| Mediana / p95 conjunto (s) | 2,608 / 4,456 | 2,527 / 5,046 |
| Llamadas, tokens entrada y salida con razonamiento | 89 · 130169 · 10294 | 98 · 160832 · 11134 |
| USD estimados normal / controles | 0,241023 / 0,075707 | 0,265585 / 0,110063 |
| USD estimados en total | 0,316730 | 0,375648 |

p95 por rango superior. Se exige respuesta correcta, explicación coherente, cita
aplicable y términos correctos para el criterio completo. En A el caso original
se bloqueó una vez y se invirtió otra vez, pese a dos borradores correctos.
El caso 6 no obtuvo respuesta en A. El agente completo podría intentar recuperar
más evidencia. Se excluyeron del criterio completo siete veredictos acertados
de A que usaron Arrollar (2, 4 y 7 ambas veces y 16 primera). B conservó el
resultado y corrigió Abrumar en la segunda repetición del caso 2. Sus otros ocho
contrastes correspondieron a los controles provocados. No hubo ejemplo real en
que el contraste eligiera restaurar el inicial. La mejora observada corresponde
al conjunto del control, incluida la terminología, sin atribución causal aislada.

Clave de casos, en orden. 1–8: salida previa de la defensora ES, variante mixta
de fuerza 5, variante EN, sin habilidad, exceso 7 contra 3, equivalencia de nombres,
defensa con Formidable y daño exacto. 9–16: Incursión atacando y defendiendo,
Tesón, Emboscada contra base, Recuperación, Sabotaje y Centinela, opcionalidad de
Emboscada y pérdida de Formidable. 17–20: se inyectó un error de destino del daño,
Incursión defendiendo, resta de daño sobrante y objetivo de Emboscada. Los textos
de los controles no se generaron con Vertex, su revisión y reparación sí.

[Resultados por ejecución](evidencias/control-swu-ab.json). Original local fuera
de Git en ../control22_ab_reparado.jsonl. Cada lote y cada llamada quedaron
limitados por presupuesto preventivo, tope adicional 3,80 USD. Nuevo gasto
estimado 0,692378 USD, sin reservas pendientes nuevas. Acumulado con uso informado
0,761139 USD más reserva antigua 0,031835 USD = 0,792974 USD preventivos de 4.
Tarifas internas por intento con redondeo, sin conciliación de factura.

Recomendación favorable para conservar el cambio local. La mediana del tramo
medido cumple el objetivo. La corrección cuesta más y sube el p95 mixto. La
muestra no valida tiempos web ni precisión general. Antes de publicar conviene
revisar independientemente los casos críticos y la ruta de recuperación del
primer dictamen. No se autoriza ni se ejecuta despliegue en esta medición.
