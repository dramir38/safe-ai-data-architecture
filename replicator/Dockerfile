

FROM python:3.12-slim

# print() output shows up in docker logs immediately, and no .pyc files are written
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

# dependencies first, so code changes don't reinstall them
COPY replicator/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# copy only what the program needs (no env files, no secrets)
COPY replicator/replicator.py replicator/sanitize.py replicator/rules.json ./

# run as a non-root user - IMPORTANT FOR SECURITY
RUN useradd --create-home appuser
USER appuser

CMD ["python", "replicator.py"]
