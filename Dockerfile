FROM python:3.12-slim

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

RUN useradd --create-home api
USER api

ENV OLLAMA_URL=http://host.docker.internal:11434 \
    OLLAMA_MODEL=hf.co/Qwen/Qwen2.5-3B-Instruct-GGUF:Q4_K_M \
    PROMPT_VERSION=v2

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
