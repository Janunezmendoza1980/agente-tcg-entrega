"""Catálogo e historiales de la interfaz en PostgreSQL."""

import json
import re
from uuid import UUID, uuid4

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool

ID_VALIDO = re.compile(r'^web-[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$')


def validar_id(thread_id):
    if not isinstance(thread_id, str) or not ID_VALIDO.fullmatch(thread_id):
        raise ValueError('Identificador de conversación no válido.')


def crear_adjunto(nombre, contenido, tipo):
    if tipo not in ('imagen', 'audio_entrada', 'audio_salida'):
        raise ValueError('Tipo de archivo no admitido.')
    if not isinstance(contenido, bytes) or not contenido or len(contenido) > 25 * 1024 * 1024:
        raise ValueError('El archivo está vacío o supera los 25 MB.')
    from pathlib import Path
    extension = Path(nombre).suffix.lower()
    tipos = {'.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg',
             '.webp': 'image/webp', '.wav': 'audio/wav'}
    if extension not in tipos or (tipo == 'imagen') != (extension != '.wav'):
        raise ValueError('Formato de archivo no admitido.')
    return {'id': str(uuid4()), 'nombre': Path(nombre).name, 'mime': tipos[extension],
            'tipo': tipo, 'contenido': contenido}


def referencia_adjunto(adjunto):
    return 'dbasset:' + adjunto['id']


def id_de_referencia(valor):
    if not isinstance(valor, str) or not valor.startswith('dbasset:'):
        return None
    try:
        return str(UUID(valor.removeprefix('dbasset:')))
    except ValueError:
        return None


