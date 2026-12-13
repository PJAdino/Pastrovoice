FROM python:3.11-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PASTROVOICE_OUTPUT_DIR=/app/output

COPY lastmile/ ./lastmile/
RUN pip install --no-cache-dir ./lastmile

COPY delivery/ ./delivery/

EXPOSE 8010

CMD ["uvicorn", "delivery.app:app", "--host", "0.0.0.0", "--port", "8010"]
