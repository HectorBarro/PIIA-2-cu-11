"""Interfaz Streamlit para inspeccionar documentos y sus resultados."""

import hashlib
import json
from pathlib import Path

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

from procesamiento_documental.integraciones import (
    ErrorProcesamiento,
    IntegracionPendienteError,
    extraer_campo_adicional,
    procesar_documento,
    responder_pregunta,
)
from procesamiento_documental.metricas import compare_extraction

DATA_DIR = Path(__file__).resolve().parents[1] / "data" / "raw"
<<<<<<< HEAD
REFERENCE_DIR = DATA_DIR.parent / "processed"
=======
GROUND_TRUTH_DIR = Path(__file__).resolve().parents[1] / "data" / "processed"
>>>>>>> 66c6a13bb06f1e9fb2bf2bce6fdaa8e361ab1c76
load_dotenv(Path(__file__).resolve().parents[1] / ".env")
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


@st.cache_data
def _ground_truth() -> dict[str, dict[str, object]]:
    reference_data = {}
    source_files = {
<<<<<<< HEAD
        "bill": REFERENCE_DIR / "medical_bills_cleaned.csv",
        "discharge_summary": REFERENCE_DIR / "discharge_summaries_cleaned.csv",
=======
        "bill": GROUND_TRUTH_DIR / "medical_bills_cleaned.csv",
        "discharge_summary": GROUND_TRUTH_DIR / "discharge_summaries_cleaned.csv",
>>>>>>> 66c6a13bb06f1e9fb2bf2bce6fdaa8e361ab1c76
    }
    for document_type, csv_path in source_files.items():
        if not csv_path.exists():
            raise FileNotFoundError(
                f"No se encuentra el archivo de referencia {csv_path}."
            )
        rows = pd.read_csv(csv_path)
        for row in rows.to_dict(orient="records"):
            reference_data[row["filename"]] = {
                "document_type": document_type,
                "entities": json.loads(row["json_data"]),
            }
    return reference_data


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
            document_name = selected_upload.name
            image_bytes = selected_upload.getvalue()
            image_hash = hashlib.sha256(image_bytes).hexdigest()
            document_key = f"upload:{image_hash}:{document_name}"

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

