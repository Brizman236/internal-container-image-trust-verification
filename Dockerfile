FROM python:3.11-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

COPY shared /app/shared/

COPY scripts/ /app/scripts/

RUN addgroup --gid 1000 --system appgroup

RUN adduser --uid 1000 --system --ingroup appgroup appuser

RUN chown -R appuser:appgroup /app/

USER appuser

FROM base AS bootstrap

COPY --chown=appuser:appgroup service_documents/  /app/service_documents/

COPY --chown=appuser:appgroup service_notifications/ /app/service_notifications/

COPY --chown=appuser:appgroup service_requests/ /app/service_requests/

CMD ["sh", "-c", "python -m scripts.init_db && python -m scripts.seed"]


FROM base AS requests

COPY --chown=appuser:appgroup service_requests/ /app/service_requests/

EXPOSE 8001

CMD [ "python", "-m", "scripts.serve", "requests" ]

FROM base AS documents

COPY --chown=appuser:appgroup service_documents/  /app/service_documents/

EXPOSE 8002

CMD [ "python", "-m", "scripts.serve", "documents" ]

FROM base AS notifications

COPY --chown=appuser:appgroup service_notifications/ /app/service_notifications/

EXPOSE 8003

CMD [ "python", "-m", "scripts.serve", "notifications" ]

