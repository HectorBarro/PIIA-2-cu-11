# Imagen de la app Streamlit de procesamiento documental.
# Construir:  docker build -t procesamiento-documental .
# Ejecutar:   docker compose up --build   (ver docker-compose.yml)
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    STREAMLIT_BROWSER_GATHER_USAGE_STATS=false

# RapidOCR trae OpenCV, que en una imagen slim necesita estas librerías del sistema.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Las dependencias se instalan antes de copiar el código: mientras no cambie
# pyproject.toml, esta capa sale de la caché y reconstruir es rápido.
COPY pyproject.toml README.md ./
RUN python -c "import tomllib; print(chr(10).join(tomllib.load(open('pyproject.toml','rb'))['project']['dependencies']))" > requirements.txt \
    && pip install -r requirements.txt

# Instalación editable, como en el uso local: los esquemas JSON están en src/,
# fuera del paquete, y solo se encuentran así. Los datos van aparte (volumen).
COPY src ./src
COPY .streamlit ./.streamlit
RUN pip install --no-deps -e . \
    && mkdir -p data output resultados \
    && useradd --create-home --uid 1000 app \
    && chown -R app:app /app
USER app

EXPOSE 8501
HEALTHCHECK --interval=30s --timeout=5s --start-period=40s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8501/_stcore/health', timeout=4)"

CMD ["python", "-m", "streamlit", "run", "src/app.py", "--server.address=0.0.0.0", "--server.port=8501", "--server.headless=true"]
