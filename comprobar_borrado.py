"""Verifica rollback y borrado en Neon con un hilo temporal creado por esta prueba."""
from uuid import uuid4
import config
from historial_web import RepositorioWebPostgres, crear_adjunto

repo = RepositorioWebPostgres(config.MEMORIA_DATABASE_URL)
hilo = 'web-' + str(uuid4())
try:
    adjunto = crear_adjunto('prueba.png', b'bytes-de-prueba', 'imagen')
    repo.guardar(hilo, [{'role': 'user', 'content': 'prueba temporal'}], adjuntos=[adjunto])
    try:
        with repo.pool.connection() as conn:
            conn.execute('DELETE FROM agente_web_conversaciones WHERE thread_id = %s', (hilo,))
            raise RuntimeError('forzar rollback')
    except RuntimeError:
        pass
    assert repo.leer(hilo) and repo.leer_adjunto(hilo, 'dbasset:' + adjunto['id'])
    repo.eliminar_con_memoria(hilo)
    assert not repo.leer(hilo) and not repo.leer_adjunto(hilo, 'dbasset:' + adjunto['id'])
    print('Rollback y borrado transaccional: correctos en hilo temporal.')
finally:
    repo.eliminar_con_memoria(hilo)
    repo.cerrar()
