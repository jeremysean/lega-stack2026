FROM python:3.12-slim

LABEL org.opencontainers.image.source=https://github.com/jeremysean/lega-stack2026

WORKDIR /app
COPY requirements.txt .
# Constraints file: versions come from requirements.txt, dev tools stay out of the image.
RUN pip install --no-cache-dir -c requirements.txt fastapi uvicorn sqlalchemy gtfs-realtime-bindings pywebpush

COPY lega lega
COPY data data
COPY web web

# A volume for LEGA_DB mounts here. It takes this owner, so the app can write to it.
RUN install -d -o nobody /data

USER nobody
EXPOSE 8000
# One process, the simulator lives in memory. Open event streams never end, so shutdown needs a limit.
# Only Caddy can reach the app, so trusting X-Forwarded-For from any address is safe and logs real clients.
CMD ["python", "-m", "uvicorn", "lega.api:app", "--host", "0.0.0.0", "--port", "8000", "--timeout-graceful-shutdown", "3", "--forwarded-allow-ips", "*"]
