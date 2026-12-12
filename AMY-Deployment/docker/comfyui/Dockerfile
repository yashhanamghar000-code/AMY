# ComfyUI for a hosted AMY (GPU server). Built only by
# AMY-Deployment/environments/gpu/docker-compose.gpu.yml; never exposed publicly
# (ComfyUI has no authentication). Checkpoints are mounted, not baked in.
#
# Pin COMFYUI_REF to a released tag you have tested; the CUDA build of the base
# image must be supported by the server's NVIDIA driver.
ARG PYTORCH_IMAGE=pytorch/pytorch:2.5.1-cuda12.4-cudnn9-runtime
FROM ${PYTORCH_IMAGE}

ARG COMFYUI_REF=master
ENV PYTHONDONTWRITEBYTECODE=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends git ca-certificates \
    && apt-get clean

RUN git clone --depth 1 --branch "${COMFYUI_REF}" https://github.com/comfyanonymous/ComfyUI.git /opt/ComfyUI \
    && pip install -r /opt/ComfyUI/requirements.txt

RUN useradd --uid 10002 --create-home comfy \
    && mkdir -p /opt/ComfyUI/models/checkpoints /opt/ComfyUI/output /opt/ComfyUI/input \
       /opt/ComfyUI/temp /opt/ComfyUI/user \
    && chown -R comfy:comfy /opt/ComfyUI

USER comfy
WORKDIR /opt/ComfyUI
EXPOSE 8188

HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=5 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8188/system_stats', timeout=4)"

CMD ["python", "main.py", "--listen", "0.0.0.0", "--port", "8188", "--disable-auto-launch"]
