# Official v1.1.2 native ARM64 manifest; no AMD64 emulation.
FROM ghcr.io/ibm/mcp-context-forge:v1.1.2@sha256:89fef07ae5cda6f3e71f2c5d2fc3e9b003b63fd6f5f19f90912363a8afece126
ARG VCS_REF
LABEL org.opencontainers.image.source="https://github.com/edgez-ai/template-invoice-system" \
      org.opencontainers.image.revision="${VCS_REF}" \
      ai.edgez.contextforge.upstream="ddc60dad6a825646bfb149c72d9d835fac80fceb"
USER root
# v1.1.2 includes these animations in the compiled Tailwind stylesheet, but
# two native templates still reference a nonexistent standalone stylesheet.
RUN python3 -c 'from pathlib import Path; root=Path("/app/mcpgateway"); assert (root/"static/css/tailwind.min.css").stat().st_size>0; assert (root/"static/.vite/manifest.json").exists(); [(lambda p: p.write_text(p.read_text().replace("    <link rel=\"stylesheet\" href=\"{{ root_path }}/static/css/auth-animations.css\" />\n", "")))(root/"templates"/name) for name in ("admin.html", "change-password-required.html")]'
RUN mkdir -p /data && chown 10001:10001 /data && chmod 700 /data
COPY --chown=10001:10001 entrypoint.py /app/edgez-entrypoint.py
USER 10001:10001
ENV HOST=0.0.0.0 PORT=4444
ENTRYPOINT ["python3", "/app/edgez-entrypoint.py"]
CMD []
