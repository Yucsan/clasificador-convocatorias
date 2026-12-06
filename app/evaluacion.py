"""Métricas de evaluación (sin dependencias externas para que se puedan probar en CI)."""

from __future__ import annotations

from statistics import mean

from app.esquema import CAMPOS, puedo_presentarme


def precision_recall_f1(verdad: list[bool], prediccion: list[bool]) -> tuple[float, float, float]:
    vp = sum(v and p for v, p in zip(verdad, prediccion, strict=True))
    fp = sum(p and not v for v, p in zip(verdad, prediccion, strict=True))
    fn = sum(v and not p for v, p in zip(verdad, prediccion, strict=True))
    precision = vp / (vp + fp) if vp + fp else 0.0
    recall = vp / (vp + fn) if vp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return precision, recall, f1


def f1_macro(verdad: list[str], prediccion: list[str | None]) -> float:
    """Media del F1 de cada clase presente en la verdad (las clases raras pesan lo mismo que las comunes)."""
    clases = sorted(set(verdad))
    return mean(precision_recall_f1([v == c for v in verdad], [p == c for p in prediccion])[2] for c in clases)


def percentil(valores: list[float], p: float) -> float:
    if not valores:
        return 0.0
    ordenados = sorted(valores)
    k = min(len(ordenados) - 1, max(0, round(p / 100 * (len(ordenados) - 1))))
    return ordenados[k]


def resumir(
    verdades: list[dict[str, str]],
    predicciones: list[dict[str, str] | None],
    latencias_ms: list[float],
    reintentos: int,
) -> dict[str, float]:
    """`predicciones[i]` es None si el LLM no dio una respuesta válida: cuenta como fallo en todo."""
    n = len(verdades)
    res: dict[str, float] = {"n": n}
    for campo in CAMPOS:
        res[f"acc_{campo}"] = (
            sum(p is not None and p[campo] == v[campo] for v, p in zip(verdades, predicciones, strict=True)) / n
        )
    res["acierto_total"] = (
        sum(p is not None and all(p[c] == v[c] for c in CAMPOS) for v, p in zip(verdades, predicciones, strict=True))
        / n
    )
    res["f1_macro_categoria"] = f1_macro(
        [v["categoria"] for v in verdades], [p["categoria"] if p else None for p in predicciones]
    )
    pr, rc, f1 = precision_recall_f1(
        [puedo_presentarme(v) for v in verdades], [p is not None and puedo_presentarme(p) for p in predicciones]
    )
    res.update({"precision_puedo_presentarme": pr, "recall_puedo_presentarme": rc, "f1_puedo_presentarme": f1})
    res["tasa_invalidas"] = sum(p is None for p in predicciones) / n
    res["reintentos"] = reintentos
    res["latencia_media_s"] = mean(latencias_ms) / 1000 if latencias_ms else 0.0
    res["latencia_p95_s"] = percentil(latencias_ms, 95) / 1000
    return res
