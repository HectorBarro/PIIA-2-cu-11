"""Pruebas de arranque de la interfaz, sin llamadas a Groq."""

from pathlib import Path

from streamlit.testing.v1 import AppTest

APP_PATH = Path(__file__).resolve().parents[1] / "src" / "app.py"


def test_chat_requires_a_processed_document(monkeypatch):
    monkeypatch.setattr("dotenv.load_dotenv", lambda *_args, **_kwargs: None)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_MODEL", raising=False)

    app = AppTest.from_file(str(APP_PATH), default_timeout=60).run()

    assert not app.exception
    assert any("Procesa correctamente el documento" in item.value for item in app.info)
    chat_input = app.get("chat_input")
    assert chat_input[0].disabled
