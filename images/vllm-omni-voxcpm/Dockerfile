# vLLM-Omni with voxcpm (Apache-2.0), that its stage of VoxCPM2 imports and its official image does not have, and librosa (ISC).
# voxcpm goes without its dependencies: they are those of its demo and its training, and they would move torch and transformers.
FROM vllm/vllm-omni:v0.34.0@sha256:9ebe23bf849e2cc2c0d474db6fbb964ca81ba0cee912b8c21b4bd38b5d1c0791
LABEL org.opencontainers.image.title="vLLM-Omni 0.34.0 with VoxCPM2" \
      org.opencontainers.image.source="https://github.com/queve-ai/queve" \
      org.opencontainers.image.base.name="docker.io/vllm/vllm-omni:v0.34.0"
RUN pip install --no-cache-dir --no-deps voxcpm==2.0.3 \
 && pip install --no-cache-dir librosa==1.0.1 \
 && python3 -c "from voxcpm.core import VoxCPM; import torch, transformers; print('torch', torch.__version__, 'transformers', transformers.__version__)"
