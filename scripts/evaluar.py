"""Evaluación offline A/B: pasa el conjunto de validación por una o varias configuraciones (modelo + prompt).

Ejemplos:
    python scripts/evaluar.py --config qwen2.5:3b:v1 --config qwen2.5:3b:v2
    python scripts/evaluar.py --config qwen2.5:1.5b:v2 --config qwen2.5:3b:v2 --limite 20

Cada ejecución añade una fila a experimentos/experimentos.csv y guarda las predicciones en
experimentos/predicciones/ para poder revisar los fallos.
"""

from __future__ import annotations

import argparse
import csv
import json
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.clasificador import ClasificacionInvalida, Clasificador  # noqa: E402
from app.evaluacion import resumir  # noqa: E402
from app.llm import OllamaLLM  # noqa: E402

COLUMNAS = [
    "fecha",
    "commit",
    "modelo",
    "prompt",
    "n",
    "acierto_total",
    "acc_tipo_anuncio",
    "acc_categoria",
    "acc_sistema",
    "acc_acceso",
    "acc_personal",
    "f1_macro_categoria",
    "precision_puedo_presentarme",
    "recall_puedo_presentarme",
    "f1_puedo_presentarme",
    "tasa_invalidas",
    "reintentos",
    "latencia_media_s",
    "latencia_p95_s",
    "duracion_total_s",
]


def commit_actual() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"], text=True, stderr=subprocess.DEVNULL
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        return "sin-git"


def evaluar(config: str, ejemplos: list[dict], url: str, salida: Path) -> dict:
    modelo, _, prompt = config.rpartition(":")
    clasificador = Clasificador(OllamaLLM(modelo, url), prompt=prompt)
    verdades, predicciones, latencias, reintentos = [], [], [], 0
    nombre = f"{datetime.now():%Y%m%d_%H%M%S}_{modelo.replace(':', '-').replace('/', '_')}_{prompt}"
    (salida / "predicciones").mkdir(parents=True, exist_ok=True)
    inicio = time.perf_counter()
    with (salida / "predicciones" / f"{nombre}.jsonl").open("w", encoding="utf-8") as f:
        for i, ej in enumerate(ejemplos, 1):
            t0 = time.perf_counter()
            try:
                r = clasificador.clasificar(ej["texto"], ej["titulo"])
                pred, error = r.clasificacion.etiquetas(), None
                reintentos += r.intentos - 1
            except ClasificacionInvalida as e:
                pred, error = None, e.errores
            latencias.append((time.perf_counter() - t0) * 1000)
            verdades.append(ej["etiquetas"])
            predicciones.append(pred)
            f.write(
                json.dumps(
                    {"id": ej["id"], "verdad": ej["etiquetas"], "prediccion": pred, "error": error}, ensure_ascii=False
                )
                + "\n"
            )
            ok = pred == ej["etiquetas"]
            print(f"  [{config}] {i}/{len(ejemplos)} {'OK ' if ok else 'MAL'} {latencias[-1] / 1000:.1f}s", flush=True)
    res = resumir(verdades, predicciones, latencias, reintentos)
    res.update(
        {
            "fecha": datetime.now().isoformat(timespec="seconds"),
            "commit": commit_actual(),
            "modelo": modelo,
            "prompt": prompt,
            "duracion_total_s": time.perf_counter() - inicio,
        }
    )
    return res


def guardar(res: dict, csv_path: Path) -> None:
    nuevo = not csv_path.exists()
    with csv_path.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNAS)
        if nuevo:
            w.writeheader()
        w.writerow({k: (round(v, 4) if isinstance(v, float) else v) for k, v in res.items() if k in COLUMNAS})


def tabla(resultados: list[dict]) -> str:
    cols = [
        ("modelo", "Modelo"),
        ("prompt", "Prompt"),
        ("acierto_total", "Acierto total"),
        ("acc_categoria", "Categoría"),
        ("acc_acceso", "Acceso"),
        ("f1_macro_categoria", "F1 macro cat."),
        ("precision_puedo_presentarme", "Precisión 'puedo presentarme'"),
        ("recall_puedo_presentarme", "Recall 'puedo presentarme'"),
        ("tasa_invalidas", "Inválidas"),
        ("latencia_media_s", "Latencia media (s)"),
    ]
    filas = ["| " + " | ".join(t for _, t in cols) + " |", "|" + "---|" * len(cols)]
    for r in resultados:
        celdas = []
        for k, _ in cols:
            v = r[k]
            celdas.append(f"{v:.1f}" if k.startswith("latencia") else f"{v:.0%}" if isinstance(v, float) else str(v))
        filas.append("| " + " | ".join(celdas) + " |")
    return "\n".join(filas)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", action="append", required=True, help="modelo:prompt, p. ej. qwen2.5:3b:v2")
    ap.add_argument("--datos", type=Path, default=Path("data/validacion.jsonl"))
    ap.add_argument("--limite", type=int, default=0, help="usar solo los N primeros ejemplos")
    ap.add_argument("--url", default="http://localhost:11434")
    ap.add_argument("--salida", type=Path, default=Path("experimentos"))
    args = ap.parse_args()

    ejemplos = [json.loads(linea) for linea in args.datos.read_text(encoding="utf-8").splitlines() if linea]
    if args.limite:
        ejemplos = ejemplos[: args.limite]
    resultados = []
    for config in args.config:
        print(f"Evaluando {config} con {len(ejemplos)} ejemplos...", flush=True)
        res = evaluar(config, ejemplos, args.url, args.salida)
        guardar(res, args.salida / "experimentos.csv")
        resultados.append(res)
    print("\n" + tabla(resultados))


if __name__ == "__main__":
    main()
