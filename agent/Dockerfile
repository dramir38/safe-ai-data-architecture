# Use lightweight Python 3.11 base image
FROM python:3.11-slim

# Prevent Python from buffering stdout/stderr
ENV PYTHONUNBUFFERED=1

WORKDIR /app

# Install dependencies
COPY agent/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application script
COPY agent/test_agent.py .


# Copy security validator WE CAN DELETE THIS
COPY Proxy/sql_validator.py .

# Run CLI interactively
CMD ["python", "test_agent.py"]