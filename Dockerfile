FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements-server.txt ./
RUN pip install --no-cache-dir --only-binary=:all: --require-hashes -r requirements-server.txt
COPY --chown=65532:65532 execution_lab ./execution_lab
USER 65532:65532
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=2).read()"
CMD ["waitress-serve", "--listen=0.0.0.0:8000", "--threads=4", "--call", "execution_lab.service:create_app"]
