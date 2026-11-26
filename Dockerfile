FROM python:3.13.5-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
WORKDIR /app
COPY requirements.txt ./
COPY Kinpath_AI/requirements.txt Kinpath_AI/requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN useradd --create-home --uid 10001 kinpath && chown -R kinpath:kinpath /app
USER kinpath
EXPOSE 10000
CMD ["sh", "-c", "exec python -m uvicorn cloud_app:app --host 0.0.0.0 --port ${PORT:-10000} --workers 1 --no-access-log"]
