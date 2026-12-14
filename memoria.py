"""Creación y cierre del checkpointer de conversaciones."""

from contextlib import contextmanager

from langgraph.checkpoint.sqlite import SqliteSaver

import config


@contextmanager
def abrir_memoria():
    """Abre el almacenamiento elegido sin recurrir silenciosamente a otro."""
    if config.MEMORIA_BACKEND == "sqlite":
        config.RUTA_CHECKPOINTS.parent.mkdir(parents=True, exist_ok=True)
        with SqliteSaver.from_conn_string(str(config.RUTA_CHECKPOINTS)) as saver:
            yield saver
    elif config.MEMORIA_BACKEND == "postgres":
        if not config.MEMORIA_DATABASE_URL:
            raise ValueError("Configura MEMORIA_DATABASE_URL o DATABASE_URL para la memoria PostgreSQL.")
        from langgraph.checkpoint.postgres import PostgresSaver
        from psycopg_pool import ConnectionPool

        # Neon puede cerrar conexiones inactivas o reiniciarlas. El checkpointer
        # debe tomar una conexión comprobada para cada operación, en lugar de
        # conservar durante toda la vida del proceso una conexión ya cerrada.
        with ConnectionPool(
            conninfo=config.MEMORIA_DATABASE_URL,
            min_size=1,
            max_size=4,
            timeout=15,
            kwargs={"autocommit": True, "prepare_threshold": None},
            check=ConnectionPool.check_connection,
        ) as pool:
            saver = PostgresSaver(pool)
            saver.setup()
            yield saver
    else:
        raise ValueError("MEMORIA_BACKEND debe ser 'sqlite' o 'postgres'.")
