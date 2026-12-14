"""Almacenamiento de imágenes y audios usados desde la terminal."""

from pathlib import Path
from uuid import UUID

import psycopg
from psycopg.rows import dict_row

import config
from historial_web import crear_adjunto


class RepositorioAdjuntosCLI:
    def __init__(self, url):
        if not url:
            raise ValueError('Falta la URL PostgreSQL para los archivos.')
        self.url = url
        with psycopg.connect(url, connect_timeout=15, prepare_threshold=None) as conn:
            conn.execute('''CREATE TABLE IF NOT EXISTS agente_cli_adjuntos (
                id uuid PRIMARY KEY,
                thread_id text NOT NULL,
                nombre text NOT NULL,
                mime text NOT NULL,
                tipo text NOT NULL CHECK (tipo IN ('imagen', 'audio_entrada', 'audio_salida')),
                contenido bytea NOT NULL CHECK (octet_length(contenido) BETWEEN 1 AND 26214400),
                created_at timestamptz NOT NULL DEFAULT now()
            )''')
            conn.execute('CREATE INDEX IF NOT EXISTS agente_cli_adjuntos_thread_idx ON agente_cli_adjuntos(thread_id)')

    @staticmethod
    def _validar_hilo(hilo):
        if not isinstance(hilo, str) or not 1 <= len(hilo.strip()) <= 200:
            raise ValueError('El hilo debe tener entre 1 y 200 caracteres.')

    def guardar(self, hilo, ruta, tipo):
        self._validar_hilo(hilo)
        path = Path(ruta)
        if path.stat().st_size > 25 * 1024 * 1024:
            raise ValueError('El archivo supera los 25 MB.')
        adjunto = crear_adjunto(path.name, path.read_bytes(), tipo)
        with psycopg.connect(self.url, connect_timeout=15, prepare_threshold=None) as conn:
            conn.execute('''INSERT INTO agente_cli_adjuntos (id, thread_id, nombre, mime, tipo, contenido)
                            VALUES (%s,%s,%s,%s,%s,%s)''',
                         (adjunto['id'], hilo, adjunto['nombre'], adjunto['mime'], tipo, adjunto['contenido']))
        return adjunto['id']

    def listar(self, hilo):
        self._validar_hilo(hilo)
        with psycopg.connect(self.url, connect_timeout=15, row_factory=dict_row, prepare_threshold=None) as conn:
            return conn.execute('''SELECT id, nombre, tipo, created_at FROM agente_cli_adjuntos
                                   WHERE thread_id=%s ORDER BY created_at''', (hilo,)).fetchall()

    def recuperar(self, hilo, identificador):
        self._validar_hilo(hilo)
        id_archivo = str(UUID(identificador))
        with psycopg.connect(self.url, connect_timeout=15, row_factory=dict_row, prepare_threshold=None) as conn:
            row = conn.execute('''SELECT nombre, contenido FROM agente_cli_adjuntos
                                  WHERE id=%s AND thread_id=%s''', (id_archivo, hilo)).fetchone()
        if row is None:
            raise ValueError('No se encuentra el archivo en este hilo.')
        extension = Path(row['nombre']).suffix.lower()
        if extension not in {'.png', '.jpg', '.jpeg', '.webp', '.wav'}:
            raise ValueError('El archivo tiene una extensión no permitida.')
        config.DIR_SALIDAS.mkdir(parents=True, exist_ok=True)
        destino = config.DIR_SALIDAS / f'recuperado-{id_archivo}{extension}'
        destino.write_bytes(row['contenido'])
        return destino
