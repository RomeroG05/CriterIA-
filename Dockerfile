# CriterIA: Django + gunicorn. MongoDB y Ollama van aparte (docker-compose.yml).
# Los recursos de la interfaz ya están compilados en static/dist (versionados), así que la imagen no necesita Node.
FROM python:3.13.18-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# OCR para PDF escaneados (corpus/ingest.py) en los idiomas del corpus.
RUN apt-get update \
    && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-spa tesseract-ocr-por tesseract-ocr-eng \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
# Primero las dependencias (versiones exactas del lock): cambiar el código no las vuelve a instalar.
COPY requirements.txt requirements.lock ./
RUN pip install -r requirements.lock

COPY . .
# Estáticos comprimidos para WhiteNoise. La clave solo sirve para cargar la configuración durante la construcción.
RUN DJANGO_SECRET_KEY=solo-para-collectstatic python manage.py collectstatic --noinput

RUN useradd --create-home --uid 1000 criteria \
    && mkdir -p media voices corpus_pdfs /home/criteria/.cache/huggingface \
    && chown -R criteria:criteria media voices corpus_pdfs /home/criteria/.cache
USER criteria

EXPOSE 8000
# Un proceso con hilos: cada proceso carga el índice de búsqueda y el modelo de voz. Las respuestas en streaming
# pueden durar lo que tarda Ollama (OLLAMA_TIMEOUT), de ahí el timeout amplio.
CMD ["sh", "-c", "python manage.py migrate --noinput && exec gunicorn criteria.wsgi:application --bind 0.0.0.0:8000 --workers 1 --threads 8 --timeout 300 --access-logfile -"]
