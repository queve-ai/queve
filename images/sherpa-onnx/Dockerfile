# The streaming server of sherpa-onnx 2.0.4 on NVIDIA GPUs: many people at once, with captions while they speak. Without any model.
#   CUDA=cu130  the GPUs of today, amd64 and arm64
#   CUDA=cu129  Volta (V100, V100S), amd64
# In amd64 it is the wheel of its author. For arm64 there is only one for Jetson, so it is built here, from its source.
# The bases are fixed by their digest, every Python package by its hash (locks/, written by lock.sh) and the sources by their SHA-256.
ARG CUDA=cu130

# ghcr.io/astral-sh/uv:0.13.10
FROM ghcr.io/astral-sh/uv@sha256:a3ea1357342c1a4bf9a0c53a3deb1b55379aefa037338d8113d5771efa01774f AS uv

# ubuntu:24.04
FROM ubuntu@sha256:168a88cc61bdd95c8f871e3903d4e0a525e340c2b28a70dadd6d1503ecc7c391 AS source
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl && rm -rf /var/lib/apt/lists/*
# v2.0.4
ARG COMMIT=4d40f91e0ddedf4bc7937aee5a2ca5862785a745
RUN curl -fsSL -o /tmp/source.tar.gz "https://github.com/k2-fsa/sherpa-onnx/archive/${COMMIT}.tar.gz" \
 && echo "471fe179fc14b19e7b37361c0b6db219fc3e9b739bb07d90b04c4ef7d52f0587  /tmp/source.tar.gz" | sha256sum -c - \
 && mkdir /source /server && tar -xzf /tmp/source.tar.gz -C /source --strip-components=1 && rm /tmp/source.tar.gz \
 && cp -r /source/python-api-examples/streaming_server.py /source/python-api-examples/http_server.py /source/python-api-examples/web /source/LICENSE /server/

FROM source AS wheel-amd64
RUN mkdir /wheels

FROM source AS wheel-arm64
ARG JOBS=4
RUN apt-get update && apt-get install -y --no-install-recommends python3 python3-dev python3-venv build-essential cmake git libasound2-dev
COPY --from=uv /uv /usr/local/bin/uv
COPY locks/build-aarch64.txt /tmp/build.txt
RUN python3 -m venv /opt/build && VIRTUAL_ENV=/opt/build uv pip install --no-cache --require-hashes --no-deps -r /tmp/build.txt
# The headers are those of the release of ONNX Runtime, and its libraries, with CUDA, those of its wheel. sherpa-onnx takes them along.
RUN curl -fsSL -o /tmp/ort.tgz https://github.com/microsoft/onnxruntime/releases/download/v1.32.0/onnxruntime-linux-aarch64-1.32.0.tgz \
 && echo "81a46251dd90da4122f4b9ceb4433f836fbc79ee1eddffca7c09033af81a1939  /tmp/ort.tgz" | sha256sum -c - \
 && mkdir -p /opt/ort/lib && tar -xzf /tmp/ort.tgz -C /opt/ort --strip-components=1 --wildcards '*/include/*' \
 && cp /opt/build/lib/python3.12/site-packages/onnxruntime/capi/libonnxruntime*.so* /opt/ort/lib/ \
 && cd /opt/ort/lib && mv libonnxruntime.so.1.32.0 libonnxruntime.so.1 && ln -s libonnxruntime.so.1 libonnxruntime.so
RUN cd /source && SHERPA_ONNXRUNTIME_INCLUDE_DIR=/opt/ort/include SHERPA_ONNXRUNTIME_LIB_DIR=/opt/ort/lib \
      SHERPA_ONNX_CMAKE_ARGS="-DCMAKE_BUILD_TYPE=Release -DSHERPA_ONNX_ENABLE_GPU=ON -DSHERPA_ONNX_ENABLE_BINARY=OFF" \
      SHERPA_ONNX_MAKE_ARGS="-j${JOBS}" /opt/build/bin/python setup.py bdist_wheel --dist-dir /wheels > /tmp/build.log 2>&1 \
 || { tail -n 60 /tmp/build.log; exit 1; }

FROM wheel-${TARGETARCH} AS wheel

# ubuntu:24.04
FROM ubuntu@sha256:168a88cc61bdd95c8f871e3903d4e0a525e340c2b28a70dadd6d1503ecc7c391
ARG CUDA
LABEL org.opencontainers.image.title="sherpa-onnx 2.0.4, streaming server" \
      org.opencontainers.image.source="https://github.com/queve-ai/queve"
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 VIRTUAL_ENV=/opt/venv PATH=/opt/venv/bin:$PATH \
    HF_HUB_DISABLE_TELEMETRY=1 HF_HOME=/models/.huggingface
COPY --from=uv /uv /usr/local/bin/uv
COPY --from=wheel /wheels /tmp/wheels
COPY locks /tmp/locks
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates python3 python3-venv libasound2t64 && rm -rf /var/lib/apt/lists/* \
 && python3 -m venv --without-pip /opt/venv \
 && uv pip install --no-cache --require-hashes --no-deps -r "/tmp/locks/${CUDA}-$(uname -m).txt" \
 && for wheel in /tmp/wheels/*.whl; do [ ! -e "$wheel" ] || uv pip install --no-cache --no-deps "$wheel"; done \
 && ls -d /opt/venv/lib/python3.12/site-packages/nvidia/*/lib > /etc/ld.so.conf.d/nvidia.conf && ldconfig \
 && rm -r /tmp/locks /tmp/wheels /usr/local/bin/uv \
 && useradd --system --uid 10050 --create-home engine && mkdir /models && chown engine /models
WORKDIR /app
COPY --from=source /server ./sherpa
COPY start.py ./
USER engine
# No GPU at build time: that it loads, and that nothing of its CUDA provider is missing but the driver, which comes from outside.
RUN python -c "import numpy, sherpa_onnx, websockets, huggingface_hub; print(sherpa_onnx.__file__)" \
 && provider="$(find /opt/venv -name libonnxruntime_providers_cuda.so | head -n 1)" && test -n "$provider" \
 && ! ldd "$provider" | grep "not found" | grep -v libcuda.so.1
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=5s --start-period=300s \
  CMD ["python", "-c", "import socket; socket.create_connection(('127.0.0.1', 8000), 4)"]
ENTRYPOINT ["python", "start.py"]
CMD ["--max-batch-size", "64", "--max-wait-ms", "5", "--max-active-connections", "512"]
