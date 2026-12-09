FROM python:3.11-slim

WORKDIR /app

COPY rag-chatbot/requirements.txt /app/rag-chatbot/requirements.txt
COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir -r /app/backend/requirements.txt

COPY rag-chatbot /app/rag-chatbot
COPY backend /app/backend

ENV PYTHONPATH=/app
EXPOSE 8000

CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
