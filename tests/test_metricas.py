"""Pruebas de comparación de extracciones sin llamadas externas."""

from procesamiento_documental.metricas import compare_extraction


def test_compara_campos_anidados_y_listas_normalizando_texto():
    reference = {
        "hospital": {"name": "Centro  Norte"},
        "procedures": [{"desc": "Radiografía"}],
        "unused": None,
    }
    prediction = {
        "hospital": {"name": " centro norte "},
        "procedures": [{"desc": "RADIOGRAFÍA"}],
    }

    metrics = compare_extraction(reference, prediction)

    assert (metrics.total, metrics.correct, metrics.missing, metrics.complete) == (
        2,
        2,
        0,
        True,
    )


def test_cuenta_ausentes_e_incorrectos_sin_penalizar_nulos_de_referencia():
    reference = {
        "hospital": {"name": "Centro", "address": "Calle 1"},
        "diagnosis": "A",
        "procedures": [],
        "optional": None,
    }
    prediction = {
        "hospital": {"name": None},
        "diagnosis": "B",
        "procedures": [],
    }

    metrics = compare_extraction(reference, prediction)

    assert (metrics.total, metrics.correct, metrics.missing, metrics.complete) == (
        4,
        1,
        2,
        False,
    )


def test_sin_campos_evaluables_no_cuenta_como_documento_correcto():
    metrics = compare_extraction({"name": None}, {})

    assert metrics.total == 0
    assert not metrics.complete
