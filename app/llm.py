"""Clientes de LLM. `OllamaLLM` habla con Ollama local; `LLMFalso` se usa en tests y en CI (sin GPU)."""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Protocol

import httpx

from app.esquema import Clasificacion


class LLM(Protocol):
    nombre: str

    def completar(self, sistema: str, usuario: str) -> str:
        """Devuelve el texto crudo que genera el modelo (se espera JSON)."""
        ...


class OllamaLLM:
    def __init__(self, modelo: str, url: str = "http://localhost:11434", timeout: float = 180.0) -> None:
        self.nombre = modelo
        self._cliente = httpx.Client(base_url=url, timeout=timeout)

    def completar(self, sistema: str, usuario: str) -> str:
        r = self._cliente.post(
            "/api/chat",
            json={
                "model": self.nombre,
                "messages": [{"role": "system", "content": sistema}, {"role": "user", "content": usuario}],
                # Salida estructurada: Ollama restringe la generación al JSON Schema de Pydantic.
                "format": Clasificacion.model_json_schema(),
                "stream": False,
                "options": {"temperature": 0, "num_ctx": 4096},
            },
        )
        r.raise_for_status()
        return r.json()["message"]["content"]


class LLMFalso:
    """LLM simulado: devuelve respuestas predefinidas (o calculadas) sin tocar la red."""

    def __init__(self, respuestas: list[str] | Callable[[str, str], str], nombre: str = "falso") -> None:
        self.nombre = nombre
        self._respuestas = respuestas
        self.llamadas = 0

    def completar(self, sistema: str, usuario: str) -> str:
        self.llamadas += 1
        if callable(self._respuestas):
            return self._respuestas(sistema, usuario)
        return self._respuestas[min(self.llamadas, len(self._respuestas)) - 1]


def respuesta_json(**campos: str) -> str:
    base = {
        "tipo_anuncio": "convocatoria",
        "categoria": "administrativo",
        "sistema": "oposicion",
        "acceso": "libre",
        "personal": "funcionario",
        "plaza": "",
    }
    base.update(campos)
    return json.dumps(base, ensure_ascii=False)
