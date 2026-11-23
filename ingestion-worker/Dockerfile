FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN groupadd --gid 10001 worker && useradd --uid 10001 --gid worker --shell /usr/sbin/nologin worker

WORKDIR /worker
COPY ingestion-worker/requirements.txt /worker/requirements.txt
RUN pip install --no-cache-dir -r /worker/requirements.txt

COPY ingestion-worker/app /worker/app
RUN chown -R worker:worker /worker
USER worker

CMD ["python", "-m", "app.main"]
