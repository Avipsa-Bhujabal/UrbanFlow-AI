FROM apache/airflow:2.10.5-python3.11

COPY requirements.txt requirements-gis.txt /tmp/urbanflow-requirements/

ARG INSTALL_GIS=false
RUN pip install --no-cache-dir -r /tmp/urbanflow-requirements/requirements.txt \
    && if [ "$INSTALL_GIS" = "true" ]; then \
        pip install --no-cache-dir -r /tmp/urbanflow-requirements/requirements-gis.txt; \
    fi
