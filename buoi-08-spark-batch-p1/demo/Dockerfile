# Image để spark-submit job CDR trên cụm (hoặc chạy độc lập).
# Base bitnami/spark đã có Spark + Java sẵn.
FROM bitnami/spark:3.5

USER root
WORKDIR /opt/cdr

# Cài dependency Python cho job (loguru). pyspark đã có trong image.
COPY pyproject.toml ./
RUN pip install --no-cache-dir loguru>=0.7

# Copy source + sample
COPY src/ ./src/
COPY sample/ ./sample/

ENV PYTHONPATH=/opt/cdr/src

# Mặc định submit toàn bộ pipeline; data sinh ở runtime (xem docker-compose).
ENTRYPOINT ["spark-submit", "--master", "local[*]", "src/cdr_batch/jobs/main.py"]
CMD ["--stage", "all"]
