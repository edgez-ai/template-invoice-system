# Official v1.1.2 native ARM64 manifest; no AMD64 emulation.
FROM ghcr.io/ibm/mcp-context-forge:v1.1.2@sha256:89fef07ae5cda6f3e71f2c5d2fc3e9b003b63fd6f5f19f90912363a8afece126
ARG VCS_REF
LABEL org.opencontainers.image.source="https://github.com/edgez-ai/template-invoice-system" \
      org.opencontainers.image.revision="${VCS_REF}" \
      ai.edgez.contextforge.upstream="ddc60dad6a825646bfb149c72d9d835fac80fceb"
USER root
COPY ui-assets.py /tmp/edgez-ui-assets.py
RUN python3 /tmp/edgez-ui-assets.py && rm /tmp/edgez-ui-assets.py
COPY finance_settings_core.py /app/mcpgateway/edgez_finance_settings_core.py
COPY finance_settings.py /app/mcpgateway/edgez_finance_settings.py
COPY finance_policy_core.py /app/mcpgateway/edgez_finance_policy_core.py
COPY finance_policy.py /app/mcpgateway/edgez_finance_policy.py
COPY plugin-config.py /tmp/edgez-plugin-config.py
RUN python3 /tmp/edgez-plugin-config.py && rm /tmp/edgez-plugin-config.py
COPY audit_statistics.py /app/mcpgateway/edgez_audit.py
COPY conversations.py /app/mcpgateway/edgez_conversations.py
COPY metadata_tracing.py /app/mcpgateway/edgez_metadata_tracing.py
COPY audit-patch.py /tmp/edgez-audit-patch.py
RUN python3 /tmp/edgez-audit-patch.py && rm /tmp/edgez-audit-patch.py
COPY check-plugins.py /app/edgez-check-plugins.py
RUN mkdir -p /data && chown 10001:10001 /data && chmod 700 /data
COPY --chown=10001:10001 entrypoint.py /app/edgez-entrypoint.py
USER 10001:10001
ENV HOST=0.0.0.0 PORT=4444
ENTRYPOINT ["python3", "/app/edgez-entrypoint.py"]
CMD []
