"""Cuotas web. Solo el servidor construye la identidad a partir de OIDC."""
import os
import time
import uuid
from contextlib import contextmanager
from contextvars import ContextVar
from functools import lru_cache
from threading import Lock

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

import config


activo = ContextVar("turno_web", default=None)
candado = Lock()


from idioma_jc import tr


class Limite(PermissionError):
    pass


def web():
    return os.getenv('APP_AUTH_MODE', 'local').strip().lower() == 'oidc'


def administradores():
    from acceso import propietario_heredado, clave_propietario
    if not web():
        return set()
    ids = {propietario_heredado()}
    extra = os.getenv('APP_OIDC_ADMIN_SUBJECT', '').strip()
    if extra:
        ids.add(clave_propietario(os.environ['APP_OIDC_ISSUER'].strip(), extra))
    return ids


def administrador(uid):
    return uid in administradores()


def exigir_admin(uid):
    if not administrador(uid):
        raise Limite(tr('Solo el administrador puede gestionar el acceso.', 'Only administrators can manage access.'))


def voz_permitida():
    return not web() or (activo.get() is not None and administrador(activo.get()[0]))


@lru_cache(maxsize=1)
def _pool():
    return ConnectionPool(config.MEMORIA_DATABASE_URL, min_size=0, max_size=5,
                          open=True, kwargs=dict(row_factory=dict_row, prepare_threshold=None),
                          check=ConnectionPool.check_connection, timeout=10)


@contextmanager
def db():
    with candado:
        pool = _pool()
    with pool.connection() as c:
        c.execute("SET LOCAL TIME ZONE 'UTC'")
        c.execute("SET LOCAL search_path TO control_tcg,pg_catalog")
        yield c


def registrar(uid, nombre, acepta=False):
    with db() as c:
        return c.execute("""INSERT INTO cuentas(id,nombre,consentimiento)
            VALUES(%s,%s,CASE WHEN %s THEN now() END)
            ON CONFLICT(id) DO UPDATE SET nombre=excluded.nombre,
            consentimiento=coalesce(cuentas.consentimiento,excluded.consentimiento)
            RETURNING *""", (uid, nombre[:160], acepta)).fetchone()


def cambiar(uid, destino, colaborador, suspendido):
    exigir_admin(uid)
    if administrador(destino):
        raise Limite(tr('El administrador está protegido.', 'Administrator accounts are protected.'))
    with db() as c:
        if not c.execute("""UPDATE cuentas SET colaborador=%s,suspendido=%s
                            WHERE id=%s""", (colaborador,suspendido,destino)).rowcount:
            raise Limite(tr('Cuenta desconocida.', 'Unknown account.'))


def guardar(uid, perfiles, diario, mensual):
    exigir_admin(uid)
    if set(perfiles) != {'usuario','colaborador'}:
        raise ValueError("Perfiles incorrectos")
    with db() as c:
        c.execute("UPDATE limites SET diario=%s,mensual=%s", (diario,mensual))
        for rol, valores in perfiles.items():
            c.execute("UPDATE perfiles SET consultas=%s,imagenes=%s,minuto=%s WHERE rol=%s",
                      (*valores,rol))


def saldo(c,uid):
    fila = c.execute("""SELECT p.*,u.suspendido,
      count(*) FILTER(WHERE consulta AND fecha>=current_date) usadas,
      coalesce(sum(t.imagenes) FILTER(WHERE fecha>=current_date),0) fotos,
      count(*) FILTER(WHERE fecha>now()-interval '60 seconds') recientes
      FROM cuentas u JOIN perfiles p ON p.rol=CASE WHEN u.colaborador THEN 'colaborador' ELSE 'usuario' END
      LEFT JOIN turnos t ON t.cuenta=u.id AND t.fecha>=least(current_date,now()-interval '60 seconds')
      WHERE u.id=%s GROUP BY p.rol,u.id""",(uid,)).fetchone()
    if not fila or fila['suspendido']:
        raise Limite(tr('Cuenta suspendida.', 'Account suspended.'))
    return fila


