FROM python:3.12-slim

WORKDIR /app

# Install hatch for editable installs
RUN pip install --no-cache-dir hatchling

# Copy and install packages
COPY packages/prompts /packages/prompts
COPY packages/rag /packages/rag
COPY packages/providers /packages/providers

RUN pip install --no-cache-dir -e /packages/prompts
RUN pip install --no-cache-dir -e /packages/rag
RUN pip install --no-cache-dir -e /packages/providers

# Copy and install the main app
COPY apps/dispatcher/pyproject.toml /app/pyproject.toml
RUN pip install --no-cache-dir -e .

# Copy the rest of the dispatcher app code
COPY apps/dispatcher /app


CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]
