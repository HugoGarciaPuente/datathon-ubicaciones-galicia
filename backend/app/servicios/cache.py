"""Caché en memoria para tablas de carga mensual y limitadores de abuso para rutas pesadas."""
from __future__ import annotations

import threading
import time
from collections import deque
from collections.abc import Callable
from typing import Any

from psycopg import Connection

_TTL_FECHA_S = 30.0
_lock = threading.Lock()
_clave_locks: dict[str, threading.Lock] = {}
_cache: dict[tuple[str, str], Any] = {}
_fecha_cache: tuple[str, float] = ("", 0.0)


def fecha_carga_cached(con: Connection) -> str:
    """Devuelve `fecha_carga` con TTL corto para evitar un SELECT repetido en cada hit de caché."""
    global _fecha_cache
    ahora = time.monotonic()
    fecha, ts = _fecha_cache
    if fecha and (ahora - ts) < _TTL_FECHA_S:
        return fecha
    fila = con.execute("SELECT valor FROM metadatos WHERE clave = 'fecha_carga'").fetchone()
    nueva = fila["valor"] if fila else ""
    with _lock:
        _fecha_cache = (nueva, ahora)
    return nueva


def obtener[T](clave: str, con: Connection, fabrica: Callable[[Connection], T]) -> T:
    """Lee un dato mensual desde memoria (invalidado al cambiar `fecha_carga`)."""
    fecha = fecha_carga_cached(con)
    k = (clave, fecha)
    valor = _cache.get(k)
    if valor is not None:
        return valor
    with _lock:
        c_lock = _clave_locks.setdefault(clave, threading.Lock())
    with c_lock:
        valor = _cache.get(k)
        if valor is None:
            valor = fabrica(con)
            # Evitar acumulación de cargas antiguas en procesos de larga duración
            for vieja in [x for x in _cache if x[0] == clave and x[1] != fecha]:
                _cache.pop(vieja, None)
            _cache[k] = valor
        return valor


def limpiar_cache() -> None:
    """Vacía la caché en memoria (útil en tests o tras recarga)."""
    global _fecha_cache
    with _lock:
        _cache.clear()
        _fecha_cache = ("", 0.0)


class LimitadorTasa:
    """Ventana deslizante por IP en memoria con acotación de entradas para evitar crecimiento ilimitado."""

    def __init__(self, limite: int, ventana_s: float = 60.0, max_ips: int = 4096) -> None:
        self.limite = limite
        self.ventana_s = ventana_s
        self.max_ips = max_ips
        self._lock = threading.Lock()
        self._hits: dict[str, deque[float]] = {}

    def permitir(self, ip: str) -> tuple[bool, int]:
        if self.limite <= 0:
            return True, 0
        ahora = time.monotonic()
        corte = ahora - self.ventana_s
        with self._lock:
            if len(self._hits) >= self.max_ips and ip not in self._hits:
                # Limpiar IPs expiradas antes de aceptar nuevas
                vacias = [k for k, q in self._hits.items() if not q or q[-1] < corte]
                for k in vacias:
                    del self._hits[k]
                if len(self._hits) >= self.max_ips:
                    self._hits.pop(next(iter(self._hits)))
            q = self._hits.setdefault(ip, deque())
            while q and q[0] < corte:
                q.popleft()
            if len(q) >= self.limite:
                espera = max(1, int(self.ventana_s - (ahora - q[0])) + 1)
                return False, espera
            q.append(ahora)
            return True, 0
