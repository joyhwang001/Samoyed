FROM python:3.13-slim

WORKDIR /app

COPY pyproject.toml uv.lock ./
RUN pip install --no-cache-dir uv && uv sync --frozen --no-dev

COPY ["To-Do Lists", "/app/To-Do Lists"]

ENV PATH="/app/.venv/bin:$PATH"
ENV SAMOYED_TO_DO_DATABASE_PATH="/data/to_do.sqlite3"

CMD ["sh", "-c", "python -m uvicorn --app-dir 'To-Do Lists' to_do_bridge:server_app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers"]
