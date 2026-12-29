# vLLM with the packages that it needs to read audio, that its official image does not have: soundfile (BSD-3-Clause), librosa (ISC) and
# soxr (LGPL-2.1-or-later). Nothing else changes: its entrypoint and its options are those of the official one.
FROM vllm/vllm-openai:v0.35.0@sha256:626d4b152473e627bf5e90e91e4e37a654e9e3701c27926e89acec55a6cc3c56
LABEL org.opencontainers.image.title="vLLM 0.35.0 with audio" \
      org.opencontainers.image.source="https://github.com/queve-ai/queve" \
      org.opencontainers.image.base.name="docker.io/vllm/vllm-openai:v0.35.0"
COPY requirements.txt /opt/queve/requirements.txt
# What the base already has does not move: the constraints are its own packages.
RUN pip freeze --all 2>/dev/null | grep -E '^[A-Za-z0-9._-]+==' > /tmp/base.txt \
 && pip install --no-cache-dir -r /opt/queve/requirements.txt -c /tmp/base.txt \
 && rm /tmp/base.txt \
 && python3 -c "import io, librosa, numpy, soundfile, soxr, vllm; b = io.BytesIO(); soundfile.write(b, numpy.zeros(8000), 8000, format='WAV'); b.seek(0); print(vllm.__version__, librosa.load(b, sr=16000)[0].shape)"
