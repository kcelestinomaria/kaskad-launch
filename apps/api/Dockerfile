FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /srv
COPY apps/api/pyproject.toml ./
# Dependencies first, so a code change does not download them again.
RUN python -c "import tomllib;print(*tomllib.load(open('pyproject.toml','rb'))['project']['dependencies'],sep='\n')" > /tmp/r.txt \
 && pip install -r /tmp/r.txt && rm /tmp/r.txt && useradd --system --uid 10001 kaskad
COPY apps/api/alembic.ini ./
COPY apps/api/alembic ./alembic
COPY apps/api/app ./app
COPY data ./data
USER 10001
EXPOSE 8000
