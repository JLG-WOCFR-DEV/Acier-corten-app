FROM python:3.12-slim-bookworm AS runtime
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 libglu1-mesa libxft2 libfontconfig1 libgomp1 libxrender1 libxcursor1 libxinerama1 libsm6 libxext6 \
    && if [ "$(dpkg --print-architecture)" = arm64 ]; then apt-get install -y --no-install-recommends python3-gmsh; fi \
    && rm -rf /var/lib/apt/lists/*
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 XDG_CACHE_HOME=/tmp/acier-corten-cache
WORKDIR /app
COPY pyproject.toml requirements.lock ./
COPY src/oxypanel/ src/oxypanel/
RUN pip install --no-cache-dir -c requirements.lock '.[mesh]'
COPY examples/ examples/
COPY scripts/ scripts/
CMD ["acier-corten", "--help"]

FROM runtime AS test
RUN pip install --no-cache-dir -c requirements.lock pytest
COPY tests/ tests/
CMD ["python", "-m", "pytest", "-q"]
