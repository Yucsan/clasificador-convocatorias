"""Métricas Prometheus (/metrics) y logs estructurados en JSON (una línea por evento)."""

from __future__ import annotations

import json
import logging
import sys
from datetime import UTC, datetime

from prometheus_client import CollectorRegistry, Counter, Histogram

REGISTRO = CollectorRegistry()

PETICIONES = Counter(
    "clasificador_peticiones_total", "Peticiones HTTP recibidas", ["ruta", "estado"], registry=REGISTRO
)
ERRORES = Counter(
    "clasificador_errores_total", "Errores por tipo (llm_invalido, llm_no_disponible)", ["tipo"], registry=REGISTRO
)
REINTENTOS = Counter("clasificador_reintentos_total", "Reintentos por respuesta inválida del LLM", registry=REGISTRO)
LATENCIA = Histogram(
    "clasificador_latencia_segundos",
    "Latencia de /clasificar (incluye la llamada al LLM; no cuenta las peticiones rechazadas con 422)",
    buckets=(0.1, 0.5, 1, 2, 5, 10, 20, 40, 80),
    registry=REGISTRO,
)


class FormatoJSON(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        datos = {
            "ts": datetime.fromtimestamp(record.created, UTC).isoformat(timespec="milliseconds"),
            "nivel": record.levelname,
            "evento": record.getMessage(),
        }
        datos.update(getattr(record, "campos", {}))
        return json.dumps(datos, ensure_ascii=False)


def configurar_logs(nivel: str = "INFO") -> logging.Logger:
    log = logging.getLogger("clasificador")
    if not log.handlers:
        h = logging.StreamHandler(sys.stdout)
        h.setFormatter(FormatoJSON())
        log.addHandler(h)
        log.propagate = False
    log.setLevel(nivel)
    return log
