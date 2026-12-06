"""Esquema de salida del clasificador y guardrails de validación.

El LLM debe devolver un JSON que cumpla `Clasificacion`. Si no lo cumple (campo inventado, valor fuera de
la lista, cita que no aparece en el anuncio...), Pydantic lo rechaza y el clasificador reintenta o falla
de forma controlada: nunca se devuelve al usuario una respuesta sin validar.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, field_validator

TipoAnuncio = Literal["convocatoria", "modificacion", "otro"]
Categoria = Literal[
    "peon_limpieza_subalterno",
    "oficios_mantenimiento",
    "administrativo",
    "policia_bomberos",
    "informatica",
    "tecnico",
    "social_educacion",
    "otra",
    "varias",
    "no_consta",
]
Sistema = Literal["oposicion", "concurso_oposicion", "concurso", "libre_designacion", "varios", "no_consta"]
Acceso = Literal["libre", "promocion_interna", "movilidad", "mixto", "no_consta"]
Personal = Literal["funcionario", "laboral", "mixto", "no_consta"]

CAMPOS = ("tipo_anuncio", "categoria", "sistema", "acceso", "personal")


def normalizar(texto: str) -> str:
    """Minúsculas, sin tildes y con espacios simples: para comparar citas con el texto original."""
    sin_tildes = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", sin_tildes).strip().lower()


class Clasificacion(BaseModel):
    """Lo que el LLM debe devolver. `extra="forbid"`: cualquier campo inventado invalida la respuesta."""

    model_config = ConfigDict(extra="forbid")

    tipo_anuncio: TipoAnuncio
    categoria: Categoria
    sistema: Sistema
    acceso: Acceso
    personal: Personal
    plaza: str = Field(
        default="",
        max_length=200,
        description="Denominación de la plaza copiada literalmente del anuncio (vacío si no aparece).",
    )

    @field_validator("plaza")
    @classmethod
    def plaza_debe_aparecer_en_el_texto(cls, valor: str, info: ValidationInfo) -> str:
        """Guardrail anti-alucinación: la plaza citada tiene que estar en el anuncio."""
        texto = (info.context or {}).get("texto")
        if valor and texto is not None and normalizar(valor) not in normalizar(texto):
            raise ValueError(f"la plaza '{valor}' no aparece en el texto del anuncio")
        return valor

    def etiquetas(self) -> dict[str, str]:
        return {c: getattr(self, c) for c in CAMPOS}


def puedo_presentarme(etiquetas: dict[str, str]) -> bool:
    """Regla de negocio (no la decide el LLM): convocatoria abierta a candidatos externos."""
    return etiquetas["tipo_anuncio"] == "convocatoria" and etiquetas["acceso"] in ("libre", "mixto")


class PeticionClasificar(BaseModel):
    texto: str = Field(min_length=20, max_length=20_000)
    titulo: str = Field(default="", max_length=1_000)


class RespuestaClasificar(BaseModel):
    clasificacion: Clasificacion
    puedo_presentarme: bool
    modelo: str
    prompt: str
    intentos: int
    latencia_ms: float
