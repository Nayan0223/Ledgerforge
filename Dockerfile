FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY alembic.ini ./alembic.ini
COPY alembic ./alembic
COPY app ./app
COPY data ./data
COPY scripts ./scripts
COPY verify_ledgerforge.py ./verify_ledgerforge.py

RUN useradd --create-home --uid 10001 ledgerforge \
    && mkdir -p /var/lib/ledgerforge \
    && chown -R ledgerforge:ledgerforge /app /var/lib/ledgerforge

USER ledgerforge
EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
