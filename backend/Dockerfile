FROM python:3.11-slim

WORKDIR /app

COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy backend Python modules
COPY backend/*.py ./

# Copy SQLite database schema
COPY backend/schema.sql ./

# Copy frontend files
COPY UI/ /app/UI/

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8003"]