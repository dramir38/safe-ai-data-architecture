

FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# run as a non-root user - IMPORTANT FOR SECURITY
RUN useradd --create-home appuser
USER appuser

# fix this
CMD ["uvicorn", "replicator:app", "--host", "0.0.0.0", "--port", "8003"]








