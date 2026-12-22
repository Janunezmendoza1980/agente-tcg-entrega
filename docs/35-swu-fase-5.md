# Fase 5 · Asistente de reglas y lectura de mesa

La pregunta escrita y la nota de voz se procesan antes de la foto. El grafo detecta solicitudes de estrategia y pide concretar la duda de reglas. También se mantiene la barrera de inyección de instrucciones. Tanto el clasificador como la barrera son falibles.

## Recorrido del turno

1. **leer_audio y leer_imagen**. La visión estructurada de Gemini identifica carta, varias cartas, mesa, otro juego o imagen ilegible. El primer intento usa resolución media salvo indicios de una mesa. Puede escalar una vez a alta. La transcripción detallada se conserva para otros juegos y preguntas sobre el texto impreso. No se presupone que una carta fuera del catálogo tenga texto verificado.
2. **aclarar_mesa**. Si falta un dato decisivo, se suspende el turno y se pide ese dato. Se permite cancelar. El estado guarda la posición, la cara, los daños, las mejoras, los escudos, la experiencia, el controlador y el agotamiento solo cuando se identifican. Un dato desconocido no equivale a cero.
3. **decidir, buscar_swu y elegir_swu**. El router elige referencias previas dentro del hilo mediante índices comprobados. Se recargan las fichas por UUID desde MCP. Una contradicción entre título leído e identidad del código pide confirmación. Se mantienen varias copias con el mismo identificador y posiciones diferentes.
4. **reglas y validar_respuesta**. La generación y el validador reciben fichas, observaciones y fragmentos del reglamento diferenciados. El objetivo es determinar efectos y legalidad. No se simulan jugadas futuras.
5. **cerrar**. Se guardan las referencias de cada copia en el mensaje del usuario. La ventana cubre hasta 12 copias y 20 mensajes recientes. Una nueva mesa separa las observaciones anteriores. Se conserva la privacidad de los adjuntos. Las preguntas de seguimiento sobre la misma escena no requieren volver a enviar los archivos.

## Comprobaciones

Con Gemini 3.5 Flash en Vertex, Neon, el MCP real y memoria temporal se reconocieron SOR-087 y SHD-082 en dos fotos. Una consulta posterior sobre jugar gratis la segunda con la primera recuperó los dos UUID y obtuvo una respuesta validada. Se reconocieron ambas cartas en una misma captura. En una mesa simulada se leyeron 1, 2 y 3 daños en tres posiciones y se identificaron correctamente las dos copias de SHD-082 derrotadas. Las pruebas usaron imágenes de ejemplo y una disposición controlada, no una partida física con reflejos y cartas ocultas. La suite del proyecto superó 253 pruebas al cerrar esta fase. El coste comparativo queda para la fase 6.

El pie de página atribuye Star Wars a Lucasfilm (Disney), identifica a Fantasy Flight Games como editorial y declara la independencia del asistente. Es una atribución, sin concesión de licencia. [Anuncio del juego](https://www.starwarsunlimited.com/news/press-release) y [política de uso comunitario](https://images-cdn.fantasyflightgames.com/filer_public/51/c8/51c8035b-240e-4a12-8ab6-a7b34b97c819/ip_policy_2024_aug20.pdf).
