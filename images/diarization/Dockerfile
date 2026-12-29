# Who speaks when in a recording: pyannote.audio 4.2.0 behind a small HTTP server (server.py). Without the weights of any model.
#   CUDA=cu130  the GPUs of today (sm_75 or later), amd64 and arm64
#   CUDA=cu126  Volta (V100, V100S: sm_70), amd64: the last CUDA for which PyTorch has it
# The base is fixed by its digest, and every Python package by its hash (locks/, written by lock.sh).

# ghcr.io/astral-sh/uv:0.13.10
FROM ghcr.io/astral-sh/uv@sha256:a3ea1357342c1a4bf9a0c53a3deb1b55379aefa037338d8113d5771efa01774f AS uv

# ubuntu:24.04
FROM ubuntu@sha256:168a88cc61bdd95c8f871e3903d4e0a525e340c2b28a70dadd6d1503ecc7c391
ARG CUDA=cu130
LABEL org.opencontainers.image.title="Diarization with pyannote.audio 4.2.0" \
      org.opencontainers.image.source="https://github.com/queve-ai/queve"
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 VIRTUAL_ENV=/opt/venv PATH=/opt/venv/bin:$PATH \
    UV_PYTHON_INSTALL_DIR=/opt/python UV_LINK_MODE=copy \
    HF_HOME=/models HF_HUB_DISABLE_TELEMETRY=1 PYANNOTE_METRICS_ENABLED=0 MPLCONFIGDIR=/tmp/matplotlib
COPY --from=uv /uv /usr/local/bin/uv
COPY locks /tmp/locks
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates && rm -rf /var/lib/apt/lists/* \
 && uv python install 3.12.12 && uv venv --python 3.12.12 /opt/venv \
 && uv pip install --no-cache --require-hashes --no-deps -r "/tmp/locks/${CUDA}-$(uname -m).txt" \
      --index-url "https://download.pytorch.org/whl/${CUDA}" --extra-index-url https://pypi.org/simple --index-strategy unsafe-best-match \
 && rm -r /tmp/locks /usr/local/bin/uv \
 && useradd --system --uid 10050 --create-home engine && mkdir /models && chown engine /models
WORKDIR /app
COPY server.py ./
USER engine
# No GPU at build time: that everything is there, and for which GPUs PyTorch has code.
RUN python -W ignore -c "import torch, torchaudio, server; from pyannote.audio import Pipeline; print(server.VERSION, torch.__version__, torch._C._cuda_getArchFlags())"
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=5s --start-period=300s \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=4)"]
CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8000"]
