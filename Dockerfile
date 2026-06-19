FROM python:3.11-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    default-jre-headless \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt requirements-spark.txt requirements-gis.txt ./
ARG INSTALL_SPARK=false
ARG INSTALL_GIS=false
RUN pip install -r requirements.txt \
    && if [ "$INSTALL_SPARK" = "true" ]; then pip install -r requirements-spark.txt; fi \
    && if [ "$INSTALL_GIS" = "true" ]; then pip install -r requirements-gis.txt; fi

COPY . .

EXPOSE 8000 8501
