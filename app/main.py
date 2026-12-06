"""API: POST /clasificar, GET /salud, GET /metrics."""

from __future__ import annotations

import os
import time
import uuid
from typing import Annotated

import httpx
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from app.clasificador import ClasificacionInvalida, Clasificador
from app.esquema import PeticionClasificar, RespuestaClasificar, puedo_presentarme
from app.llm import OllamaLLM
from app.observabilidad import ERRORES, LATENCIA, PETICIONES, REGISTRO, REINTENTOS, configurar_logs

log = configurar_logs(os.getenv("LOG_LEVEL", "INFO"))
app = FastAPI(title="Clasificador de convocatorias", version="0.1.0")

_clasificador: Clasificador | None = None


def obtener_clasificador() -> Clasificador:
    """Dependencia: los tests la sustituyen por un clasificador con LLM falso."""
    global _clasificador
    if _clasificador is None:
        llm = OllamaLLM(
            os.getenv("OLLAMA_MODEL", "hf.co/Qwen/Qwen2.5-3B-Instruct-GGUF:Q4_K_M"),
            os.getenv("OLLAMA_URL", "http://localhost:11434"),
        )
        _clasificador = Clasificador(llm, prompt=os.getenv("PROMPT_VERSION", "v3"))
    return _clasificador


@app.middleware("http")
async def registrar_peticion(request: Request, call_next):
    id_peticion = request.headers.get("x-request-id", uuid.uuid4().hex[:12])
    inicio = time.perf_counter()
    respuesta = await call_next(request)
    ms = (time.perf_counter() - inicio) * 1000
    PETICIONES.labels(request.url.path, str(respuesta.status_code)).inc()
    # Solo peticiones que llegan al LLM: un 422 (entrada inválida) no mide la latencia del clasificador.
    if request.url.path == "/clasificar" and respuesta.status_code != 422:
        LATENCIA.observe(ms / 1000)
    respuesta.headers["x-request-id"] = id_peticion
    log.info(
        "peticion",
        extra={
            "campos": {
                "id": id_peticion,
                "ruta": request.url.path,
                "metodo": request.method,
                "estado": respuesta.status_code,
                "latencia_ms": round(ms, 1),
            }
        },
    )
    return respuesta


@app.get("/salud")
def salud() -> dict[str, str]:
    return {"estado": "ok"}


@app.get("/metrics")
def metricas() -> Response:
    return Response(generate_latest(REGISTRO), media_type=CONTENT_TYPE_LATEST)


@app.post("/clasificar", response_model=RespuestaClasificar)
def clasificar(peticion: PeticionClasificar, clasificador: Annotated[Clasificador, Depends(obtener_clasificador)]):
    try:
        r = clasificador.clasificar(peticion.texto, peticion.titulo)
    except ClasificacionInvalida as e:
        ERRORES.labels("llm_invalido").inc()
        log.warning("respuesta_llm_invalida", extra={"campos": {"errores": e.errores}})
        raise HTTPException(
            status_code=502, detail={"mensaje": "El LLM no devolvió una respuesta válida", "errores": e.errores}
        ) from e
    except httpx.HTTPError as e:
        ERRORES.labels("llm_no_disponible").inc()
        log.error("llm_no_disponible", extra={"campos": {"error": str(e)}})
        raise HTTPException(status_code=503, detail="No se puede contactar con el LLM") from e

    if r.intentos > 1:
        REINTENTOS.inc(r.intentos - 1)
    log.info(
        "clasificado",
        extra={
            "campos": {
                "modelo": clasificador.llm.nombre,
                "prompt": clasificador.prompt,
                "intentos": r.intentos,
                **r.clasificacion.etiquetas(),
            }
        },
    )
    return RespuestaClasificar(
        clasificacion=r.clasificacion,
        puedo_presentarme=puedo_presentarme(r.clasificacion.etiquetas()),
        modelo=clasificador.llm.nombre,
        prompt=clasificador.prompt,
        intentos=r.intentos,
        latencia_ms=round(r.latencia_ms, 1),
    )
