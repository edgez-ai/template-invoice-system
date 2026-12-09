ARG GATEWAY_IMAGE
ARG CONSOLE_IMAGE
FROM ${CONSOLE_IMAGE} AS console
USER root
RUN cp "$(command -v node)" /tmp/edgez-node

FROM ${GATEWAY_IMAGE}
USER root
RUN microdnf install -y --nodocs --setopt=install_weak_deps=0 libatomic libstdc++ && microdnf clean all
COPY --from=console /tmp/edgez-node /usr/local/bin/node
COPY --from=console /opt/app-root/src /opt/edgez-console
COPY --from=console /licenses/ /licenses/
COPY agent/dist/agent agent/dist/healthy agent/dist/docker-credential-portainer /opt/edgez-agent/
COPY agent/static /opt/edgez-agent/static
COPY agent/config /root/.docker/
COPY agent/LICENSE /licenses/portainer-agent-LICENSE
COPY edge/contextforge/entrypoint.py /app/edgez-entrypoint.py
COPY edge/device-agent/supervise.py edge/device-agent/unprivileged.py /opt/edgez-agent/
RUN node --version && /opt/edgez-agent/agent --help >/dev/null
ENV PATH="/opt/edgez-agent:${PATH}"
EXPOSE 9081 9443
HEALTHCHECK --interval=30s --timeout=10s --start-period=90s --retries=3 \
  CMD ["python3", "-c", "import httpx; [httpx.get(url, timeout=3).raise_for_status() for url in ('http://127.0.0.1:4446/health', 'http://127.0.0.1:3000/healthz')]"]
LABEL io.portainer.agent="true"
ENTRYPOINT ["python3", "/opt/edgez-agent/supervise.py"]
CMD []
