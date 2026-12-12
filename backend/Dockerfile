FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OPENBLAS_NUM_THREADS=1 API_HOST=0.0.0.0
RUN --mount=type=bind,source=.,target=/repo,ro \
    --mount=type=secret,id=pip_cert \
    if [ -r /run/secrets/pip_cert ]; then export PIP_CERT=/run/secrets/pip_cert; fi; \
    pip install --no-cache-dir -r /repo/backend/requirements.txt && \
    mkdir -p data results/phase4 && \
    cp -r /repo/src /repo/scripts /repo/backend /repo/configs /repo/supabase . && \
    cp -r /repo/data/b_with_history data/ && \
    cp -r /repo/results/phase4/standard results/phase4/ && \
    cp -r /repo/results/phase5 results/ && \
    useradd --system --no-create-home piket
RUN chmod -R a+rX /app
USER piket
ENV PYTHONPATH=/app/src:/app
EXPOSE 8000
CMD ["python", "-m", "scripts.run_backend"]
