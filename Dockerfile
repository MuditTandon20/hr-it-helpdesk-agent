FROM python:3.12-slim

WORKDIR /app
ENV PYTHONUNBUFFERED=1
RUN useradd --create-home app && install -d -o app /models /models/piper

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Bake the embedding model and the voice into the image, so startup is quick and works offline.
USER app
RUN python -m piper_tts.download_voices en_US-lessac-medium --download-dir /models/piper \
 && python -c "from fastembed import TextEmbedding; TextEmbedding('BAAI/bge-small-en-v1.5', cache_dir='/models/fastembed')"

COPY . .

CMD ["uvicorn", "helpdesk.api:app", "--host", "0.0.0.0", "--port", "8000"]
