FROM python:3.11-slim

RUN apt-get update \
 && apt-get install -y --no-install-recommends git ripgrep \
 && rm -rf /var/lib/apt/lists/*

# Pre-install common test tooling (sandbox has no network at runtime)
RUN pip install --no-cache-dir pytest

RUN useradd -m -u 1000 agent \
 && mkdir /workspace \
 && chown agent:agent /workspace

USER agent
WORKDIR /workspace
# let plain `pytest` import modules from the repo root, like `python -m pytest` does
ENV PYTHONPATH=/workspace
CMD ["sleep", "infinity"]
