"""Versiones del prompt. El script de evaluación compara unas con otras (A/B offline)."""

from __future__ import annotations

_FORMATO = (
    'Responde SOLO con un objeto JSON con las claves: "tipo_anuncio", "categoria", "sistema", "acceso", '
    '"personal" y "plaza".'
)

V1 = f"""Clasifica este anuncio de empleo público del BOE.
Valores permitidos:
- tipo_anuncio: convocatoria | modificacion
- categoria: peon_limpieza_subalterno | oficios_mantenimiento | administrativo | policia_bomberos | informatica |
  tecnico | social_educacion | otra | varias | no_consta
- sistema: oposicion | concurso_oposicion | concurso | libre_designacion | varios | no_consta
- acceso: libre | promocion_interna | movilidad | mixto | no_consta
- personal: funcionario | laboral | mixto | no_consta
- plaza: nombre de la plaza tal y como aparece en el texto
{_FORMATO}"""

V2 = f"""Eres un asistente que clasifica anuncios de oposiciones de ayuntamientos publicados en el BOE.
Lee el anuncio y rellena cada campo con UNO de los valores permitidos.

tipo_anuncio
- convocatoria: anuncia que se han publicado las bases de una convocatoria y abre plazo.
- modificacion: rectifica, corrige, amplía o deja sin efecto un anuncio anterior.

categoria (de la plaza o plazas)
- peon_limpieza_subalterno: peón, limpiador/a, lavandero/a, conserje, ordenanza (sin oficio).
- oficios_mantenimiento: oficiales y ayudantes de oficio: albañil, electricista, jardinero, fontanero,
  pintor, mantenimiento, conductor, maquinista.
- administrativo: administrativo/a, auxiliar administrativo/a, jefatura de negociado.
- policia_bomberos: policía local (cualquier rango), bombero/a y mandos de bomberos.
- informatica: técnico/a informático/a, sistemas, programación.
- tecnico: titulados no informáticos: TAG, arquitecto, ingeniero, jurídico, economista, técnico de empleo,
  directores y jefaturas de servicio.
- social_educacion: trabajador/a social, educador/a, monitor/a, ayuda a domicilio, bienestar social.
- otra: cualquier otra plaza única (sepulturero, encargado de cementerio, dinamizador...).
- varias: el anuncio incluye plazas de categorías distintas.
- no_consta: el texto no dice qué plaza es.

sistema: oposicion | concurso_oposicion | concurso | libre_designacion | varios (si hay plazas con
sistemas distintos) | no_consta.
acceso: libre ("turno libre") | promocion_interna | movilidad | mixto (plazas en turnos distintos) | no_consta.
personal: funcionario (plazas de una "escala") | laboral ("plantilla de personal laboral") | mixto | no_consta.
plaza: copia LITERALMENTE del texto el nombre de la primera plaza (por ejemplo "Auxiliar Administrativo/a").
Si no aparece, deja "".

{_FORMATO}"""

# v3 = v2 sin el ejemplo literal de plaza: en la primera prueba el modelo de 1.5B copiaba
# "Auxiliar Administrativo/a" del prompt aunque el anuncio fuera de otra plaza (lo detectó el guardrail).
V3 = V2.replace(
    'plaza: copia LITERALMENTE del texto el nombre de la primera plaza (por ejemplo "Auxiliar Administrativo/a").',
    "plaza: copia LITERALMENTE del anuncio el nombre de la primera plaza (las palabras que van justo después de\n"
    '"plaza de" o "puesto de"). No inventes ni traduzcas el nombre.',
)

# v4 = v3 + reglas y ejemplos para los fallos medidos con v3 (README, "Errores más frecuentes"):
# anuncios con varias plazas, valores supuestos cuando el texto no los dice, la palabra "Administración"
# de la escala, informática clasificada como técnico y textos que no son anuncios de empleo.
# Los ejemplos son INVENTADOS (no salen del conjunto de validación) para no contaminar la evaluación.
V4 = (
    V3.replace(
        "- modificacion: rectifica, corrige, amplía o deja sin efecto un anuncio anterior.",
        "- modificacion: rectifica, corrige, amplía o deja sin efecto un anuncio anterior.\n"
        "- otro: el texto no es un anuncio de empleo público (en ese caso, todo lo demás es no_consta).",
    )
    .replace(
        "- informatica: técnico/a informático/a, sistemas, programación.",
        '- informatica: cualquier plaza de informática, sistemas o programación, aunque se llame "técnico".',
    )
    .replace(
        f"\n{_FORMATO}",
        """
REGLAS IMPORTANTES
1. Lee TODAS las plazas antes de responder. Si hay plazas de categorías distintas, categoria = varias.
   Si tienen turnos distintos, acceso = mixto. Si tienen sistemas distintos, sistema = varios.
2. No supongas nada: si el texto no dice el sistema, el turno o el tipo de personal, usa no_consta.
3. "Escala de Administración General/Especial" aparece en casi todas las plazas: NO significa que la
   plaza sea administrativa. Decide la categoría por el nombre de la plaza.

EJEMPLOS (inventados)
Anuncio: ...para proveer: Una plaza de Guía de Museo de la plantilla de personal laboral fijo, por el
sistema de concurso, en turno libre. Dos plazas de Ordenanza, pertenecientes a la escala de Administración
General, subescala Subalterna, por el sistema de oposición, en turno de promoción interna.
JSON: {"tipo_anuncio": "convocatoria", "categoria": "varias", "sistema": "varios", "acceso": "mixto",
"personal": "mixto", "plaza": "Guía de Museo"}

Anuncio: ...se ha publicado anuncio de rectificación de las bases de la convocatoria para proveer varias
plazas. Se abre un nuevo plazo de presentación de instancias.
JSON: {"tipo_anuncio": "modificacion", "categoria": "no_consta", "sistema": "no_consta",
"acceso": "no_consta", "personal": "no_consta", "plaza": ""}

Anuncio: ...para proveer: Una plaza de Delineante, perteneciente a la escala de Administración Especial,
subescala Técnica, por el sistema de oposición, en turno libre.
JSON: {"tipo_anuncio": "convocatoria", "categoria": "tecnico", "sistema": "oposicion", "acceso": "libre",
"personal": "funcionario", "plaza": "Delineante"}

Anuncio: Se informa del corte de agua en la calle Mayor el lunes de 9 a 13 horas.
JSON: {"tipo_anuncio": "otro", "categoria": "no_consta", "sistema": "no_consta", "acceso": "no_consta",
"personal": "no_consta", "plaza": ""}

"""
        + _FORMATO,
    )
)

PROMPTS: dict[str, str] = {"v1": V1, "v2": V2, "v3": V3, "v4": V4}


def mensaje_usuario(texto: str, titulo: str = "") -> str:
    cabecera = f"Título: {titulo}\n" if titulo else ""
    return f"{cabecera}Anuncio:\n{texto}"
