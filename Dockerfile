# ---- build stage: install dependencies and download the help-center snapshot
FROM python:3.12-slim AS build
WORKDIR /app
RUN python -m venv /venv
ENV PATH="/venv/bin:$PATH"
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY scripts/fetch_help_center.py scripts/
RUN python scripts/fetch_help_center.py --out /app/data/help_center

# ---- runtime stage: slim, non-root, knowledge base baked into the image
FROM python:3.12-slim
WORKDIR /app
ENV PATH="/venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    KB_DIR=/app/data/help_center \
    PORT=8080
COPY --from=build /venv /venv
COPY --from=build /app/data /app/data
COPY app/ app/
COPY prompts/ prompts/
RUN useradd --create-home bot && chown -R bot /app
USER bot
EXPOSE 8080
# Cloud Run sets $PORT; default to 8080 locally
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT}"]
