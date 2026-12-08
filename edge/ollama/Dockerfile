# Last pinned Ollama series used here with a JetPack 5 CUDA backend.
FROM ollama/ollama:0.40.17@sha256:68e6e7fffe4f9bb811a3c38283294e5bb6615f1508fe2101aedc8f159dea2048 AS upstream
RUN mkdir /edgez-libs && cp -a /usr/lib/ollama/. /edgez-libs/ && \
    find /edgez-libs -mindepth 1 -maxdepth 1 -type d ! -name cuda_jetpack5 -exec rm -rf {} + && \
    test -d /edgez-libs/cuda_jetpack5

FROM ubuntu:24.04@sha256:0441d7a15b4d567b3e581c598cea45bd2f38cb2834c3b706550c8bebf075064f AS runtime
RUN apt-get update && apt-get install -y --no-install-recommends python3 ca-certificates libstdc++6 libopenblas0 && \
    rm -rf /var/lib/apt/lists/*
COPY --from=upstream /usr/bin/ollama /usr/bin/ollama
COPY --from=upstream /edgez-libs /usr/lib/ollama
ENV OLLAMA_MODELS=/opt/edgez-models OLLAMA_HOST=0.0.0.0:11434 \
    OLLAMA_NO_CLOUD=1 OLLAMA_NUM_PARALLEL=1 OLLAMA_MAX_LOADED_MODELS=1 \
    OLLAMA_MAX_QUEUE=2 OLLAMA_CONTEXT_LENGTH=2048 OLLAMA_KEEP_ALIVE=-1 \
    JETSON_JETPACK=5 OLLAMA_LLM_LIBRARY=cuda_jetpack5 \
    NVIDIA_VISIBLE_DEVICES=all NVIDIA_DRIVER_CAPABILITIES=compute,utility \
    LD_LIBRARY_PATH=/usr/local/nvidia/lib:/usr/local/nvidia/lib64:/usr/lib/ollama \
    HOME=/home/ollama
COPY model.py /opt/edgez/model.py
COPY model-lock.json /opt/edgez/model-lock.json
RUN python3 /opt/edgez/model.py package && \
    mkdir -p /home/ollama && chown 10001:10001 /home/ollama && chmod 700 /home/ollama && \
    chmod -R a-w /opt/edgez-models
COPY licenses/OLLAMA-LICENSE /usr/share/doc/edgez-policy/OLLAMA-LICENSE
RUN cp /opt/edgez-models/blobs/sha256-d18a5cc71b84bc4af394a31116bd3932b42241de70c77d2b76d69a314ec8aa12 /usr/share/doc/edgez-policy/QWEN-LICENSE
ARG VCS_REF
LABEL org.opencontainers.image.source="https://github.com/edgez-ai/template-invoice-system" \
      org.opencontainers.image.revision="${VCS_REF}" \
      ai.edgez.ollama.version="0.40.17" \
      ai.edgez.qwen.manifest="sha256:8f68893c685c3ddff2aa3fffce2aa60a30bb2da65ca488b61fff134a4d1730e7"
# Jetson R35 GPU character devices are root:video (GID 44), mode 0660.
# Keep a non-root UID and grant only that device group.
USER 10001:44
ENTRYPOINT ["python3","/opt/edgez/model.py"]
CMD ["serve"]
