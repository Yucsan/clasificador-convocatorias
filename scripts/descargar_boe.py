"""Descarga anuncios de convocatorias de Administración Local de Andalucía desde la API abierta del BOE.

Uso:
    python scripts/descargar_boe.py --dias 60 --salida data/convocatorias_boe.jsonl

Solo usa datos públicos (https://www.boe.es/datosabiertos/). Hace una petición cada 0,3 s para no cargar el servidor.
"""

from __future__ import annotations

import argparse
import json
import re
import time
import xml.etree.ElementTree as ET
from datetime import date, timedelta
from pathlib import Path

import httpx

SUMARIO = "https://www.boe.es/datosabiertos/api/boe/sumario/{fecha}"
XML_DOC = "https://www.boe.es/diario_boe/xml.php?id={id}"
PROVINCIAS = ("Sevilla", "Cádiz", "Huelva", "Córdoba", "Málaga", "Granada", "Jaén", "Almería")
PATRON_PROVINCIA = re.compile(r"\((" + "|".join(PROVINCIAS) + r")\)")
PAUSA = 0.3


def lista(x):
    if isinstance(x, list):
        return x
    return [x] if x else []


def anuncios_del_dia(cliente: httpx.Client, dia: date) -> list[dict]:
    r = cliente.get(SUMARIO.format(fecha=dia.strftime("%Y%m%d")), headers={"Accept": "application/json"})
    if r.status_code != 200:
        return []  # domingo o día sin BOE
    sumario = r.json().get("data", {}).get("sumario", {})
    salida = []
    for diario in lista(sumario.get("diario")):
        for seccion in lista(diario.get("seccion")):
            if seccion.get("codigo") != "2B":
                continue
            for dep in lista(seccion.get("departamento")):
                if "LOCAL" not in (dep.get("nombre") or "").upper():
                    continue
                items = lista(dep.get("item")) + [i for e in lista(dep.get("epigrafe")) for i in lista(e.get("item"))]
                for it in items:
                    m = PATRON_PROVINCIA.search(it.get("titulo", ""))
                    if m:
                        salida.append(
                            {
                                "id": it["identificador"],
                                "fecha": dia.isoformat(),
                                "provincia": m.group(1),
                                "titulo": it["titulo"],
                            }
                        )
    return salida


def texto_del_anuncio(cliente: httpx.Client, ident: str) -> str:
    r = cliente.get(XML_DOC.format(id=ident))
    r.raise_for_status()
    raiz = ET.fromstring(r.content)
    nodo = raiz.find("texto")
    if nodo is None:
        return ""
    parrafos = ["".join(p.itertext()).strip() for p in nodo.iter("p")]
    return "\n".join(p for p in parrafos if p)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dias", type=int, default=60)
    ap.add_argument("--hasta", type=date.fromisoformat, default=date.today())
    ap.add_argument("--salida", type=Path, default=Path("data/convocatorias_boe.jsonl"))
    args = ap.parse_args()

    args.salida.parent.mkdir(parents=True, exist_ok=True)
    vistos: set[str] = set()
    if args.salida.exists():
        vistos = {json.loads(linea)["id"] for linea in args.salida.read_text(encoding="utf-8").splitlines() if linea}

    nuevos = 0
    with (
        httpx.Client(timeout=30, headers={"User-Agent": "clasificador-convocatorias/0.1"}) as cliente,
        args.salida.open("a", encoding="utf-8") as f,
    ):
        for n in range(args.dias):
            dia = args.hasta - timedelta(days=n)
            if dia.weekday() == 6:
                continue
            for a in anuncios_del_dia(cliente, dia):
                if a["id"] in vistos:
                    continue
                time.sleep(PAUSA)
                a["texto"] = texto_del_anuncio(cliente, a["id"])
                f.write(json.dumps(a, ensure_ascii=False) + "\n")
                vistos.add(a["id"])
                nuevos += 1
            time.sleep(PAUSA)
    print(f"Anuncios nuevos: {nuevos}. Total en {args.salida}: {len(vistos)}")


if __name__ == "__main__":
    main()
