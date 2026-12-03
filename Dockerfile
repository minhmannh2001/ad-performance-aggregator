# Runtime is stdlib only: no pip install. Polars, pytest, psutil are dev-only.
FROM python:3.11-slim
WORKDIR /app
COPY aggregator.py ./
COPY ad_aggregator/ ad_aggregator/
ENTRYPOINT ["python", "aggregator.py"]
