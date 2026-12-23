FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# ← NEW: Build args so the app user matches your host UID/GID
ARG UID=1000
ARG GID=1000

WORKDIR /app

RUN apt-get update \
  && apt-get install -y --no-install-recommends \
  build-essential \
  gettext \
  curl \
  libcairo2 \
  libpango-1.0-0 \
  libpangoft2-1.0-0 \
  libpangocairo-1.0-0 \
  libgdk-pixbuf-2.0-0 \
  libffi8 \
  shared-mime-info \
  fonts-dejavu \
  && groupadd -g ${GID} app \
  && useradd -u ${UID} -g ${GID} --create-home app \
  && mkdir -p /var/www/staticfiles /var/lib/celerybeat \
  && chown -R app:app /var/www/staticfiles /var/lib/celerybeat \
  && rm -rf /var/lib/apt/lists/*

# Build context is the repository root (see docker-compose.yml) so message
# catalogs can be copied in without a host bind mount.
COPY backend/requirements.lock /app/requirements.lock
RUN pip install --no-cache-dir --require-hashes -r /app/requirements.lock

COPY --chown=app:app backend/ /app
COPY --chown=app:app frontend/src/messages /app/i18n_frontend
COPY --chown=app:app docs/user-manual/*.pdf /app/user_manuals/

EXPOSE 8000