class RepositorioWebPostgres:
    def __init__(self, url, propietario='local', propietario_anterior='local'):
        if not url:
            raise ValueError('Falta la URL PostgreSQL para los historiales web.')
        if not propietario or not propietario_anterior:
            raise ValueError('Falta identificar al propietario.')
        self.propietario = propietario
        self.pool = ConnectionPool(url, min_size=1, max_size=3, timeout=15,
                                   kwargs={'row_factory': dict_row, 'prepare_threshold': None},
                                   check=ConnectionPool.check_connection, open=True)
        try:
            with self.pool.connection() as conn:
                conn.execute('''CREATE TABLE IF NOT EXISTS agente_web_conversaciones (
                    thread_id text PRIMARY KEY,
                    titulo text NOT NULL,
                    mensajes jsonb NOT NULL,
                    created_at timestamptz NOT NULL DEFAULT now(),
                    updated_at timestamptz NOT NULL DEFAULT now(),
                    CHECK (jsonb_typeof(mensajes) = 'array')
                )''')
                # La migración se hace en la misma transacción; las filas previas
                # se asignan explícitamente al propietario original configurado.
                conn.execute('ALTER TABLE agente_web_conversaciones ADD COLUMN IF NOT EXISTS propietario text')
                conn.execute('UPDATE agente_web_conversaciones SET propietario = %s WHERE propietario IS NULL', (propietario_anterior,))
                conn.execute('ALTER TABLE agente_web_conversaciones ALTER COLUMN propietario SET NOT NULL')
                conn.execute('CREATE INDEX IF NOT EXISTS agente_web_propietario_idx ON agente_web_conversaciones(propietario)')
                conn.execute('''CREATE TABLE IF NOT EXISTS agente_web_adjuntos (
                    id uuid PRIMARY KEY,
                    thread_id text NOT NULL REFERENCES agente_web_conversaciones(thread_id) ON DELETE CASCADE,
                    nombre text NOT NULL,
                    mime text NOT NULL,
                    tipo text NOT NULL CHECK (tipo IN ('imagen', 'audio_entrada', 'audio_salida')),
                    contenido bytea NOT NULL CHECK (octet_length(contenido) BETWEEN 1 AND 26214400),
                    created_at timestamptz NOT NULL DEFAULT now()
                )''')
                conn.execute('CREATE INDEX IF NOT EXISTS agente_web_adjuntos_thread_idx ON agente_web_adjuntos(thread_id)')
        except Exception:
            self.pool.close()
            raise

    def cerrar(self):
        self.pool.close()

    def listar(self):
        with self.pool.connection() as conn:
            rows = conn.execute('''SELECT thread_id, titulo, created_at, updated_at
                                   FROM agente_web_conversaciones
                                   WHERE propietario = %s AND jsonb_array_length(mensajes) > 0''', (self.propietario,)).fetchall()
        return [{**row, 'created_at': row['created_at'].isoformat(),
                 'updated_at': row['updated_at'].isoformat()} for row in rows]

    def leer(self, thread_id):
        validar_id(thread_id)
        with self.pool.connection() as conn:
            row = conn.execute('SELECT mensajes FROM agente_web_conversaciones WHERE thread_id = %s AND propietario = %s',
                               (thread_id, self.propietario)).fetchone()
        return row['mensajes'] if row else []

    def pertenece(self, thread_id):
        validar_id(thread_id)
        with self.pool.connection() as conn:
            return bool(conn.execute('SELECT 1 FROM agente_web_conversaciones WHERE thread_id = %s AND propietario = %s',
                                     (thread_id, self.propietario)).fetchone())

    def guardar(self, thread_id, mensajes, titulo=None, adjuntos=None):
        validar_id(thread_id)
        if not isinstance(mensajes, list) or not mensajes:
            raise ValueError('Una conversación sin mensajes no se guarda.')
        payload = Jsonb(mensajes, dumps=lambda x: json.dumps(x, ensure_ascii=False, default=str))
        with self.pool.connection() as conn:
            resultado = conn.execute('''INSERT INTO agente_web_conversaciones (thread_id, titulo, mensajes, propietario)
                            VALUES (%s, COALESCE(%s, 'Nueva conversación'), %s, %s)
                            ON CONFLICT (thread_id) DO UPDATE SET
                                titulo = COALESCE(%s, agente_web_conversaciones.titulo),
                                mensajes = EXCLUDED.mensajes, updated_at = now()
                            WHERE agente_web_conversaciones.propietario = EXCLUDED.propietario''',
                         (thread_id, titulo, payload, self.propietario, titulo))
            if resultado.rowcount != 1:
                raise PermissionError('La conversación no está disponible.')
            for adjunto in adjuntos or []:
                conn.execute('''INSERT INTO agente_web_adjuntos
                                (id, thread_id, nombre, mime, tipo, contenido)
                                VALUES (%s, %s, %s, %s, %s, %s)''',
                             (adjunto['id'], thread_id, adjunto['nombre'], adjunto['mime'],
                              adjunto['tipo'], adjunto['contenido']))

    def leer_adjunto(self, thread_id, referencia):
        validar_id(thread_id)
        asset_id = id_de_referencia(referencia)
        if asset_id is None:
            return None
        with self.pool.connection() as conn:
            row = conn.execute('''SELECT a.nombre, a.mime, a.tipo, a.contenido FROM agente_web_adjuntos a
                                  JOIN agente_web_conversaciones c ON c.thread_id = a.thread_id
                                  WHERE a.id = %s AND a.thread_id = %s AND c.propietario = %s''',
                               (asset_id, thread_id, self.propietario)).fetchone()
        return row

    def eliminar(self, thread_id):
        validar_id(thread_id)
        with self.pool.connection() as conn:
            conn.execute('DELETE FROM agente_web_conversaciones WHERE thread_id = %s AND propietario = %s', (thread_id, self.propietario))

    def eliminar_con_memoria(self, thread_id):
        """Borra catálogo, adjuntos y estado del grafo en una sola transacción."""
        validar_id(thread_id)
        with self.pool.connection() as conn:
            row = conn.execute('SELECT 1 FROM agente_web_conversaciones WHERE thread_id = %s AND propietario = %s FOR UPDATE',
                               (thread_id, self.propietario)).fetchone()
            if not row:
                return
            for tabla in ('checkpoints', 'checkpoint_blobs', 'checkpoint_writes'):
                # Los nombres son constantes controladas por la aplicación.
                conn.execute(f'DELETE FROM {tabla} WHERE thread_id = %s', (thread_id,))
            conn.execute('DELETE FROM agente_web_conversaciones WHERE thread_id = %s AND propietario = %s', (thread_id, self.propietario))
