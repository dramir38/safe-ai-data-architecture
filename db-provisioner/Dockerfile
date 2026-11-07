FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

RUN pip install --no-cache-dir "psycopg[binary]>=3.2,<4"

COPY db-provisioner/provision.py .

# Run as a non-root user.
RUN useradd --create-home appuser
USER appuser

CMD ["python", "provision.py"]