def gasto(c):
    return c.execute("""SELECT coalesce(sum(micros) FILTER(WHERE fecha>=current_date),0) hoy,
        coalesce(sum(micros),0) mes, coalesce(sum(micros) FILTER(WHERE NOT confirmado),0) pendiente
        FROM cargos WHERE fecha>=date_trunc('month',now())""").fetchone()


def verificar(s,imagenes,consulta):
    if s['recientes'] >= s['minuto']:
        raise Limite(tr('Has alcanzado el límite por minuto. Espera un momento.', 'You reached the per-minute limit. Please wait a moment.'))
    if imagenes and s['fotos']+imagenes > s['imagenes']:
        raise Limite(tr('No quedan suficientes imágenes para hoy (UTC).', 'Not enough images left today (UTC).'))
    if consulta and s['usadas'] >= s['consultas']:
        raise Limite(tr('Has agotado las consultas de hoy (UTC).', 'You have used all of today’s questions (UTC).'))


def iniciar(uid,imagenes=0,audio=False,consulta=True,estatica=False):
    if not web():
        return None
    if audio:
        exigir_admin(uid)
    tid = uuid.uuid4()
    with db() as c:
        cuenta = c.execute("SELECT * FROM cuentas WHERE id=%s FOR UPDATE",(uid,)).fetchone()
        if not cuenta or cuenta['suspendido'] or not cuenta['consentimiento']:
            raise Limite(tr('Acceso no disponible.', 'Access unavailable.'))
        if not administrador(uid):
            verificar(saldo(c,uid),imagenes,consulta)
        if consulta:
            limites = c.execute("SELECT * FROM limites").fetchone()
            g = gasto(c)
            if g['hoy'] >= limites['diario'] or g['mes'] >= limites['mensual']:
                raise Limite(tr('El presupuesto global de IA se ha agotado.', 'The global AI budget is exhausted.'))
        c.execute("INSERT INTO turnos(id,cuenta,imagenes,consulta) VALUES(%s,%s,%s,%s)",
                  (tid,uid,imagenes,consulta))
    return uid,tid,estatica


@contextmanager
def ejecutar(turno):
    token = activo.set(turno)
    inicio = time.monotonic()
    resultado = {}
    try:
        yield resultado
    finally:
        activo.reset(token)
        if turno:
            with db() as c:
                c.execute("""UPDATE turnos SET ms=%s,juego=%s WHERE id=%s""",
                          (round(1000*(time.monotonic()-inicio)),resultado.get('juego'),turno[1]))


def reservar(modelo,micros):
    if not activo.get():
        raise Limite(tr('Falta autorización de consumo.', 'Missing usage authorization.'))
    uid,tid,estatica = activo.get()
    if estatica:
        raise Limite(tr('Esta ficha requiere una consulta de IA. Reformula la pregunta.', 'This card requires an AI request. Rephrase your question.'))
    cargo = uuid.uuid4()
    with db() as c:
        limites = c.execute("SELECT * FROM limites FOR UPDATE").fetchone()
        if not c.execute("""SELECT 1 FROM cuentas u JOIN turnos t ON t.cuenta=u.id
              WHERE t.id=%s AND u.id=%s AND NOT suspendido AND consentimiento IS NOT NULL""",
                         (tid,uid)).fetchone():
            raise Limite(tr('Acceso no disponible.', 'Access unavailable.'))
        g = gasto(c)
        if g['hoy']+micros > limites['diario'] or g['mes']+micros > limites['mensual']:
            raise Limite(tr('Presupuesto global insuficiente para otra llamada de IA.', 'Insufficient global budget for another AI call.'))
        c.execute("INSERT INTO cargos(id,turno,modelo,micros) VALUES(%s,%s,%s,%s)",
                  (cargo,tid,modelo,micros))
    return cargo


def liquidar(cargo,micros,tokens):
    with db() as c:
        c.execute("UPDATE cargos SET micros=%s,tokens=%s,confirmado=true WHERE id=%s AND NOT confirmado",
                  (micros,tokens,cargo))
