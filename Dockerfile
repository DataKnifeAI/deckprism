FROM python:3.13-slim

WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir . \
    && useradd --system --uid 65532 --gid nogroup --home /nonexistent --shell /usr/sbin/nologin deckprism \
    && mkdir -p /tmp/deckprism \
    && chown 65532:65534 /tmp/deckprism

USER 65532:65534
ENV DECKPRISM_CACHE_FILE=/tmp/deckprism/accounts.json
ENV DECKPRISM_ACCESS_URL_FILE=/run/secrets/deckprism/access-url
EXPOSE 8080
CMD ["deckprism", "serve", "--http", "--host", "0.0.0.0", "--port", "8080"]
