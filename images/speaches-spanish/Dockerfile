# Speaches 0.8.3 that says Spanish well with Kokoro. Everything else is as in the official image: README.md says what changes.
# install.py puts two modules beside kokoro-onnx and changes two calls of Speaches; it stops the build if anything is not as expected.

# ghcr.io/speaches-ai/speaches:0.8.3-cuda
FROM ghcr.io/speaches-ai/speaches@sha256:9abc6968a883e77ead9286c38a6ccf3139dcad518b783deeebb7be2ced50e972
LABEL org.opencontainers.image.title="Speaches 0.8.3, with Kokoro in Spanish" \
      org.opencontainers.image.source="https://github.com/queve-ai/queve" \
      org.opencontainers.image.licenses="MIT AND Apache-2.0 AND GPL-3.0-or-later"
COPY NOTICE /usr/share/doc/speaches-spanish/NOTICE
RUN --mount=type=bind,target=/tmp/spanish /home/ubuntu/speaches/.venv/bin/python /tmp/spanish/install.py /tmp/spanish
