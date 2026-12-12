FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY --chown=1000:1001 *.py ./
COPY --chown=1000:1001 static static
USER 1000:1001
CMD ["python","serve.py"]
COPY LICENSE ./LICENSE
LABEL org.opencontainers.image.source="https://github.com/fanluweily-sys/ProxyWatch" \
      org.opencontainers.image.licenses="MIT" \
      org.opencontainers.image.title="ProxyWatch" \
      org.opencontainers.image.description="Mihomo monitoring, failover and egress diagnostics"
EXPOSE 8787
