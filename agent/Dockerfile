
# Use lightweight Python 3.11 base image
FROM python:3.11-slim

# Prevent Python from buffering stdout/stderr
ENV PYTHONUNBUFFERED=1

WORKDIR /app

# Install dependencies
COPY agent/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy AI agent application
COPY agent/test_agent.py ./

# Start FastAPI service
CMD ["uvicorn", "test_agent:app", "--host", "0.0.0.0", "--port", "8000"]
