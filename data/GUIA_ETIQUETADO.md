# Guía de etiquetado

`validacion.jsonl` contiene 80 anuncios de la sección II.B del BOE (Administración Local de Andalucía,
septiembre–diciembre de 2026): los 32 de la provincia de Sevilla y 48 de otras provincias elegidos al azar
(semilla 42). Son datos públicos de la [API de datos abiertos del BOE](https://www.boe.es/datosabiertos/).

Cada anuncio tiene 5 etiquetas, todas **objetivas**: se comprueban leyendo el texto.

| Campo | Valores | Criterio |
|---|---|---|
| `tipo_anuncio` | convocatoria, modificacion | `modificacion` si rectifica, corrige, amplía o deja sin efecto un anuncio previo |
| `categoria` | peon_limpieza_subalterno, oficios_mantenimiento, administrativo, policia_bomberos, informatica, tecnico, social_educacion, otra, varias, no_consta | `varias` si hay plazas de categorías distintas; `no_consta` si el texto no dice la plaza |
| `sistema` | oposicion, concurso_oposicion, concurso, libre_designacion, varios, no_consta | `varios` si hay plazas con sistemas distintos |
| `acceso` | libre, promocion_interna, movilidad, mixto, no_consta | el turno reservado a discapacidad cuenta como `libre` |
| `personal` | funcionario, laboral, mixto, no_consta | funcionario = plaza de una "escala"; laboral = "plantilla de personal laboral" |

Casos dudosos y cómo se resolvieron:

- Peón de mantenimiento → `peon_limpieza_subalterno` (no requiere oficio).
- Ayudante de albañil, maquinista o herrero → `oficios_mantenimiento`.
- Jefatura de negociado → `administrativo`; jefatura de servicio o dirección → `tecnico`.
- Técnico de bienestar social → `social_educacion`; técnico de empleo o de turismo → `tecnico`.
- Sepulturero, encargado de cementerio, dinamizador o auxiliar de biblioteca → `otra`.

**Proceso:** primero un borrador con reglas (expresiones regulares) y después una revisión manual uno a uno
del texto de los 80 anuncios. En esa revisión se corrigieron las etiquetas de 10 anuncios. El borrador de reglas no se usa como
"modelo" en la evaluación.

`convocatorias_boe.jsonl` contiene los 201 anuncios descargados, también los no etiquetados.
