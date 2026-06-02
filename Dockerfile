FROM python:3.11-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    default-jre-headless \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt requirements-spark.txt ./
ARG INSTALL_SPARK=false
RUN if [ "$INSTALL_SPARK" = "true" ]; then pip install -r requirements-spark.txt; else pip install -r requirements.txt; fi

COPY . .

EXPOSE 8000 8501
