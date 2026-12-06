import json
from pathlib import Path

import pytest

from app.esquema import CAMPOS, Clasificacion
from app.evaluacion import f1_macro, percentil, precision_recall_f1, resumir

V = {
    "tipo_anuncio": "convocatoria",
    "categoria": "administrativo",
    "sistema": "oposicion",
    "acceso": "libre",
    "personal": "funcionario",
}


def test_precision_recall_f1():
    p, r, f1 = precision_recall_f1([True, True, False, False], [True, False, True, False])
    assert (p, r, f1) == (0.5, 0.5, 0.5)


def test_precision_recall_sin_positivos():
    assert precision_recall_f1([False], [False]) == (0.0, 0.0, 0.0)


def test_f1_macro_perfecto():
    assert f1_macro(["a", "b", "b"], ["a", "b", "b"]) == 1.0


def test_percentil():
    assert percentil([1, 2, 3, 4, 5], 50) == 3
    assert percentil([], 95) == 0.0


def test_resumir_cuenta_invalidas_como_fallo():
    mal = dict(V, acceso="promocion_interna")
    res = resumir([V, V, V], [V, mal, None], [1000, 2000, 3000], reintentos=1)
    assert res["acc_tipo_anuncio"] == pytest.approx(2 / 3)
    assert res["acc_acceso"] == pytest.approx(1 / 3)
    assert res["acierto_total"] == pytest.approx(1 / 3)
    assert res["tasa_invalidas"] == pytest.approx(1 / 3)
    assert res["precision_puedo_presentarme"] == 1.0
    assert res["recall_puedo_presentarme"] == pytest.approx(1 / 3)
    assert res["latencia_media_s"] == 2.0


def test_dataset_de_validacion_es_coherente_con_el_esquema():
    """Las etiquetas hechas a mano tienen que ser valores que el modelo pueda devolver."""
    ruta = Path(__file__).resolve().parents[1] / "data" / "validacion.jsonl"
    filas = [json.loads(linea) for linea in ruta.read_text(encoding="utf-8").splitlines() if linea]
    assert len(filas) >= 50
    assert len({f["id"] for f in filas}) == len(filas)
    for f in filas:
        assert set(f["etiquetas"]) == set(CAMPOS)
        Clasificacion.model_validate({**f["etiquetas"], "plaza": ""})