document_tab, chat_tab, report_tab = st.tabs(
    ["Documento", "Consulta al documento", "Reporte de métricas"]
)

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
                    document_json = {
                        "document_type": result.get("document_type"),
                        "entities": edited_entities,
                        "additional_fields": result.get("additional_fields", {}),
                    }
                    json_bytes = json.dumps(
                        document_json, ensure_ascii=False, indent=2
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
                    with st.spinner("Clasificando y extrayendo datos con Groq..."):
                        processed_result = procesar_documento(image_bytes)
                except IntegracionPendienteError as error:
                    st.info(str(error))
                except ErrorProcesamiento as error:
                    errors = st.session_state.setdefault("processing_errors", [])
                    errors.append(
                        {
                            "document_key": document_key,
                            "etapa": error.etapa,
                            "document_type": error.document_type,
                            "processing_seconds": error.processing_seconds,
                            "json_valid": error.json_valid,
                            "tipo_error": error.error_kind or error.etapa,
                        }
                    )
                    st.error(str(error))
                else:
                    results = st.session_state.setdefault("document_results", {})
                    results[document_key] = processed_result
                    st.rerun()
            else:
                st.caption("Pulsa el botón para clasificar y extraer los datos.")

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
        additional_fields = current_result.get("additional_fields", {})
        if isinstance(additional_fields, dict) and additional_fields:
            st.markdown("#### Campos adicionales extraídos")
            st.dataframe(
                pd.DataFrame(
                    [
                        {"Campo": field, "Valor": value}
                        for field, value in additional_fields.items()
                    ]
                ),
                hide_index=True,
                width="stretch",
            )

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
                with st.spinner("Buscando el campo en la imagen..."):
                    extracted_field = extraer_campo_adicional(
                        image_bytes, field_name, current_result
                    )
            except ErrorProcesamiento as error:
                st.error(str(error))
            else:
                stored_result = st.session_state["document_results"][document_key]
                stored_fields = stored_result.setdefault("additional_fields", {})
                stored_fields.update(extracted_field)
                st.rerun()

    chat_histories = st.session_state.setdefault("chat_histories", {})
    history = (
        chat_histories.setdefault(document_key, []) if document_key is not None else []
    )
    for message in history:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
            evidence = message.get("evidence", [])
            if evidence:
                st.caption("Campos que respaldan la respuesta:")
                st.code(
                    json.dumps(evidence, ensure_ascii=False, indent=2),
                    language="json",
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
                )
        except ErrorProcesamiento as error:
            st.error(str(error))
        except IntegracionPendienteError as error:
            st.info(str(error))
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

    dataset_records = []
    for category, expected_type in (
        ("Factura médica", "bill"),
        ("Informe de alta", "discharge_summary"),
    ):
        for path in _document_files(category):
            result = st.session_state.get("document_results", {}).get(
                str(path.resolve())
            )
            prediction = (
                result.get("document_type") if isinstance(result, dict) else None
            )
            is_processed = isinstance(result, dict)
            dataset_records.append(
                {
                    "Documento": path.name,
                    "Origen": category,
                    "Tipo esperado": _format_document_type(expected_type),
                    "Clasificación": _format_document_type(prediction),
                    "Estado": "Procesado" if isinstance(result, dict) else "Pendiente",
                    "Resultado": (
                        "Correcta"
                        if is_processed and prediction == expected_type
                        else "Incorrecta"
                        if is_processed
                        else "Pendiente"
                    ),
                    "Confianza": (
                        result.get("classification_confidence")
                        if isinstance(result, dict)
                        else None
                    ),
                    "Tiempo (s)": (
                        result.get("processing_seconds")
                        if isinstance(result, dict)
                        else None
                    ),
                    "Resultado bruto": result,
                    "Campos evaluados": None,
                    "Campos correctos": None,
                    "Campos ausentes": None,
                    "Campos incorrectos": None,
                    "JSON válido": (
                        result.get("json_valid") if isinstance(result, dict) else None
                    ),
                }
            )

    uploaded_records = []
    for result_key, result in st.session_state.get("document_results", {}).items():
        if result_key.startswith("upload:") and isinstance(result, dict):
            uploaded_records.append(
                {
                    "Documento": result_key.rsplit(":", maxsplit=1)[-1],
                    "Origen": "Documento subido",
                    "Tipo esperado": "No disponible",
                    "Clasificación": _format_document_type(result.get("document_type")),
                    "Estado": "Procesado",
                    "Resultado": "Sin referencia",
                    "Confianza": result.get("classification_confidence"),
                    "Tiempo (s)": result.get("processing_seconds"),
                    "Resultado bruto": result,
                    "Campos evaluados": None,
                    "Campos correctos": None,
                    "Campos ausentes": None,
                    "Campos incorrectos": None,
                    "JSON válido": result.get("json_valid"),
                }
            )

    records = dataset_records + uploaded_records
    processed_dataset = [row for row in dataset_records if row["Estado"] == "Procesado"]
    classified_dataset = processed_dataset
    correct_classifications = sum(
        row["Resultado"] == "Correcta" for row in classified_dataset
    )
    average_confidence_values = [
        row["Confianza"]
        for row in records
        if isinstance(row["Confianza"], (int, float))
    ]
    processing_times = [
        row["Tiempo (s)"]
        for row in records
        if isinstance(row["Tiempo (s)"], (int, float))
    ]
    processing_errors = st.session_state.get("processing_errors", [])
    expected_by_path = {
        str(path.resolve()): expected_type
        for category, expected_type in (
            ("Factura médica", "bill"),
            ("Informe de alta", "discharge_summary"),
        )
        for path in _document_files(category)
    }
    classified_errors = [
        error
        for error in processing_errors
        if error["document_type"] is not None
        and error["document_key"] in expected_by_path
    ]
    correct_classifications += sum(
        error["document_type"] == expected_by_path[error["document_key"]]
        for error in classified_errors
    )
    classification_count = len(classified_dataset) + len(classified_errors)
    processing_times.extend(
        error["processing_seconds"]
        for error in processing_errors
        if isinstance(error["processing_seconds"], (int, float))
    )
    total_dataset = len(dataset_records)
    processed_uploads = len(uploaded_records)

    metric_columns = st.columns(5)
    metric_columns[0].metric("Documentos del dataset", total_dataset)
    metric_columns[1].metric("Procesados", len(processed_dataset))
    metric_columns[2].metric("Pendientes", total_dataset - len(processed_dataset))
    metric_columns[3].metric(
        "Acierto de clasificación",
        (
            f"{correct_classifications / classification_count:.1%}"
            if classification_count
            else "—"
        ),
        help="Comparación con el tipo documental indicado por la carpeta del dataset.",
    )
    metric_columns[4].metric(
        "Tiempo medio",
        f"{sum(processing_times) / len(processing_times):.2f} s"
        if processing_times
        else "—",
    )

    st.caption(
        f"Confianza media: "
        f"{sum(average_confidence_values) / len(average_confidence_values):.1%}"
        if average_confidence_values
        else "Confianza media: —"
    )
    if processed_uploads:
        st.caption(
            f"Documentos subidos y procesados en esta sesión: {processed_uploads}."
        )
    invalid_json = sum(
        row["Resultado bruto"].get("json_valid") is False
        for row in records
        if isinstance(row["Resultado bruto"], dict)
    ) + sum(error["json_valid"] is False for error in processing_errors)
    st.caption(
        f"JSON inválidos o incompletos: {invalid_json}. "
        f"Fallos de procesamiento: {len(processing_errors)}. "
        "La dificultad de lectura requiere revisión humana."
    )
    if processing_errors:
        error_counts = pd.Series(
            [error["tipo_error"] for error in processing_errors], name="Tipo"
        ).value_counts()
        st.write("Fallos por tipo:", error_counts.to_dict())
        error_rows = [
            {
                "Documento": Path(error["document_key"]).name,
                "Etapa": error["etapa"],
                "Tipo de error": error["tipo_error"],
                "Tiempo (s)": error["processing_seconds"],
                "JSON válido": error["json_valid"],
            }
            for error in processing_errors
        ]
        st.dataframe(pd.DataFrame(error_rows), hide_index=True, width="stretch")
        st.download_button(
            "Descargar fallos CSV",
            pd.DataFrame(error_rows).to_csv(index=False).encode("utf-8-sig"),
            file_name="fallos_procesamiento.csv",
            mime="text/csv",
        )

    summary_rows = []
    for category, _expected_type in (
        ("Factura médica", "bill"),
        ("Informe de alta", "discharge_summary"),
    ):
        category_records = [
            row for row in dataset_records if row["Tipo esperado"] == category
        ]
        category_processed = [
            row for row in category_records if row["Estado"] == "Procesado"
        ]
        category_classified = category_processed
        category_correct = sum(
            row["Resultado"] == "Correcta" for row in category_classified
        )
        category_errors = [
            error
            for error in classified_errors
            if expected_by_path[error["document_key"]] == _expected_type
        ]
        category_correct += sum(
            error["document_type"] == _expected_type for error in category_errors
        )
        category_classification_count = len(category_classified) + len(category_errors)
        summary_rows.append(
            {
                "Categoría": category,
                "Total": len(category_records),
                "Procesados": len(category_processed),
                "Pendientes": len(category_records) - len(category_processed),
                "Aciertos": category_correct,
                "Errores": category_classification_count - category_correct,
                "Acierto (%)": (
                    category_correct / category_classification_count * 100
                    if category_classification_count
                    else None
                ),
            }
        )

    st.markdown("#### Resumen por categoría")
    summary_data = pd.DataFrame(summary_rows)
    st.dataframe(summary_data, hide_index=True, width="stretch")
    st.bar_chart(summary_data.set_index("Categoría")[["Procesados", "Pendientes"]])

    reference_data = None
    try:
        reference_data = _ground_truth()
    except (
        FileNotFoundError,
        json.JSONDecodeError,
        KeyError,
        pd.errors.ParserError,
    ) as error:
        st.error(f"No se pudieron cargar los datos de referencia: {error}")

    if reference_data is not None:
        comparisons = []
        for row in processed_dataset:
            result = row["Resultado bruto"]
            entities = result.get("entities")
            reference = reference_data.get(row["Documento"])
            if reference is None:
                continue
            if isinstance(entities, dict):
                comparison = compare_extraction(reference["entities"], entities)
                if comparison.total:
                    comparisons.append(comparison)
                row["Campos evaluados"] = comparison.total
                row["Campos correctos"] = comparison.correct
                row["Campos ausentes"] = comparison.missing
                row["Campos incorrectos"] = (
                    comparison.total - comparison.correct - comparison.missing
                )

        total_field_values = sum(item.total for item in comparisons)
        matched_field_values = sum(item.correct for item in comparisons)
        if total_field_values:
            st.markdown("#### Coincidencia de campos extraídos")
            st.metric(
                "Coincidencia exacta normalizada",
                f"{matched_field_values / total_field_values:.1%}",
                help=(
                    "Compara los campos no nulos con la referencia del dataset; "
                    "ignora diferencias de mayúsculas y espacios."
                ),
            )
            st.metric(
                "Documentos con todos los campos correctos",
                f"{sum(item.complete for item in comparisons) / len(comparisons):.1%}",
            )
            missing = sum(item.missing for item in comparisons)
            incorrect = total_field_values - matched_field_values - missing
            st.caption(f"Campos ausentes: {missing}; incorrectos: {incorrect}.")
        else:
            st.info(
                "La métrica de extracción estará disponible cuando haya resultados "
                "procesados con entidades y referencia."
            )

    st.markdown("#### Detalle por documento")
    report_data = pd.DataFrame(records)
    if report_data.empty:
        st.info("No hay documentos disponibles para mostrar.")
    else:
        display_columns = [
            "Documento",
            "Origen",
            "Estado",
            "Clasificación",
            "Resultado",
            "Confianza",
            "Tiempo (s)",
            "JSON válido",
            "Campos evaluados",
            "Campos correctos",
            "Campos ausentes",
            "Campos incorrectos",
        ]
        st.dataframe(
            report_data[display_columns],
            hide_index=True,
            width="stretch",
        )
        st.download_button(
            "Descargar detalle CSV",
            report_data[display_columns].to_csv(index=False).encode("utf-8-sig"),
            file_name="reporte_metricas_documentos.csv",
            mime="text/csv",
        )
