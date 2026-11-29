# redflag: the API (Zendesk webhook, review page, health), with the decision log on a volume.
# Built from the repository root (see compose.yaml) so the demo tickets can come in too; the labels
# never do, because nothing that scores tickets should be able to read them.

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# The dependencies first, in their own layer, so a change to redflag's code doesn't reinstall them.
COPY api/pyproject.toml ./
RUN mkdir redflag && touch redflag/__init__.py && pip install . && rm -rf redflag
COPY api/redflag ./redflag
RUN pip install --no-deps --force-reinstall . && rm -rf /app/redflag /app/pyproject.toml

COPY eval/tickets.jsonl /app/demo/tickets.jsonl
COPY api/docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh
RUN chmod 0755 /usr/local/bin/docker-entrypoint.sh \
    && useradd --create-home --uid 10001 redflag \
    && mkdir /data && chown redflag /data
USER redflag

ENV REDFLAG_DATABASE=/data/redflag.db \
    REDFLAG_DEMO_TICKETS=/app/demo/tickets.jsonl
VOLUME /data
EXPOSE 8000
HEALTHCHECK --interval=5s --timeout=3s --start-period=60s --retries=5 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"

ENTRYPOINT ["docker-entrypoint.sh"]
CMD ["uvicorn", "redflag.app:app", "--host", "0.0.0.0", "--port", "8000"]
