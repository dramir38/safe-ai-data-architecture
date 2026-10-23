FROM python:3.12-slim

WORKDIR /app

COPY Proxy/requirements.txt /app/Proxy/requirements.txt

RUN pip install --no-cache-dir -r /app/Proxy/requirements.txt

COPY Proxy /app/Proxy

EXPOSE 8002

CMD ["uvicorn", "Proxy.api:app", "--host", "0.0.0.0", "--port", "8002"]
