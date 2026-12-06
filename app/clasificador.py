"""Clasifica un anuncio con un LLM y valida la respuesta (guardrail) con reintento."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass

from pydantic import ValidationError

from app.esquema import Clasificacion
from app.llm import LLM
from app.prompts import PROMPTS, mensaje_usuario


class ClasificacionInvalida(Exception):
    """El LLM no ha devuelto una respuesta válida tras todos los intentos."""

    def __init__(self, errores: list[str]) -> None:
        super().__init__("; ".join(errores))
        self.errores = errores


@dataclass
class Resultado:
    clasificacion: Clasificacion
    intentos: int
    latencia_ms: float


def validar(crudo: str, texto: str) -> Clasificacion:
    """Convierte el texto del LLM en `Clasificacion` o lanza ValueError/ValidationError."""
    datos = json.loads(crudo)
    return Clasificacion.model_validate(datos, context={"texto": texto})


def _resumen_error(e: Exception) -> str:
    if isinstance(e, ValidationError):
        return "; ".join(f"{'.'.join(map(str, err['loc']))}: {err['msg']}" for err in e.errors())
    return f"{type(e).__name__}: {e}"


class Clasificador:
    def __init__(self, llm: LLM, prompt: str = "v3", max_intentos: int = 2) -> None:
        if prompt not in PROMPTS:
            raise ValueError(f"prompt desconocido: {prompt}")
        self.llm = llm
        self.prompt = prompt
        self.max_intentos = max_intentos

    def clasificar(self, texto: str, titulo: str = "") -> Resultado:
        inicio = time.perf_counter()
        sistema = PROMPTS[self.prompt]
        usuario = mensaje_usuario(texto, titulo)
        errores: list[str] = []
        for intento in range(1, self.max_intentos + 1):
            crudo = self.llm.completar(sistema, usuario)
            try:
                c = validar(crudo, texto)
            except (ValueError, ValidationError) as e:  # JSONDecodeError es subclase de ValueError
                errores.append(_resumen_error(e))
                # Reintento: se le explica al modelo qué falló.
                usuario = (
                    f"{mensaje_usuario(texto, titulo)}\n\nTu respuesta anterior no era válida ({errores[-1]}). "
                    "Corrígela respetando los valores permitidos."
                )
                continue
            return Resultado(c, intento, (time.perf_counter() - inicio) * 1000)
        raise ClasificacionInvalida(errores)
