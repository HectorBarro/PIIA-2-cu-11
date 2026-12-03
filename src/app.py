"""Interfaz Streamlit para inspeccionar documentos y sus resultados."""

import hashlib
import json
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

from procesamiento_documental.cliente import ModelClient
from procesamiento_documental.demo_errores import (
    DEMO_ENV_VAR,
    QUERY_PARAM,
    SimulatedClient,
    configuration_error,
    demo_mode,
)
from procesamiento_documental.exportacion import (
    export_file_name,
    to_csv_bytes,
    to_excel_bytes,
    to_json_bytes,
)
from procesamiento_documental.ingesta import (
    is_jpeg,
    is_supported_document,
    load_dataset,
    render_document_pages,
)
from procesamiento_documental.integraciones import (
    ErrorProcesamiento,
    IntegracionPendienteError,
    detectar_perfil,
    extraer_campo_adicional,
    extraer_campo_adicional_con_perfil,
    extraer_con_perfil,
    procesar_documento,
    proponer_perfil,
    responder_pregunta,
)
from procesamiento_documental.localizacion import (
    ErrorOCR,
    draw_evidence_boxes,
    draw_numbered_boxes,
    locate_evidence,
    recognize_image,
    recognize_pages,
    warm_up_ocr,
)
from procesamiento_documental.mensajes import (
    OCR_DRAW_ERROR_NOTE,
    OCR_ERROR_MESSAGE,
    OCR_UNAVAILABLE_NOTE,
    STAGE_ADDITIONAL_FIELD,
    STAGE_QUESTION,
    UserMessage,
    model_error_message,
)
from procesamiento_documental.metricas import (
    load_aggregate,
    model_test_view,
    summarize_metrics,
    summarize_model_test,
)
from procesamiento_documental.perfiles import (
    DocumentProfile,
    ProfileError,
    ProfileStore,
)
from procesamiento_documental.pipeline import STAGE_CLASSIFICATION, STAGE_EXTRACTION
from procesamiento_documental.prompts import (
    DOCUMENT_TYPE_BILL,
    DOCUMENT_TYPE_DISCHARGE_SUMMARY,
)
from procesamiento_documental.tablas import (
    TABLE_FIELDS,
    TABLE_MEDICATIONS,
    TABLE_PROCEDURES,
    entities_to_tables,
    validate_tables,
)
from procesamiento_documental.tablas_perfil import (
    profile_to_tables,
    table_title,
    validate_profile_tables,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
AGGREGATE_PATH = PROJECT_ROOT / "resultados" / "evaluacion_agregada.csv"
EVALUATION_COMMAND = "python script/evaluar_metricas.py --integrante N --dia N"
AGGREGATION_COMMAND = "python script/agregar_evaluacion.py"
# Opción del selector que elige el perfil guardado que encaja con el documento.
AUTO_PROFILE = "__auto__"

load_dotenv(PROJECT_ROOT / ".env")

DOCUMENT_TYPE_LABELS = {
    DOCUMENT_TYPE_BILL: "Factura médica",
    DOCUMENT_TYPE_DISCHARGE_SUMMARY: "Informe de alta",
}
STAGE_LABELS = {
    STAGE_CLASSIFICATION: "clasificación",
    STAGE_EXTRACTION: "extracción",
}
LATENCY_HELP = (
    "Tiempo que el modelo de Groq tarda en responder, sumando sus llamadas. "
    "No cuenta las esperas por el límite de uso ni el OCR."
)
TOTAL_TIME_HELP = (
    "Tiempo desde que se pulsa «Procesar documento» hasta tener el resultado: "
    "llamadas al modelo, esperas por el límite de uso de Groq y OCR local."
)
# Mensaje para un fallo que no viene del modelo: un error del propio código.
UNEXPECTED_ERROR_MESSAGE = model_error_message(None)
TABLE_TITLES = {
    TABLE_FIELDS: "Campos",
    TABLE_PROCEDURES: "Procedimientos",
    TABLE_MEDICATIONS: "Medicamentos",
}
# Extensión, etiqueta del botón y tipo MIME de cada formato de exportación.
EXPORT_FORMATS = (
    ("json", "JSON", "application/json"),
    ("csv", "CSV", "text/csv"),
    (
        "xlsx",
        "Excel",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ),
)

st.set_page_config(
    page_title="Procesamiento documental",
    page_icon="📄",
    layout="wide",
)

st.markdown(
    """
    <style>
    .stApp { background-color: #0e1117; }
    [data-testid="stSidebar"] { background-color: #161b22; }
    .block-container { padding-top: 2rem; }
    div[data-testid="stMetric"] {
        background: #1c232d;
        border: 1px solid #303a46;
        border-radius: 12px;
        padding: 14px 16px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_resource
def _model_client() -> ModelClient:
    return ModelClient.from_env()


@st.cache_resource
def _start_ocr_warm_up() -> threading.Thread:
    """Carga el motor OCR en segundo plano, una vez por proceso, sin bloquear la
    página: así el primer documento no espera a que se cargue."""
    thread = threading.Thread(target=warm_up_ocr, name="ocr-warm-up", daemon=True)
    thread.start()
    return thread


@st.cache_data
def _dataset_documents() -> dict[str, list[str]]:
    """Rutas de las imágenes del dataset local, agrupadas por tipo documental."""
    documents: dict[str, list[str]] = {
        document_type: [] for document_type in DOCUMENT_TYPE_LABELS
    }
    for document in load_dataset():
        documents[document.document_type].append(str(document.image_path.resolve()))
    return documents


def _pages_for_document(document_key: str, content: bytes) -> list[bytes]:
    """Renderiza y conserva las páginas solo en la sesión del documento."""
    pages_by_document = st.session_state.setdefault("document_pages", {})
    if document_key not in pages_by_document:
        pages_by_document[document_key] = render_document_pages(content)
    return pages_by_document[document_key]


def _format_document_type(document_type: object) -> str:
    if document_type in DOCUMENT_TYPE_LABELS:
        return DOCUMENT_TYPE_LABELS[document_type]
    if isinstance(document_type, str):
        try:
            return ProfileStore().get(document_type).name
        except ProfileError:
            pass
    return "Sin clasificar"


def _review(document_key: str, result: dict) -> dict:
    """Estado de la revisión humana de un documento, guardado en la sesión.

    `entities` es el JSON con las correcciones hechas hasta ahora, `tables` son
    las tablas de las que parten los editores y `validated` dice si una persona
    ha marcado el resultado como revisado.
    """
    reviews = st.session_state.setdefault("document_reviews", {})
    review = reviews.get(document_key)
    if review is None:
        # Cada revisión estrena editores: si se reutilizaran los de un procesado
        # anterior, sus ediciones se aplicarían sobre el resultado nuevo.
        review_id = st.session_state.get("review_count", 0) + 1
        st.session_state["review_count"] = review_id
        review = reviews[document_key] = {
            "id": review_id,
            "entities": result["entities"],
            "additional_fields": dict(result.get("additional_fields") or {}),
            # Sube al añadir un campo: el editor se rehace con el nuevo valor.
            "additional_version": 0,
            "validated": False,
        }
    return review


def _set_validated(document_key: str, validated: bool) -> None:
    review = st.session_state["document_reviews"][document_key]
    review["validated"] = validated
    if validated:
        # La copia validada es la que usa la consulta al documento, hasta que se
        # valide otra: las ediciones posteriores no la cambian.
        review["validated_entities"] = review["entities"]
        review["validated_additional_fields"] = dict(
            review.get("additional_fields", {})
        )


def _additional_rows(fields: dict[str, str]) -> pd.DataFrame:
    """Los campos adicionales como filas editables."""
    return pd.DataFrame(
        [{"Campo": name, "Valor": value} for name, value in fields.items()],
        columns=["Campo", "Valor"],
    )


def _cell_text(value: object) -> str:
    if value is None or pd.isna(value):
        return ""
    return str(value).strip()


def _additional_fields_from_table(
    table: pd.DataFrame,
) -> tuple[dict[str, str], list[str]]:
    """Campos adicionales de la tabla y los errores que impiden validarlos."""
    fields: dict[str, str] = {}
    errors: list[str] = []
    for _, row in table.iterrows():
        name = _cell_text(row["Campo"])
        value = _cell_text(row["Valor"])
        if not name and not value:
            continue
        if not name:
            errors.append("Hay un valor sin nombre de campo.")
        elif not value:
            errors.append(f"El campo «{name}» no tiene valor.")
        elif name.casefold() in {known.casefold() for known in fields}:
            errors.append(f"El campo «{name}» aparece dos veces.")
        else:
            fields[name] = value
    return fields, errors


def _show_export_notice(review: dict) -> None:
    """Dice qué versión se exporta: siempre la última que validó una persona."""
    if review.get("validated_entities") is None:
        st.caption("Marca el resultado como validado para poder exportarlo.")
    elif not review["validated"]:
        st.caption(
            "Se exporta la última versión validada. Hay cambios posteriores "
            "sin validar."
        )


def _show_additional_fields_editor(
    document_key: str, review: dict, editor_key: str, result: dict
) -> list[str]:
    """Tabla editable de campos adicionales; devuelve lo que impide validarla.

    La usan la revisión médica y la de perfiles genéricos. Las ediciones válidas
    pasan a `review["additional_fields"]`; cualquier cambio deja el resultado
    como no validado.
    """
    review.setdefault("additional_fields", dict(result.get("additional_fields") or {}))
    additional_key = f"{editor_key}:additional:{review.get('additional_version', 0)}"
    if additional_key not in st.session_state:
        review["additional_table"] = _additional_rows(review["additional_fields"])
    st.markdown("##### Campos adicionales")
    additional_table = st.data_editor(
        review["additional_table"],
        key=additional_key,
        hide_index=True,
        width="stretch",
        num_rows="dynamic",
        on_change=_set_validated,
        args=(document_key, False),
    )
    additional_fields, additional_errors = _additional_fields_from_table(
        additional_table
    )
    if not additional_errors:
        review["additional_fields"] = additional_fields
    return additional_errors


def _show_review(document_key: str, document_name: str, result: dict) -> None:
    """Tablas editables, su validación, la marca de revisión y la exportación."""
    review = _review(document_key, result)
    document_type = result["document_type"]
    editor_key = f"editor:{review['id']}"
    if f"{editor_key}:{TABLE_FIELDS}" not in st.session_state:
        # Los editores son nuevos: es la primera vez que se muestran, o Streamlit
        # ha descartado sus ediciones porque se ha estado viendo otro documento.
        # Parten del JSON ya corregido, para no perder lo editado.
        review["tables"] = entities_to_tables(document_type, review["entities"])

    validation_area = st.container()
    edited = {}
    for name, table in review["tables"].items():
        st.markdown(f"##### {TABLE_TITLES[name]}")
        is_fields_table = name == TABLE_FIELDS
        edited[name] = st.data_editor(
            table,
            key=f"{editor_key}:{name}",
            hide_index=True,
            width="stretch",
            num_rows="fixed" if is_fields_table else "dynamic",
            disabled=["campo"] if is_fields_table else False,
            on_change=_set_validated,
            args=(document_key, False),
        )

    additional_errors = _show_additional_fields_editor(
        document_key, review, editor_key, result
    )

    validation = validate_tables(document_type, edited)
    review["entities"] = validation.data
    is_valid = validation.is_valid and not additional_errors
    with validation_area:
        if validation.is_valid:
            st.success("El JSON cumple el esquema.")
        else:
            errors = "\n".join(f"- {error}" for error in validation.errors)
            st.warning(f"El JSON no cumple el esquema:\n{errors}")
        missing_fields = ", ".join(f"`{field}`" for field in validation.missing_fields)
        st.markdown(f"**Campos ausentes:** {missing_fields or 'ninguno'}")
        for error in additional_errors:
            st.warning(error)

    button_column, review_column = st.columns([1, 2], vertical_alignment="center")
    button_column.button(
        "Marcar como validado",
        disabled=not is_valid,
        on_click=_set_validated,
        args=(document_key, True),
    )
    if review["validated"]:
        review_column.success("Validado por una persona.")
    elif is_valid:
        review_column.caption("Pendiente de validación humana.")
    else:
        review_column.caption("Corrige los errores para poder validarlo.")

    st.markdown("##### Exportar")
    # Solo se exporta lo que una persona ha validado, no lo que haya en pantalla.
    _show_export_notice(review)
    files = {}
    exported_entities = review.get("validated_entities")
    if exported_entities is not None:
        additional = review.get("validated_additional_fields", {})
        files = {
            "json": to_json_bytes(
                document_name, document_type, exported_entities, True, additional
            ),
            "csv": to_csv_bytes(exported_entities, additional),
            "xlsx": to_excel_bytes(document_type, exported_entities, additional),
        }
    export_columns = st.columns(len(EXPORT_FORMATS))
    for column, (extension, label, mime) in zip(
        export_columns, EXPORT_FORMATS, strict=True
    ):
        column.download_button(
            f"Descargar {label}",
            files.get(extension, b""),
            file_name=export_file_name(document_name, extension),
            mime=mime,
            disabled=extension not in files,
            width="stretch",
        )

    with st.expander("JSON editado"):
        st.json(validation.data)


def _show_profile_review(document_key: str, document_name: str, result: dict) -> None:
    """Tablas editables de un perfil genérico, su validación y la exportación."""
    profile = ProfileStore().get(result["profile_id"])
    review = _review(document_key, result)
    editor_key = f"profile-tables:{review['id']}"
    tables = review.get("tables")
    if not tables or not any(
        f"{editor_key}:{name}" in st.session_state for name in tables
    ):
        # Los editores son nuevos: es la primera vez que se muestran, o Streamlit
        # ha descartado sus ediciones porque se ha estado viendo otro documento.
        # Parten del JSON ya corregido, para no perder lo editado.
        review["tables"] = profile_to_tables(profile, review["entities"])

    validation_area = st.container()
    edited = {}
    for name, table in review["tables"].items():
        is_fields_table = name == TABLE_FIELDS
        if not is_fields_table or len(table):
            st.markdown(f"##### {table_title(name)}")
        edited[name] = st.data_editor(
            table,
            key=f"{editor_key}:{name}",
            hide_index=True,
            width="stretch",
            num_rows="fixed" if is_fields_table else "dynamic",
            disabled=["campo"] if is_fields_table else False,
            on_change=_set_validated,
            args=(document_key, False),
        )
    validation = validate_profile_tables(profile, edited)
    review["entities"] = validation.data
    with validation_area:
        if validation.is_valid:
            st.success("El JSON cumple el perfil.")
        else:
            st.warning(
                "El JSON no cumple el perfil:\n"
                + "\n".join(f"- {error}" for error in validation.errors)
            )
        missing_fields = ", ".join(f"`{field}`" for field in validation.missing_fields)
        st.markdown(f"**Campos ausentes:** {missing_fields or 'ninguno'}")

    additional_errors = _show_additional_fields_editor(
        document_key, review, editor_key, result
    )
    for error in additional_errors:
        st.warning(error)
    is_valid = validation is not None and validation.is_valid and not additional_errors

    button_column, review_column = st.columns([1, 2], vertical_alignment="center")
    button_column.button(
        "Marcar como validado",
        disabled=not is_valid,
        on_click=_set_validated,
        args=(document_key, True),
        key=f"profile-validate:{review['id']}",
    )
    if review["validated"]:
        review_column.success("Validado por una persona.")
    elif is_valid:
        review_column.caption("Pendiente de validación humana.")
    else:
        review_column.caption("Corrige los errores para poder validarlo.")

    # Solo se exporta lo que una persona ha validado, no lo que haya en pantalla.
    _show_export_notice(review)
    files = {}
    exported_entities = review.get("validated_entities")
    if exported_entities is not None:
        additional = review.get("validated_additional_fields", {})
        files = {
            "json": to_json_bytes(
                document_name, profile.id, exported_entities, True, additional
            ),
            "csv": to_csv_bytes(exported_entities, additional),
        }
    export_columns = st.columns(2)
    for column, (extension, label, mime) in zip(
        export_columns,
        (EXPORT_FORMATS[0], EXPORT_FORMATS[1]),
        strict=True,
    ):
        column.download_button(
            f"Descargar {label}",
            files.get(extension, b""),
            file_name=export_file_name(document_name, extension),
            mime=mime,
            disabled=extension not in files,
            width="stretch",
            key=f"profile-export:{review['id']}:{extension}",
        )


def _show_profile_editor(
    profile: DocumentProfile, *, draft: bool = False, document_key: str | None = None
) -> None:
    """Editor explícito de campos del perfil; persiste solo al enviar el formulario."""
    draft_key = document_key if draft else "saved"
    form_key = f"profile-form:{profile.id}:{draft_key}"
    with st.form(form_key):
        profile_id = st.text_input(
            "Id del perfil", value=profile.id, disabled=not draft
        )
        name = st.text_input("Nombre del perfil", value=profile.name)
        description = st.text_area("Descripción del perfil", value=profile.description)
        field_rows = pd.DataFrame(
            [
                {
                    "path": field.path,
                    "type": field.type,
                    "required": field.required,
                    "description": field.description,
                }
                for field in profile.fields
            ],
            columns=["path", "type", "required", "description"],
        )
        edited_fields = st.data_editor(
            field_rows,
            num_rows="dynamic",
            hide_index=True,
            width="stretch",
            key=f"{form_key}:fields",
            column_config={
                "type": st.column_config.SelectboxColumn(
                    "type",
                    options=["string", "number", "integer", "boolean", "date"],
                    required=True,
                ),
                "required": st.column_config.CheckboxColumn("required"),
            },
        )
        saved = st.form_submit_button("Guardar perfil")
    if not saved:
        return

    fields = []
    for row in edited_fields.to_dict("records"):
        path = row.get("path")
        field_type = row.get("type")
        field_description = row.get("description", "")
        required = row.get("required", False)
        if _is_blank(path) and _is_blank(field_description) and _is_blank(required):
            continue
        fields.append(
            {
                "path": "" if _is_blank(path) else str(path).strip(),
                "type": field_type,
                "required": False if _is_blank(required) else bool(required),
                "description": (
                    "" if _is_blank(field_description) else str(field_description)
                ),
            }
        )
    try:
        updated_profile = DocumentProfile.from_dict(
            {
                "id": profile_id.strip(),
                "name": name,
                "description": description,
                "fields": fields,
            }
        )
        ProfileStore().save(updated_profile)
    except ProfileError as error:
        st.error(f"No se pudo guardar el perfil: {error}")
        return

    if draft:
        st.session_state["profile_to_select"] = updated_profile.id
        st.session_state.setdefault("profile_drafts", {}).pop(document_key, None)
    st.success(f"Perfil «{updated_profile.name}» guardado.")
    st.rerun()


def _show_profile_setup(
    document_key: str,
    image_bytes: bytes,
    profile_choice: str | None,
    selected_profile: DocumentProfile | None,
    client: ModelClient | None,
) -> None:
    """Permite proponer, editar y guardar perfiles antes de extraer datos."""
    drafts = st.session_state.setdefault("profile_drafts", {})
    notice = st.session_state.get("profile_notices", {}).pop(document_key, None)
    if notice:
        st.info(notice)
    if profile_choice == "__create_profile__":
        draft_data = drafts.get(document_key)
        if draft_data is not None:
            draft = DocumentProfile.from_dict(draft_data)
        else:
            draft = None
        if st.button(
            "Proponer campos a partir del OCR",
            disabled=client is None or not is_supported_document(image_bytes),
            key=f"profile-propose:{document_key}",
        ):
            try:
                with st.spinner("Leyendo el documento y proponiendo campos..."):
                    pages = _pages_for_document(document_key, image_bytes)
                    blocks = recognize_pages(pages)
                    if not blocks:
                        raise ErrorProcesamiento(
                            "OCR", "No se detectó texto legible en el documento."
                        )
                    draft = proponer_perfil(client, blocks)
            except (ErrorOCR, ErrorProcesamiento, ValueError) as error:
                st.error(str(error))
            else:
                drafts[document_key] = draft.to_dict()
                st.session_state.setdefault("document_ocr", {})[document_key] = {
                    "pages": pages,
                    "lines": blocks,
                    "error": None,
                }
                st.rerun()
        if draft is not None:
            st.markdown("#### Revisa los campos propuestos")
            _show_profile_editor(draft, draft=True, document_key=document_key)
        return

    if selected_profile is not None:
        with st.expander("Editar campos de este perfil"):
            _show_profile_editor(selected_profile)


def _format_seconds(seconds: object) -> str:
    return f"{seconds:.2f} s" if isinstance(seconds, (int, float)) else "—"


def _is_blank(value: object) -> bool:
    return (
        value is None
        or value is pd.NA
        or (isinstance(value, float) and pd.isna(value))
        or (isinstance(value, str) and not value.strip())
    )


def _show_error(message: UserMessage, technical_detail: str) -> None:
    """Aviso de un fallo en castellano, con el texto técnico plegado aparte."""
    st.warning(f"{message.problem}\n\n**Qué hacer:** {message.action}", icon="⚠️")
    with st.expander("Detalle técnico del error"):
        st.code(technical_detail, language=None, wrap_lines=True)


def _show_result(document_key: str, document_name: str, result: dict) -> None:
    """Muestra el resultado de un documento: tipo, revisión de tablas y llamadas."""
    if result.get("error"):
        message = result.get("error_message") or model_error_message(
            result.get("error_stage")
        )
        _show_error(message, result["error"])

    document_type = result.get("document_type")
    st.markdown(f"**Tipo de documento:** {_format_document_type(document_type)}")

    validation = result.get("validation")
    if isinstance(result.get("entities"), dict):
        if result.get("profile_id"):
            _show_profile_review(document_key, document_name, result)
        else:
            _show_review(document_key, document_name, result)
    elif validation is not None:
        errors = "\n".join(f"- {error}" for error in validation.errors)
        st.warning(f"El JSON extraído no cumple el esquema:\n{errors}")

    calls = [
        {
            "Llamada": label.capitalize(),
            "Latencia (s)": round(response.latency_s, 2),
            "Tokens de entrada": response.input_tokens,
            "Tokens de salida": response.output_tokens,
            "Intentos": response.attempts,
        }
        for label, response in (
            (STAGE_LABELS[STAGE_CLASSIFICATION], result.get("classification")),
            (STAGE_LABELS[STAGE_EXTRACTION], result.get("extraction")),
        )
        if response is not None
    ]
    if calls:
        st.markdown("##### Llamadas al modelo")
        st.dataframe(pd.DataFrame(calls), hide_index=True, width="stretch")

    extraction = result.get("extraction")
    if extraction is not None:
        with st.expander("JSON en bruto del modelo"):
            st.code(extraction.content, language="json")


def _ratio(numerator: int, denominator: int) -> str:
    if not denominator:
        return "—"
    return f"{numerator}/{denominator} ({numerator / denominator:.1%})"


def _show_aggregated_evaluation() -> None:
    """Muestra el agregado de los lotes de `resultados/`, sin llamar a Groq."""
    st.markdown("#### Evaluación agregada")
    try:
        report = load_aggregate(AGGREGATE_PATH)
    except ValueError as error:
        st.error(str(error))
        return
    if report is None:
        st.info(
            "Todavía no hay ninguna evaluación agregada. Cada integrante evalúa su "
            f"lote con `{EVALUATION_COMMAND}` y después se juntan con "
            f"`{AGGREGATION_COMMAND}`."
        )
        return

    summary = summarize_metrics(report.rows)
    model_test = summarize_model_test([model_test_view(row) for row in report.rows])
    st.caption(
        f"`{report.path.name}` · {summary.documents} documentos · "
        f"{len(report.batches)} lotes · {len(report.members)} integrantes · "
        f"{', '.join(report.models)} · PROMPT_VERSION "
        f"{', '.join(report.prompt_versions)}"
    )
    columns = st.columns(3)
    columns[0].metric(
        "Acierto de clasificación",
        _ratio(summary.correct_classifications, summary.classified),
    )
    columns[1].metric(
        "Campos correctos", _ratio(summary.correct_fields, summary.total_fields)
    )
    columns[2].metric(
        "Documentos completos",
        _ratio(summary.complete_documents, summary.extracted),
    )
    columns = st.columns(4)
    columns[0].metric("JSON inválidos", summary.invalid_json)
    columns[1].metric("Fallos de API", summary.api_failures)
    columns[2].metric(
        "Tiempo medio",
        f"{summary.mean_seconds:.2f} s" if summary.mean_seconds is not None else "—",
    )
    columns[3].metric(
        "Latencia p95",
        (
            f"{model_test.p95_latency_s:.2f} s"
            if model_test.p95_latency_s is not None
            else "—"
        ),
    )
    if summary.failures_by_kind:
        failures = ", ".join(
            f"{kind}: {count}"
            for kind, count in sorted(summary.failures_by_kind.items())
        )
        st.caption(f"Fallos por tipo: {failures}")
    else:
        st.caption("Fallos por tipo: ninguno")
    st.dataframe(pd.DataFrame(report.rows), hide_index=True, width="stretch")


def _evidence_table(evidence: list[dict[str, object]]) -> pd.DataFrame:
    """Tabla de los campos que respaldan una respuesta, sin los cambios."""
    sources = {"entities": "Extraído", "additional_fields": "Campo adicional"}
    rows = []
    for item in evidence:
        value = item.get("value")
        rows.append(
            {
                "Origen": sources.get(str(item.get("source")), item.get("source")),
                "Campo": item.get("field"),
                "Valor": (
                    value
                    if isinstance(value, str)
                    else json.dumps(value, ensure_ascii=False)
                ),
            }
        )
    return pd.DataFrame(rows, columns=["Origen", "Campo", "Valor"])


def _evidence_with_blocks(
    evidence: list[dict[str, object]], ocr_evidence: object
) -> list[dict[str, object]]:
    """Añade a cada evidencia los bloques OCR citados por la extracción."""
    result = []
    for item in evidence:
        image_item = dict(item)
        if isinstance(ocr_evidence, dict):
            field = item["field"]
            blocks = [
                block_id
                for field_path, field_blocks in ocr_evidence.items()
                if field_path == field
                or field_path.startswith(f"{field}.")
                or field_path.startswith(f"{field}[")
                for block_id in field_blocks
            ]
            if blocks:
                image_item["block_ids"] = blocks
        result.append(image_item)
    return result


def _show_evidence_image(
    image_bytes: bytes,
    evidence: list[dict[str, object]],
    ocr_result: dict[str, object] | None,
) -> None:
    """Muestra la imagen y resalta las regiones OCR asociadas a la respuesta."""
    pages = (
        ocr_result.get("pages", [image_bytes])
        if isinstance(ocr_result, dict)
        else [image_bytes]
    )
    if not isinstance(pages, list) or not pages:
        pages = [image_bytes]
    if not isinstance(ocr_result, dict):
        for page_number, page in enumerate(pages, start=1):
            st.image(
                page,
                caption=f"Página {page_number}" if len(pages) > 1 else "Documento",
                width="stretch",
            )
        st.caption("No hay resultados OCR disponibles para este documento.")
        return
    if ocr_result.get("error"):
        # El aviso con el detalle técnico ya está en la pestaña «Documento».
        for page_number, page in enumerate(pages, start=1):
            st.image(
                page,
                caption=f"Página {page_number}" if len(pages) > 1 else "Documento",
                width="stretch",
            )
        st.caption(OCR_UNAVAILABLE_NOTE)
        return

    lines = ocr_result.get("lines", [])
    for page_number, page in enumerate(pages, start=1):
        page_lines = [line for line in lines if line.get("page", 1) == page_number]
        page_boxes = set()
        for item in evidence:
            boxes, _ = locate_evidence([item], page_lines)
            page_boxes.update(boxes)
        if page_boxes:
            try:
                display_page = draw_evidence_boxes(page, sorted(page_boxes))
            except ErrorOCR as error:
                display_page = page
                st.caption(OCR_DRAW_ERROR_NOTE)
                with st.expander("Detalle técnico del error"):
                    st.code(str(error), language=None, wrap_lines=True)
        else:
            display_page = page
        st.image(
            display_page,
            caption=(
                f"Página {page_number} · evidencia resaltada"
                if page_boxes
                else f"Página {page_number}"
                if len(pages) > 1
                else "Documento"
            ),
            width="stretch",
        )
    _, unresolved = locate_evidence(evidence, lines)
    if unresolved:
        fields = ", ".join(f"`{field}`" for field in unresolved)
        st.caption(f"No se pudo localizar con fiabilidad en la imagen: {fields}.")


@st.dialog("Referencias de la respuesta", width="large")
def _show_references_dialog(
    evidence: list[dict[str, object]],
    image_bytes: bytes | None,
    ocr_evidence: object,
    ocr_result: dict[str, object] | None,
) -> None:
    """La tabla de referencias y la imagen con sus cajas, en una ventana grande."""
    st.caption("Campos que respaldan la respuesta")
    st.dataframe(_evidence_table(evidence), hide_index=True, width="stretch")
    if image_bytes is not None:
        _show_evidence_image(
            image_bytes, _evidence_with_blocks(evidence, ocr_evidence), ocr_result
        )


def _ocr_lines_table(lines: list[dict[str, object]]) -> pd.DataFrame:
    """Las líneas del OCR con su texto, su confianza y las coordenadas de su caja."""
    return pd.DataFrame(
        [
            {
                "N.º": number,
                "Página": line.get("page", 1),
                "Texto": line["text"],
                "Confianza": line["confidence"],
                "Izquierda": line["box"][0],
                "Arriba": line["box"][1],
                "Derecha": line["box"][2],
                "Abajo": line["box"][3],
                "Bloque": line.get("block_id", ""),
            }
            for number, line in enumerate(lines, start=1)
        ]
    )


def _show_ocr_boxes(pages: list[bytes], lines: list[dict[str, object]]) -> None:
    """Cada página con todas las cajas del OCR, numeradas como en la tabla."""
    for page_number, page in enumerate(pages, start=1):
        boxes = [
            (number, line["box"])
            for number, line in enumerate(lines, start=1)
            if line.get("page", 1) == page_number
        ]
        try:
            image = draw_numbered_boxes(page, boxes)
        except ErrorOCR as error:
            image = page
            st.caption(OCR_DRAW_ERROR_NOTE)
            with st.expander("Detalle técnico del error"):
                st.code(str(error), language=None, wrap_lines=True)
        st.image(
            image,
            caption=f"Página {page_number}" if len(pages) > 1 else None,
            width="stretch",
        )


def _show_ocr_table(lines: list[dict[str, object]], height: int | None = None) -> None:
    st.dataframe(
        _ocr_lines_table(lines),
        hide_index=True,
        width="stretch",
        height=height if height is not None else "auto",
        column_config={"Confianza": st.column_config.NumberColumn(format="%.2f")},
    )


@st.dialog("Texto y cajas del OCR", width="large")
def _show_ocr_dialog(pages: list[bytes], lines: list[dict[str, object]]) -> None:
    """La imagen con todas las cajas del OCR y su tabla de coordenadas, en grande."""
    _show_ocr_boxes(pages, lines)
    st.caption("Líneas reconocidas, con las coordenadas de su caja en píxeles")
    _show_ocr_table(lines)


def _show_ocr_overview(document_key: str, fallback_pages: list[bytes]) -> None:
    """Interruptor para ver lo que reconoce el OCR: cajas, texto y coordenadas."""
    ocr_result = st.session_state.get("document_ocr", {}).get(document_key)
    has_ocr = isinstance(ocr_result, dict)
    shown = st.toggle(
        "Ver texto y cajas del OCR",
        key=f"ocr-view:{document_key}",
        disabled=not has_ocr,
        help="El OCR se ejecuta al procesar el documento.",
    )
    if not has_ocr or not shown:
        return
    if ocr_result.get("error"):
        st.caption(OCR_UNAVAILABLE_NOTE)
        return
    lines = ocr_result.get("lines", [])
    if not lines:
        st.caption("El OCR no ha encontrado texto en el documento.")
        return
    pages = ocr_result.get("pages") or fallback_pages
    _show_ocr_boxes(pages, lines)
    st.caption(f"{len(lines)} líneas reconocidas")
    _show_ocr_table(lines, height=240)
    if st.button(
        "Ampliar",
        icon=":material/open_in_full:",
        key=f"ocr-expand:{document_key}",
    ):
        _show_ocr_dialog(pages, lines)


_LOCATION_COLUMNS = ["Campo", "Valor", "Ubicación", "Página"] + [
    "Izquierda",
    "Arriba",
    "Derecha",
    "Abajo",
]


def _locations_table(
    evidence: list[dict[str, object]], ocr_result: dict[str, object] | None
) -> pd.DataFrame:
    """Dónde está en la imagen el valor de cada campo, con las coordenadas del OCR.

    Una fila por caja encontrada; un valor que se encuentra en varios sitios tiene
    varias filas, y uno que no se localiza con fiabilidad, una fila sin coordenadas.
    """
    usable = isinstance(ocr_result, dict) and not ocr_result.get("error")
    lines = ocr_result.get("lines", []) if usable else []
    pages = sorted({line.get("page", 1) for line in lines}) or [1]
    rows = []
    for item in evidence:
        found = False
        for page in pages:
            page_lines = [line for line in lines if line.get("page", 1) == page]
            boxes, _ = locate_evidence([item], page_lines)
            for left, top, right, bottom in boxes:
                found = True
                rows.append(
                    {
                        "Campo": item["field"],
                        "Valor": item["value"],
                        "Ubicación": "Localizado",
                        "Página": page,
                        "Izquierda": left,
                        "Arriba": top,
                        "Derecha": right,
                        "Abajo": bottom,
                    }
                )
        if not found:
            rows.append(
                {
                    "Campo": item["field"],
                    "Valor": item["value"],
                    "Ubicación": "No localizado" if usable else "Sin OCR",
                }
            )
    table = pd.DataFrame(rows, columns=_LOCATION_COLUMNS)
    for column in _LOCATION_COLUMNS[3:]:
        table[column] = table[column].astype("Int64")
    return table


def _show_locations(
    evidence: list[dict[str, object]],
    image_bytes: bytes | None,
    ocr_result: dict[str, object] | None,
) -> None:
    """La tabla de coordenadas y la imagen con las cajas de esos valores."""
    st.caption("Dónde está cada valor en la imagen")
    st.dataframe(
        _locations_table(evidence, ocr_result), hide_index=True, width="stretch"
    )
    if image_bytes is not None:
        _show_evidence_image(image_bytes, evidence, ocr_result)


@st.dialog("Ubicación de los campos adicionales", width="large")
def _show_locations_dialog(
    evidence: list[dict[str, object]],
    image_bytes: bytes | None,
    ocr_result: dict[str, object] | None,
) -> None:
    _show_locations(evidence, image_bytes, ocr_result)


def _report_row(
    name: str, origin: str, expected_type: str | None, result: object
) -> dict[str, object]:
    """Fila del reporte de un documento, esté procesado o no."""
    if not isinstance(result, dict):
        state, outcome = "Pendiente", "Pendiente"
    elif result.get("error_stage") == STAGE_CLASSIFICATION:
        state, outcome = "Error", "Sin clasificar"
    elif expected_type is None:
        state, outcome = "Procesado", "Sin referencia"
    else:
        correct = result.get("document_type") == expected_type
        state, outcome = "Procesado", "Correcta" if correct else "Incorrecta"
    processed = isinstance(result, dict)
    return {
        "Documento": name,
        "Origen": origin,
        "Tipo esperado": (
            _format_document_type(expected_type) if expected_type else "No disponible"
        ),
        "Clasificación": _format_document_type(
            result.get("document_type") if processed else None
        ),
        "Estado": state,
        "Resultado": outcome,
        "Latencia (s)": result.get("processing_seconds") if processed else None,
        "Tiempo total (s)": result.get("total_seconds") if processed else None,
    }


# Con `DEMO_ERRORES=1` y `?fallo=<escenario>` en la URL, un cliente simulado
# sustituye a Groq y provoca ese fallo (ver `demo_errores.py`).
demo = demo_mode(os.getenv(DEMO_ENV_VAR), st.query_params.get(QUERY_PARAM))
client = None
startup_error = None
recognize = recognize_image
if demo is not None and demo.scenario is not None:
    startup_error = configuration_error(demo.scenario)
    if startup_error is None:
        client = SimulatedClient(demo.scenario)
        recognize = client.recognize_image
else:
    _start_ocr_warm_up()
    try:
        client = _model_client()
    except RuntimeError as error:
        startup_error = str(error)

dataset_documents: dict[str, list[str]] = {}
dataset_error = None
try:
    dataset_documents = _dataset_documents()
except (OSError, ValueError, KeyError) as error:
    dataset_error = str(error)

st.title("Procesamiento documental")
st.caption("Perfiles editables, extracción OCR y consulta de documentos.")
if demo is not None:
    st.caption(demo.note)
if startup_error:
    st.error(
        f"{startup_error} Añádela al fichero `.env` de la raíz del proyecto "
        "para poder procesar documentos."
    )

with st.sidebar:
    st.header("Documentos")
    source = st.radio(
        "Origen",
        ("Dataset local", "Subir documentos"),
        horizontal=True,
    )

    document_key = None
    document_name = None
    image_bytes = None
    profile_choice = None
    selected_profile = None

    if source == "Dataset local":
        if dataset_error:
            st.warning(
                f"No se ha podido cargar el dataset local: {dataset_error} "
                "Puedes subir documentos propios."
            )
        else:
            image_options = [
                path for paths in dataset_documents.values() for path in paths
            ]
            selected_path = Path(
                st.selectbox(
                    "Selecciona una imagen",
                    image_options,
                    format_func=lambda path: Path(path).name,
                )
            )
            document_key = str(selected_path)
            document_name = selected_path.name
            image_bytes = selected_path.read_bytes()
    else:
        uploaded_documents = st.file_uploader(
            "Selecciona uno o varios documentos (imagen o PDF)",
            type=["jpg", "jpeg", "png", "pdf"],
            accept_multiple_files=True,
        )
        if uploaded_documents:
            selected_index = st.selectbox(
                "Documento activo",
                range(len(uploaded_documents)),
                format_func=lambda index: uploaded_documents[index].name,
            )
            selected_upload = uploaded_documents[selected_index]
            document_name = selected_upload.name
            image_bytes = selected_upload.getvalue()
            image_hash = hashlib.sha256(image_bytes).hexdigest()
            document_key = f"upload:{image_hash}:{document_name}"
            try:
                available_profiles = ProfileStore().list_profiles()
            except ProfileError as error:
                st.error(f"No se pudieron cargar los perfiles: {error}")
                available_profiles = []
            profile_ids = [profile.id for profile in available_profiles]
            profile_options = [AUTO_PROFILE, "__create_profile__", *profile_ids]
            if "profile_to_select" in st.session_state:
                st.session_state["profile_choice"] = st.session_state.pop(
                    "profile_to_select"
                )
            if st.session_state.get("profile_choice") not in profile_options:
                st.session_state["profile_choice"] = AUTO_PROFILE
            profile_choice = st.selectbox(
                "Perfil documental",
                profile_options,
                key="profile_choice",
                format_func=lambda profile_id: (
                    "Detectar automáticamente"
                    if profile_id == AUTO_PROFILE
                    else "Proponer un perfil nuevo con OCR"
                    if profile_id == "__create_profile__"
                    else next(
                        profile.name
                        for profile in available_profiles
                        if profile.id == profile_id
                    )
                ),
                help=(
                    "«Detectar automáticamente» elige entre tus perfiles guardados "
                    "el que encaja con el documento al procesarlo."
                ),
            )
            if profile_choice not in (AUTO_PROFILE, "__create_profile__"):
                selected_profile = ProfileStore().get(profile_choice)

    st.divider()
    st.subheader("Métricas")
    st.caption(f"Modelo: `{os.getenv('GROQ_MODEL') or 'sin configurar'}`")
    current_result = (
        st.session_state.get("document_results", {}).get(document_key)
        if document_key
        else None
    )
    if isinstance(current_result, dict):
        st.metric(
            "Clasificación",
            _format_document_type(current_result.get("document_type")),
        )
        if current_result.get("profile_detected"):
            detected_name = current_result.get("profile_name")
            st.caption(f"Perfil detectado automáticamente: {detected_name}")
        latency = current_result.get("processing_seconds")
        st.metric(
            "Latencia del modelo",
            _format_seconds(latency),
            help=LATENCY_HELP,
        )
        st.metric(
            "Tiempo total",
            _format_seconds(current_result.get("total_seconds")),
            help=TOTAL_TIME_HELP,
        )
    else:
        st.metric("Clasificación", "Pendiente")
        st.metric("Latencia del modelo", "—", help=LATENCY_HELP)
        st.metric("Tiempo total", "—", help=TOTAL_TIME_HELP)
        st.caption("Las métricas aparecerán al procesar el documento.")

    if document_name:
        st.caption(f"Documento activo: **{document_name}**")

document_tab, chat_tab, report_tab = st.tabs(
    ["Documento", "Consulta al documento", "Reporte de métricas"]
)

with document_tab:
    if image_bytes is None:
        st.info("Selecciona un documento en el panel lateral para empezar.")
    else:
        st.subheader(document_name or "Documento")
        is_dataset_document = source == "Dataset local"
        document_is_supported = (
            is_jpeg(image_bytes)
            if is_dataset_document
            else is_supported_document(image_bytes)
        )
        try:
            preview_pages = (
                _pages_for_document(document_key, image_bytes)
                if document_is_supported
                else []
            )
            document_error = None
        except ValueError as error:
            preview_pages = []
            document_error = str(error)

        if not is_dataset_document and document_key is not None:
            _show_profile_setup(
                document_key,
                image_bytes,
                profile_choice,
                selected_profile,
                client,
            )

        image_column, extraction_column = st.columns(2, gap="large")
        with image_column:
            st.markdown("#### Documento")
            if document_error:
                st.error(document_error)
            elif document_is_supported:
                for page_number, page in enumerate(preview_pages, start=1):
                    st.image(
                        page,
                        caption=f"Página {page_number}"
                        if len(preview_pages) > 1
                        else None,
                        width="stretch",
                    )
                if document_key is not None:
                    _show_ocr_overview(document_key, preview_pages)
            else:
                st.error(
                    "El contenido no corresponde a una imagen JPEG/PNG o a un PDF."
                )

        with extraction_column:
            st.markdown("#### Datos extraídos")
            if isinstance(current_result, dict) and current_result.get(
                "profile_detected"
            ):
                detected_id = current_result["profile_id"]
                st.success(
                    f"Perfil detectado automáticamente: {detected_id}.",
                    icon=":material/auto_awesome:",
                )
            if isinstance(current_result, dict):
                _show_result(document_key, document_name, current_result)
            else:
                st.info("Los resultados se mostrarán al procesar el documento.")

        ocr_result = st.session_state.get("document_ocr", {}).get(document_key)
        if isinstance(ocr_result, dict) and ocr_result.get("error"):
            _show_error(OCR_ERROR_MESSAGE, ocr_result["error"])

        st.divider()
        process_column, status_column = st.columns([1, 3], vertical_alignment="center")
        with process_column:
            profile_ready = (
                is_dataset_document
                or selected_profile is not None
                or profile_choice == AUTO_PROFILE
            )
            process_clicked = st.button(
                "Procesar documento",
                type="primary",
                width="stretch",
                disabled=(
                    client is None
                    or not document_is_supported
                    or document_error is not None
                    or not profile_ready
                ),
            )
        with status_column:
            if process_clicked:
                processed_result = None
                # Tiempo total del botón: OCR, llamadas y esperas por la cuota.
                started_at = time.perf_counter()
                if is_dataset_document:
                    # El OCR local corre a la vez que las llamadas a Groq; si la
                    # extracción falla, su resultado se descarta.
                    ocr_pool = ThreadPoolExecutor(max_workers=1)
                    ocr_future = ocr_pool.submit(recognize, image_bytes)
                    ocr_pool.shutdown(wait=False)
                    try:
                        with st.spinner("Clasificando y extrayendo datos con Groq..."):
                            processed_result = procesar_documento(client, image_bytes)
                    except ErrorProcesamiento as error:
                        _show_error(error.message, str(error))
                    except Exception as error:
                        # Un fallo que no es del modelo no debe romper la página:
                        # se explica en castellano y el texto técnico queda plegado.
                        _show_error(
                            UNEXPECTED_ERROR_MESSAGE,
                            f"{type(error).__name__}: {error}",
                        )
                    else:
                        ocr_results = st.session_state.setdefault("document_ocr", {})
                        ocr_results.pop(document_key, None)
                        if isinstance(processed_result.get("entities"), dict):
                            try:
                                with st.spinner("Localizando texto en la imagen..."):
                                    lines = ocr_future.result()
                            except ErrorOCR as error:
                                ocr_results[document_key] = {
                                    "pages": [image_bytes],
                                    "lines": [],
                                    "error": str(error),
                                }
                            else:
                                ocr_results[document_key] = {
                                    "pages": [image_bytes],
                                    "lines": lines,
                                    "error": None,
                                }
                        processed_result = {
                            **processed_result,
                            "total_seconds": time.perf_counter() - started_at,
                        }
                else:
                    try:
                        with st.spinner("Aplicando OCR y extrayendo con el perfil..."):
                            lines = recognize_pages(preview_pages)
                            if not lines:
                                raise ErrorProcesamiento(
                                    "OCR",
                                    "No se detectó texto legible en el documento.",
                                )
                            active_profile = selected_profile
                            if profile_choice == AUTO_PROFILE:
                                active_profile = detectar_perfil(
                                    client, ProfileStore().list_profiles(), lines
                                )
                            extraction_result = (
                                extraer_con_perfil(client, active_profile, lines)
                                if active_profile is not None
                                else None
                            )
                    except (
                        ErrorOCR,
                        ErrorProcesamiento,
                        ProfileError,
                        ValueError,
                    ) as error:
                        st.error(str(error))
                        extraction_result = None
                    else:
                        if active_profile is None:
                            # Ningún perfil encaja: se pasa a proponer uno nuevo.
                            st.session_state.setdefault("profile_notices", {})[
                                document_key
                            ] = (
                                "Ningún perfil guardado encaja con este documento. "
                                "Propón uno nuevo a partir del OCR."
                            )
                            st.session_state["profile_to_select"] = "__create_profile__"
                            st.rerun()
                    if extraction_result is not None:
                        response = extraction_result["extraction"]
                        processed_result = {
                            "document_type": active_profile.id,
                            "profile_id": active_profile.id,
                            "profile_name": active_profile.name,
                            "profile_detected": profile_choice == AUTO_PROFILE,
                            "processing_seconds": response.latency_s,
                            "total_seconds": time.perf_counter() - started_at,
                            "entities": extraction_result["entities"],
                            "validation": extraction_result["validation"],
                            "classification": None,
                            "extraction": response,
                            "error": None,
                            "error_stage": None,
                            "additional_fields": {},
                            "ocr_evidence": extraction_result["ocr_evidence"],
                        }
                        st.session_state.setdefault("document_ocr", {})[
                            document_key
                        ] = {
                            "pages": preview_pages,
                            "lines": lines,
                            "error": None,
                        }
                if processed_result is not None or (
                    not is_dataset_document and extraction_result is not None
                ):
                    results = st.session_state.setdefault("document_results", {})
                    results[document_key] = processed_result
                    # Un resultado nuevo se revisa desde cero.
                    st.session_state.get("document_reviews", {}).pop(document_key, None)
                    st.rerun()
            else:
                if not is_dataset_document and not profile_ready:
                    st.caption("Selecciona o crea un perfil antes de extraer.")
                else:
                    st.caption("Pulsa el botón para extraer los datos.")

with chat_tab:
    st.subheader("Consulta al documento")
    has_processed_document = (
        document_key is not None
        and image_bytes is not None
        and isinstance(current_result, dict)
        and isinstance(current_result.get("entities"), dict)
    )
    if not has_processed_document:
        st.info("Procesa correctamente el documento para habilitar las consultas.")

    if has_processed_document:
        is_profile_document = bool(current_result.get("profile_id"))
        additional_fields = current_result.get("additional_fields", {})
        current_fields = (
            st.session_state.get("document_reviews", {})
            .get(document_key, {})
            .get("additional_fields", additional_fields)
        )
        if isinstance(current_fields, dict) and current_fields:
            st.markdown("#### Campos adicionales")
            st.caption("Se editan en la pestaña «Documento», con el resto del JSON.")
            table_column, locations_column = st.columns(
                [5, 1], vertical_alignment="top"
            )
            table_column.dataframe(
                pd.DataFrame(
                    [
                        {"Campo": field, "Valor": value}
                        for field, value in current_fields.items()
                    ]
                ),
                hide_index=True,
                width="stretch",
            )
            # La ubicación de cada valor queda plegada, a la derecha de la tabla.
            field_evidence = [
                {"source": "additional_fields", "field": field, "value": value}
                for field, value in current_fields.items()
            ]
            field_ocr = st.session_state.get("document_ocr", {}).get(document_key)
            with locations_column.popover(
                "Ubicación", icon=":material/location_on:", width="stretch"
            ):
                expand_locations = st.button(
                    "Ampliar",
                    icon=":material/open_in_full:",
                    key=f"expand-locations:{document_key}",
                    width="stretch",
                )
                _show_locations(field_evidence, image_bytes, field_ocr)
            if expand_locations:
                _show_locations_dialog(field_evidence, image_bytes, field_ocr)

        with st.form(key=f"additional_field_form_{document_key}"):
            field_name = st.text_input(
                "Solicitar un campo adicional",
                placeholder="Pregunta algo",
                disabled=not has_processed_document,
            )
            extract_field = st.form_submit_button(
                "Extraer campo de la imagen",
                disabled=not has_processed_document,
            )
        if extract_field:
            try:
                stored_review = st.session_state.get("document_reviews", {}).get(
                    document_key, {}
                )
                review_data = {
                    "model_client": client,
                    "entidades_validadas": stored_review.get("validated_entities"),
                    "campos_adicionales": stored_review.get("additional_fields"),
                }
                with st.spinner("Buscando el campo en el documento..."):
                    if is_profile_document:
                        # Un PDF o una imagen sin perfil médico: se busca en su OCR.
                        ocr_lines = (
                            st.session_state.get("document_ocr", {}).get(document_key)
                            or {}
                        ).get("lines")
                        extracted_field = extraer_campo_adicional_con_perfil(
                            ocr_lines or [], field_name, current_result, **review_data
                        )
                    else:
                        extracted_field = extraer_campo_adicional(
                            image_bytes, field_name, current_result, **review_data
                        )
            except ErrorProcesamiento as error:
                _show_error(error.message, str(error))
            except Exception as error:
                _show_error(
                    model_error_message(STAGE_ADDITIONAL_FIELD),
                    f"{type(error).__name__}: {error}",
                )
            else:
                stored_result = st.session_state["document_results"][document_key]
                stored_fields = stored_result.setdefault("additional_fields", {})
                stored_fields.update(extracted_field)
                review = _review(document_key, current_result)
                review.setdefault("additional_fields", {}).update(extracted_field)
                review["additional_version"] = review.get("additional_version", 0) + 1
                _set_validated(document_key, False)
                st.rerun()

    review = st.session_state.get("document_reviews", {}).get(document_key, {})
    validated_entities = review.get("validated_entities")
    if has_processed_document:
        if validated_entities is None:
            st.caption(
                "El chat responde con el JSON extraído por el modelo. Las "
                "correcciones contarán cuando marques el resultado como validado."
            )
        elif review["validated"]:
            st.caption("El chat responde con el JSON validado.")
        else:
            st.caption(
                "El chat responde con la última versión validada. Hay cambios "
                "posteriores sin validar."
            )

    chat_histories = st.session_state.setdefault("chat_histories", {})
    ocr_result = st.session_state.get("document_ocr", {}).get(document_key)
    history = (
        chat_histories.setdefault(document_key, []) if document_key is not None else []
    )
    for index, message in enumerate(history):
        with st.chat_message(message["role"]):
            evidence = message.get("evidence", [])
            if evidence:
                # La respuesta ocupa el ancho; las referencias quedan a la derecha,
                # plegadas, y solo se abren cuando la persona las necesita.
                answer_column, references_column = st.columns(
                    [5, 1], vertical_alignment="top"
                )
                answer_column.markdown(message["content"])
                references = references_column.popover(
                    "Referencias", icon=":material/fact_check:", width="stretch"
                )
            else:
                st.markdown(message["content"])
                references = None
            if references is not None:
                with references:
                    expand = st.button(
                        "Ampliar",
                        icon=":material/open_in_full:",
                        key=f"expand-references:{document_key}:{index}",
                        width="stretch",
                    )
                    st.caption("Campos que respaldan la respuesta")
                    st.dataframe(
                        _evidence_table(evidence),
                        hide_index=True,
                        width="stretch",
                    )
                    if image_bytes is not None:
                        _show_evidence_image(
                            image_bytes,
                            _evidence_with_blocks(
                                evidence, current_result.get("ocr_evidence", {})
                            ),
                            ocr_result,
                        )
                if expand:
                    _show_references_dialog(
                        evidence,
                        image_bytes,
                        current_result.get("ocr_evidence", {}),
                        ocr_result,
                    )
            # Varias evidencias pueden compartir un cambio: se muestra una vez.
            corrected_fields = {
                change["field"]: change["original"]
                for item in evidence
                for change in item.get("changes", [])
            }
            for field, original in corrected_fields.items():
                original_text = json.dumps(original, ensure_ascii=False)
                st.caption(
                    f"Corregido por una persona: `{field}`. "
                    f"El modelo extrajo: `{original_text}`"
                )

    question = st.chat_input(
        "Escribe una pregunta sobre el documento seleccionado…",
        disabled=not has_processed_document,
    )
    if question and has_processed_document:
        history.append({"role": "user", "content": question})
        with st.chat_message("user"):
            st.markdown(question)
        try:
            with st.spinner("Consultando los datos del documento..."):
                answer = responder_pregunta(
                    question,
                    current_result,
                    [
                        {
                            key: value
                            for key, value in message.items()
                            if key in {"role", "content", "evidence"}
                        }
                        for message in history[:-1]
                    ],
                    validated_entities,
                    model_client=client,
                    campos_adicionales_validados=(
                        review.get("validated_additional_fields")
                        if validated_entities is not None
                        else None
                    ),
                )
        except ErrorProcesamiento as error:
            _show_error(error.message, str(error))
        except IntegracionPendienteError as error:
            st.info(str(error))
        except Exception as error:
            _show_error(
                model_error_message(STAGE_QUESTION),
                f"{type(error).__name__}: {error}",
            )
        else:
            history.append(
                {
                    "role": "assistant",
                    "content": answer["answer"],
                    "evidence": answer["evidence"],
                }
            )
            st.rerun()

with report_tab:
    st.subheader("Reporte global de métricas")
    st.caption(
        "El reporte resume el dataset completo y los resultados generados durante "
        "esta sesión. Los documentos pendientes no se procesan automáticamente."
    )

    session_results = st.session_state.get("document_results", {})
    dataset_records = [
        _report_row(
            Path(path).name,
            _format_document_type(document_type),
            document_type,
            session_results.get(path),
        )
        for document_type, paths in dataset_documents.items()
        for path in paths
    ]
    uploaded_records = [
        _report_row(
            result_key.rsplit(":", maxsplit=1)[-1], "Documento subido", None, result
        )
        for result_key, result in session_results.items()
        if result_key.startswith("upload:")
    ]

    records = dataset_records + uploaded_records
    report_data = pd.DataFrame(records)
    # Un documento cuya clasificación falló no cuenta en el acierto.
    classified_dataset = [
        row for row in dataset_records if row["Estado"] == "Procesado"
    ]
    pending_dataset = [row for row in dataset_records if row["Estado"] == "Pendiente"]
    correct_classifications = sum(
        row["Resultado"] == "Correcta" for row in classified_dataset
    )
    latencies = [
        row["Latencia (s)"]
        for row in records
        if isinstance(row["Latencia (s)"], (int, float))
    ]
    total_times = [
        row["Tiempo total (s)"]
        for row in records
        if isinstance(row["Tiempo total (s)"], (int, float))
    ]
    total_dataset = len(dataset_records)

    metric_columns = st.columns(6)
    metric_columns[0].metric("Documentos del dataset", total_dataset)
    metric_columns[1].metric("Procesados", total_dataset - len(pending_dataset))
    metric_columns[2].metric("Pendientes", len(pending_dataset))
    metric_columns[3].metric(
        "Acierto de clasificación",
        (
            f"{correct_classifications / len(classified_dataset):.1%}"
            if classified_dataset
            else "—"
        ),
        help="Comparación con el tipo documental del dataset.",
    )
    metric_columns[4].metric(
        "Latencia media",
        _format_seconds(sum(latencies) / len(latencies) if latencies else None),
        help=LATENCY_HELP,
    )
    metric_columns[5].metric(
        "Tiempo total medio",
        _format_seconds(sum(total_times) / len(total_times) if total_times else None),
        help=TOTAL_TIME_HELP,
    )

    if uploaded_records:
        st.caption(
            f"Documentos subidos y procesados en esta sesión: {len(uploaded_records)}."
        )

    summary_rows = []
    for category in DOCUMENT_TYPE_LABELS.values():
        category_records = [row for row in dataset_records if row["Origen"] == category]
        category_classified = [
            row for row in category_records if row["Estado"] == "Procesado"
        ]
        category_pending = [
            row for row in category_records if row["Estado"] == "Pendiente"
        ]
        category_correct = sum(
            row["Resultado"] == "Correcta" for row in category_classified
        )
        summary_rows.append(
            {
                "Categoría": category,
                "Total": len(category_records),
                "Procesados": len(category_records) - len(category_pending),
                "Pendientes": len(category_pending),
                "Aciertos": category_correct,
                "Fallos": len(category_classified) - category_correct,
                "Sin clasificar": sum(
                    row["Estado"] == "Error" for row in category_records
                ),
                "Acierto (%)": (
                    category_correct / len(category_classified) * 100
                    if category_classified
                    else None
                ),
            }
        )

    st.markdown("#### Resumen por categoría")
    summary_data = pd.DataFrame(summary_rows)
    st.dataframe(summary_data, hide_index=True, width="stretch")
    st.bar_chart(summary_data.set_index("Categoría")[["Procesados", "Pendientes"]])

    st.markdown("#### Detalle por documento")
    if report_data.empty:
        st.info("No hay documentos disponibles para mostrar.")
    else:
        st.dataframe(report_data, hide_index=True, width="stretch")
        st.download_button(
            "Descargar detalle CSV",
            report_data.to_csv(index=False).encode("utf-8-sig"),
            file_name="reporte_metricas_documentos.csv",
            mime="text/csv",
        )

    _show_aggregated_evaluation()
