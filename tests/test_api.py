import httpx
import pytest
from fastapi.testclient import TestClient

from app.clasificador import Clasificador
from app.llm import LLMFalso, respuesta_json
from app.main import app, obtener_clasificador

TEXTO = "Una plaza de Peón de mantenimiento de la plantilla de personal laboral fijo, por concurso-oposición."


@pytest.fixture
def cliente():
    def usar(llm):
        app.dependency_overrides[obtener_clasificador] = lambda: Clasificador(llm)
        return TestClient(app)

    yield usar
    app.dependency_overrides.clear()


def test_salud(cliente):
    assert cliente(LLMFalso([])).get("/salud").json() == {"estado": "ok"}


def test_clasificar_ok(cliente):
    llm = LLMFalso(
        [
            respuesta_json(
                categoria="peon_limpieza_subalterno",
                personal="laboral",
                sistema="concurso_oposicion",
                plaza="Peón de mantenimiento",
            )
        ]
    )
    r = cliente(llm).post("/clasificar", json={"texto": TEXTO})
    assert r.status_code == 200
    cuerpo = r.json()
    assert cuerpo["clasificacion"]["categoria"] == "peon_limpieza_subalterno"
    assert cuerpo["puedo_presentarme"] is True
    assert cuerpo["modelo"] == "falso"
    assert "x-request-id" in r.headers


def test_clasificar_llm_invalido_devuelve_502(cliente):
    r = cliente(LLMFalso(["basura", "más basura"])).post("/clasificar", json={"texto": TEXTO})
    assert r.status_code == 502
    assert len(r.json()["detail"]["errores"]) == 2


def test_clasificar_llm_caido_devuelve_503(cliente):
    def caido(sistema, usuario):
        raise httpx.ConnectError("sin conexión")

    r = cliente(LLMFalso(caido)).post("/clasificar", json={"texto": TEXTO})
    assert r.status_code == 503


def test_peticion_demasiado_corta_422(cliente):
    assert cliente(LLMFalso([])).post("/clasificar", json={"texto": "hola"}).status_code == 422


def test_metrics_cuenta_peticiones_y_errores(cliente):
    c = cliente(LLMFalso(["basura"]))
    c.post("/clasificar", json={"texto": TEXTO})
    texto = c.get("/metrics").text
    assert 'clasificador_peticiones_total{estado="502",ruta="/clasificar"}' in texto
    assert 'clasificador_errores_total{tipo="llm_invalido"}' in texto
    assert "clasificador_latencia_segundos_bucket" in texto


def _cuenta_latencia(c) -> float:
    for linea in c.get("/metrics").text.splitlines():
        if linea.startswith("clasificador_latencia_segundos_count"):
            return float(linea.split()[-1])
    return 0.0


def test_422_no_cuenta_en_la_latencia(cliente):
    c = cliente(LLMFalso([respuesta_json()]))
    antes = _cuenta_latencia(c)
    c.post("/clasificar", json={"texto": "hola"})
    assert _cuenta_latencia(c) == antes
    c.post("/clasificar", json={"texto": TEXTO})
    assert _cuenta_latencia(c) == antes + 1
