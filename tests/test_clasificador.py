import pytest

from app.clasificador import ClasificacionInvalida, Clasificador
from app.esquema import Clasificacion, puedo_presentarme
from app.llm import LLMFalso, respuesta_json

TEXTO = (
    "En el «Boletín Oficial de la Provincia de Sevilla» se han publicado las bases que han de regir la "
    "convocatoria para proveer: Dos plazas de Auxiliar Administrativo/a, pertenecientes a la escala de "
    "Administración General, por el sistema de oposición, en turno libre."
)


def test_respuesta_valida_a_la_primera():
    llm = LLMFalso([respuesta_json(plaza="Auxiliar Administrativo/a")])
    r = Clasificador(llm).clasificar(TEXTO)
    assert r.intentos == 1
    assert r.clasificacion.categoria == "administrativo"
    assert llm.llamadas == 1


def test_json_roto_se_reintenta():
    llm = LLMFalso(["esto no es json", respuesta_json()])
    r = Clasificador(llm).clasificar(TEXTO)
    assert r.intentos == 2


def test_valor_fuera_de_lista_se_rechaza():
    llm = LLMFalso([respuesta_json(categoria="astronauta"), respuesta_json(categoria="administrativo")])
    r = Clasificador(llm).clasificar(TEXTO)
    assert r.intentos == 2
    assert r.clasificacion.categoria == "administrativo"


def test_campo_inventado_se_rechaza():
    crudo = respuesta_json()[:-1] + ', "sueldo": "2000"}'
    with pytest.raises(ClasificacionInvalida):
        Clasificador(LLMFalso([crudo])).clasificar(TEXTO)


def test_plaza_inventada_se_rechaza_guardrail_anti_alucinacion():
    llm = LLMFalso([respuesta_json(plaza="Ingeniero de Caminos")])
    with pytest.raises(ClasificacionInvalida) as e:
        Clasificador(llm, max_intentos=1).clasificar(TEXTO)
    assert "no aparece en el texto" in str(e.value)


def test_plaza_se_compara_sin_tildes_ni_mayusculas():
    c = Clasificacion.model_validate_json(respuesta_json(plaza="auxiliar administrativo/a"), context={"texto": TEXTO})
    assert c.plaza == "auxiliar administrativo/a"


def test_el_reintento_explica_el_error_al_modelo():
    mensajes = []

    def responder(sistema, usuario):
        mensajes.append(usuario)
        return "{}" if len(mensajes) == 1 else respuesta_json()

    Clasificador(LLMFalso(responder)).clasificar(TEXTO)
    assert "no era válida" in mensajes[1]


def test_prompt_desconocido():
    with pytest.raises(ValueError):
        Clasificador(LLMFalso([respuesta_json()]), prompt="v99")


@pytest.mark.parametrize(
    ("tipo", "acceso", "esperado"),
    [
        ("convocatoria", "libre", True),
        ("convocatoria", "mixto", True),
        ("convocatoria", "promocion_interna", False),
        ("modificacion", "libre", False),
    ],
)
def test_regla_puedo_presentarme(tipo, acceso, esperado):
    assert puedo_presentarme({"tipo_anuncio": tipo, "acceso": acceso}) is esperado


def test_texto_que_no_es_un_anuncio_de_empleo():
    llm = LLMFalso(
        [
            respuesta_json(
                tipo_anuncio="otro",
                categoria="no_consta",
                sistema="no_consta",
                acceso="no_consta",
                personal="no_consta",
            )
        ]
    )
    r = Clasificador(llm, prompt="v4").clasificar("Se informa del corte de agua en la calle Mayor el lunes.")
    assert r.clasificacion.tipo_anuncio == "otro"
    assert puedo_presentarme(r.clasificacion.etiquetas()) is False


def test_los_ejemplos_del_prompt_v4_no_salen_del_conjunto_de_validacion():
    """Los ejemplos few-shot son inventados: ninguna plaza de ejemplo aparece en los anuncios evaluados."""
    import json
    from pathlib import Path

    from app.esquema import normalizar

    ruta = Path(__file__).resolve().parents[1] / "data" / "validacion.jsonl"
    textos = [normalizar(json.loads(linea)["texto"]) for linea in ruta.read_text(encoding="utf-8").splitlines()]
    for plaza in ("Guía de Museo", "Delineante", "corte de agua"):
        assert not any(normalizar(plaza) in t for t in textos), plaza
