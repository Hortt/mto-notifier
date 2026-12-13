FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    DB_PATH=/data/mto.db

WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

RUN useradd --create-home --uid 1000 mto \
    && mkdir /data \
    && chown mto:mto /data

COPY app ./app
USER mto
VOLUME /data

ENTRYPOINT ["python", "-m", "app"]
CMD ["run"]
