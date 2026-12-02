"""Pruebas de las tablas editables de un perfil genérico, sin red."""

import pandas as pd

from procesamiento_documental.perfiles import DocumentProfile, ProfileField
from procesamiento_documental.tablas_perfil import (
    profile_tables_to_entities,
    profile_to_tables,
    table_title,
    validate_profile_tables,
)

PROFILE = DocumentProfile(
    id="bank-statement",
    name="Extracto bancario",
    description="",
    fields=(
        ProfileField("bank_name", required=True),
        ProfileField("account.number"),
        ProfileField("capital", type="number"),
        ProfileField("branches", type="integer"),
        ProfileField("active", type="boolean"),
        ProfileField("opened", type="date"),
        ProfileField("transactions[].date", type="date"),
        ProfileField("transactions[].description"),
        ProfileField("transactions[].amount", type="number"),
        ProfileField("tags[]"),
        ProfileField("transactions[].lines[].code"),
        ProfileField("transactions[].lines[].qty", type="integer"),
    ),
)

DATA = {
    "bank_name": "BANCO DE BILBAO",
    "account": {"number": None},
    "capital": 200000000,
    "branches": 3,
    "active": True,
    "opened": "1941-11-06",
    "transactions": [
        {
            "date": None,
            "description": "Saldo anterior",
            "amount": 70000,
            "lines": [{"code": "A1", "qty": 2}],
        },
        {"date": "1941-11-07", "description": "Ingreso", "amount": 12.5, "lines": None},
    ],
    "tags": ["pagado", "cheque"],
}


def test_los_campos_sueltos_van_a_una_tabla_y_cada_lista_tiene_la_suya():
    tables = profile_to_tables(PROFILE, DATA)

    assert list(tables) == ["campos", "lista:transactions", "lista:tags"]
    fields = tables["campos"].set_index("campo")["valor"].to_dict()
    assert fields == {
        "bank_name": "BANCO DE BILBAO",
        "account.number": "",
        "capital": "200000000",
        "branches": "3",
        "active": "true",
        "opened": "1941-11-06",
    }
    assert list(tables["lista:transactions"].columns) == [
        "date",
        "description",
        "amount",
        "lines",
    ]
    assert tables["lista:transactions"]["description"].tolist() == [
        "Saldo anterior",
        "Ingreso",
    ]
    assert tables["lista:tags"]["valor"].tolist() == ["pagado", "cheque"]


def test_una_lista_dentro_de_otra_cabe_en_una_celda_como_json():
    tables = profile_to_tables(PROFILE, DATA)

    cells = tables["lista:transactions"]["lines"].tolist()
    assert cells[0] == '[{"code": "A1", "qty": 2}]'
    assert pd.isna(cells[1])


def test_sin_editar_las_tablas_devuelven_el_mismo_json():
    tables = profile_to_tables(PROFILE, DATA)

    assert profile_tables_to_entities(PROFILE, tables) == DATA


def test_las_celdas_vuelven_con_el_tipo_de_su_campo():
    tables = profile_to_tables(PROFILE, DATA)
    tables["campos"].loc[tables["campos"]["campo"] == "capital", "valor"] = "150.5"
    tables["campos"].loc[tables["campos"]["campo"] == "active", "valor"] = "No"
    tables["campos"].loc[tables["campos"]["campo"] == "bank_name", "valor"] = "007"

    entities = profile_tables_to_entities(PROFILE, tables)

    assert entities["capital"] == 150.5
    assert entities["active"] is False
    # Un texto no se convierte nunca: conserva los ceros a la izquierda.
    assert entities["bank_name"] == "007"


def test_una_celda_vacia_es_null_una_fila_en_blanco_no_cuenta_y_sin_filas_es_null():
    tables = profile_to_tables(PROFILE, DATA)
    tables["lista:transactions"].loc[len(tables["lista:transactions"])] = [None] * 4
    tables["lista:tags"] = tables["lista:tags"].iloc[0:0]
    tables["campos"].loc[tables["campos"]["campo"] == "opened", "valor"] = " "

    entities = profile_tables_to_entities(PROFILE, tables)

    assert len(entities["transactions"]) == 2
    assert entities["tags"] is None
    assert entities["opened"] is None


def test_una_fila_nueva_se_anade_a_la_lista():
    tables = profile_to_tables(PROFILE, DATA)
    tables["lista:transactions"].loc[len(tables["lista:transactions"])] = [
        "1941-12-01",
        "Pago",
        "-30",
        None,
    ]

    entities = profile_tables_to_entities(PROFILE, tables)

    assert entities["transactions"][-1] == {
        "date": "1941-12-01",
        "description": "Pago",
        "amount": -30,
        "lines": None,
    }


def test_un_json_dentro_de_una_celda_se_lee_y_uno_roto_lo_senala_la_validacion():
    tables = profile_to_tables(PROFILE, DATA)
    tables["lista:transactions"].loc[0, "lines"] = '[{"code": "B2", "qty": 5}]'
    assert profile_tables_to_entities(PROFILE, tables)["transactions"][0]["lines"] == [
        {"code": "B2", "qty": 5}
    ]

    tables["lista:transactions"].loc[0, "lines"] = "[{roto"
    result = validate_profile_tables(PROFILE, tables)

    assert not result.is_valid
    assert any("lines" in error for error in result.errors)


def test_la_validacion_nombra_el_campo_con_el_valor_que_no_encaja():
    tables = profile_to_tables(PROFILE, DATA)
    tables["campos"].loc[tables["campos"]["campo"] == "branches", "valor"] = "tres"
    tables["campos"].loc[tables["campos"]["campo"] == "opened", "valor"] = "06/11/1941"

    result = validate_profile_tables(PROFILE, tables)

    assert not result.is_valid
    assert any(error.startswith("$.branches") for error in result.errors)
    assert any(error.startswith("$.opened") for error in result.errors)
    # El JSON reconstruido se devuelve igualmente, para mostrarlo y corregirlo.
    assert result.data["branches"] == "tres"


def test_los_datos_correctos_validan_y_los_ausentes_se_listan():
    result = validate_profile_tables(PROFILE, profile_to_tables(PROFILE, DATA))

    assert result.is_valid
    assert result.data == DATA
    assert "account.number" in result.missing_fields
    assert "transactions[0].date" in result.missing_fields


def test_una_lista_sin_datos_conserva_sus_columnas_para_rellenarla():
    tables = profile_to_tables(PROFILE, {"bank_name": "X", "transactions": None})

    assert list(tables["lista:transactions"].columns) == [
        "date",
        "description",
        "amount",
        "lines",
    ]
    assert tables["lista:transactions"].empty
    assert list(tables["lista:tags"].columns) == ["valor"]


def test_las_listas_dentro_de_un_objeto_usan_su_ruta_completa():
    profile = DocumentProfile(
        id="invoice",
        name="Factura",
        description="",
        fields=(
            ProfileField("customer.name"),
            ProfileField("customer.orders[].id"),
        ),
    )
    data = {"customer": {"name": "Ana", "orders": [{"id": "1"}, {"id": "2"}]}}
    tables = profile_to_tables(profile, data)

    assert list(tables) == ["campos", "lista:customer.orders"]
    assert profile_tables_to_entities(profile, tables) == data


def test_los_titulos_de_las_tablas():
    assert table_title("campos") == "Campos"
    assert table_title("lista:transactions") == "Lista «transactions»"
