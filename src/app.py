"""Interfaz Streamlit para inspeccionar documentos y sus resultados."""

import json
from pathlib import Path

import pandas as pd
import streamlit as st

from procesamiento_documental.integraciones import (
    IntegracionPendienteError,
    procesar_documento,
    responder_pregunta,
)

DATA_DIR = Path(__file__).resolve().parents[1] / "data" / "raw" / "Data"
DOCUMENT_DIRECTORIES = {
    "Factura médica": DATA_DIR / "bills",
    "Informe de alta": DATA_DIR / "discharge_summaries",
}
SUPPORTED_EXTENSIONS = {".jpg", ".jpeg", ".png"}

st.set_page_config(
    page_title="Procesamiento documental",
    page_icon="📄",
    layout="wide",
)

st.markdown(
    """
    <style>
    .stApp { background-color: #f5f7f8; }
    [data-testid="stSidebar"] { background-color: #eef3f2; }
    .block-container { padding-top: 2rem; }
    div[data-testid="stMetric"] {
        background: white;
        border: 1px solid #e3e9e8;
        border-radius: 12px;
        padding: 14px 16px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def _document_files(category: str) -> list[Path]:
    """Devuelve las imágenes de una categoría del dataset, ordenadas por nombre."""
    directory = DOCUMENT_DIRECTORIES[category]
    if not directory.exists():
        return []
    return [
        path
        for path in sorted(directory.rglob("*"))
        if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS
    ]


def _flatten_entities(
    value: dict[str, object], prefix: str = ""
) -> list[dict[str, str]]:
    rows = []
    for key, item in value.items():
        field = f"{prefix}.{key}" if prefix else key
        if isinstance(item, dict) and item:
            rows.extend(_flatten_entities(item, field))
        else:
            display_value = (
                json.dumps(item, ensure_ascii=False)
                if isinstance(item, (dict, list))
                else ""
                if item is None
                else str(item)
            )
            rows.append({"Campo": field, "Valor": display_value})
    return rows


def _value_from_editor(value: str, original: object) -> object:
    if isinstance(original, str):
        return value
    if original is None:
        return None if not value.strip() else value
    if isinstance(original, bool):
        if value.lower() not in {"true", "false"}:
            raise ValueError(f"El valor {value!r} debe ser true o false.")
        return value.lower() == "true"
    if isinstance(original, int):
        return int(value)
    if isinstance(original, float):
        return float(value)
    if isinstance(original, (dict, list)):
        parsed = json.loads(value)
        if not isinstance(parsed, type(original)):
            raise ValueError("El valor debe conservar el tipo JSON original.")
        return parsed
    return value


def _edited_entities(
    edited_rows: pd.DataFrame, original: dict[str, object]
) -> dict[str, object]:
    entities: dict[str, object] = {}
    for row in edited_rows.to_dict(orient="records"):
        field = row["Campo"]
        parts = field.split(".")
        original_value: object = original
        for part in parts:
            if not isinstance(original_value, dict) or part not in original_value:
                raise ValueError(f"El campo {field!r} no pertenece al resultado.")
            original_value = original_value[part]
        new_value = _value_from_editor(row["Valor"], original_value)

        current = entities
        for part in parts[:-1]:
            nested = current.setdefault(part, {})
            if not isinstance(nested, dict):
                raise ValueError(f"No se puede reconstruir el campo {field!r}.")
            current = nested
        current[parts[-1]] = new_value
    return entities


def _format_document_type(document_type: object) -> str:
    return {
        "bill": "Factura médica",
        "discharge_summary": "Informe de alta",
    }.get(document_type, "Sin clasificar")


st.title("Procesamiento documental")
st.caption("Clasificación, extracción de datos y consulta de documentos médicos.")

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

    if source == "Dataset local":
        category = st.selectbox("Tipo de documento", tuple(DOCUMENT_DIRECTORIES))
        available_documents = _document_files(category)
        if available_documents:
            selected_path = st.selectbox(
                "Selecciona una imagen",
                available_documents,
                format_func=lambda path: path.name,
            )
            document_key = str(selected_path.resolve())
            document_name = selected_path.name
            image_bytes = selected_path.read_bytes()
        else:
            directory = DOCUMENT_DIRECTORIES[category]
            folder_name = directory.relative_to(DATA_DIR)
            st.info(f"No hay imágenes disponibles en `{folder_name}`.")
    else:
        uploaded_documents = st.file_uploader(
            "Selecciona uno o varios documentos",
            type=["jpg", "jpeg", "png"],
            accept_multiple_files=True,
        )
        if uploaded_documents:
            selected_index = st.selectbox(
                "Documento activo",
                range(len(uploaded_documents)),
                format_func=lambda index: uploaded_documents[index].name,
            )
            selected_upload = uploaded_documents[selected_index]
            document_key = f"upload:{selected_index}:{selected_upload.name}"
            document_name = selected_upload.name
            image_bytes = selected_upload.getvalue()

    st.divider()
    st.subheader("Métricas")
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
        confidence = current_result.get("classification_confidence")
        st.metric(
            "Confianza",
            f"{confidence:.1%}" if isinstance(confidence, (int, float)) else "—",
        )
        elapsed = current_result.get("processing_seconds")
        st.metric(
            "Tiempo de proceso",
            f"{elapsed:.2f} s" if isinstance(elapsed, (int, float)) else "—",
        )
    else:
        st.metric("Clasificación", "Pendiente")
        st.metric("Confianza", "—")
        st.metric("Tiempo de proceso", "—")
        st.caption("Las métricas aparecerán al conectar el servicio de procesamiento.")

    if document_name:
        st.caption(f"Documento activo: **{document_name}**")

document_tab, chat_tab = st.tabs(["Documento", "Consulta al documento"])

with document_tab:
    if image_bytes is None:
        st.info("Selecciona un documento en el panel lateral para empezar.")
    else:
        result = current_result if isinstance(current_result, dict) else {}
        st.subheader(document_name or "Documento")
        classification = _format_document_type(result.get("document_type"))
        st.markdown(f"**Clasificación:** {classification}")

        image_column, extraction_column = st.columns(2, gap="large")
        with image_column:
            st.markdown("#### Imagen y puntos clave")
            annotated_image = result.get("annotated_image")
            if isinstance(annotated_image, bytes):
                st.image(annotated_image, width="stretch")
            else:
                st.image(image_bytes, width="stretch")
                st.caption(
                    "La imagen anotada aparecerá cuando el backend proporcione "
                    "las bounding boxes."
                )

        with extraction_column:
            st.markdown("#### Datos extraídos")
            entities = result.get("entities")
            if isinstance(entities, dict) and entities:
                editor_data = pd.DataFrame(_flatten_entities(entities))
                edited_data = st.data_editor(
                    editor_data,
                    hide_index=True,
                    width="stretch",
                    disabled=["Campo"],
                    column_config={
                        "Campo": st.column_config.TextColumn("Campo"),
                        "Valor": st.column_config.TextColumn("Valor"),
                    },
                    key=f"entities_{document_key}",
                )
                try:
                    edited_entities = _edited_entities(edited_data, entities)
                except (TypeError, ValueError, json.JSONDecodeError) as error:
                    st.error(f"No se pueden guardar los cambios: {error}")
                else:
                    json_bytes = json.dumps(
                        edited_entities, ensure_ascii=False, indent=2
                    ).encode("utf-8")
                    csv_bytes = edited_data.to_csv(index=False).encode("utf-8-sig")
                    download_json, download_csv = st.columns(2)
                    with download_json:
                        st.download_button(
                            "Guardar JSON",
                            json_bytes,
                            file_name=f"{Path(document_name or 'documento').stem}.json",
                            mime="application/json",
                            width="stretch",
                        )
                    with download_csv:
                        st.download_button(
                            "Descargar tabla CSV",
                            csv_bytes,
                            file_name=f"{Path(document_name or 'documento').stem}.csv",
                            mime="text/csv",
                            width="stretch",
                        )
            else:
                st.info("La tabla de extracción se mostrará al procesar el documento.")

        st.divider()
        process_column, status_column = st.columns([1, 3], vertical_alignment="center")
        with process_column:
            process_clicked = st.button(
                "Procesar documento",
                type="primary",
                width="stretch",
            )
        with status_column:
            if process_clicked:
                try:
                    processed_result = procesar_documento(image_bytes)
                except IntegracionPendienteError as error:
                    st.info(str(error))
                else:
                    results = st.session_state.setdefault("document_results", {})
                    results[document_key] = processed_result
                    st.rerun()
            else:
                st.caption("El procesamiento todavía no está conectado al backend.")

with chat_tab:
    st.subheader("Pregunta sobre el documento")
    st.markdown(
        """
        <div style="background:white;border:1px solid #e3e9e8;border-radius:12px;
        padding:24px;min-height:150px">
        La respuesta del asistente aparecerá aquí cuando se conecte el servicio LLM.
        </div>
        """,
        unsafe_allow_html=True,
    )
    question = st.chat_input(
        "Escribe una pregunta sobre el documento seleccionado…",
        disabled=image_bytes is None,
    )
    if question:
        try:
            answer = responder_pregunta(
                image_bytes,
                question,
                current_result if isinstance(current_result, dict) else None,
            )
        except IntegracionPendienteError as error:
            st.info(str(error))
        else:
            st.markdown(answer)
