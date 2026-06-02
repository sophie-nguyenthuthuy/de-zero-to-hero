# Image dịch vụ ingest công-tơ ĐiệnLực.
FROM python:3.12-slim

# Không ghi .pyc, log không buffer (dễ xem trong docker logs).
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Cài phụ thuộc trước để tận dụng cache layer.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Mã nguồn.
COPY ingest_meters.py generate_meters.py ./

# Chạy bằng user không phải root (DataOps an toàn).
RUN useradd --create-home --uid 10001 ingest
USER ingest

# Mặc định: sinh 500 bản ghi rồi ingest (PG_HOST có thì ghi DB).
CMD ["sh", "-c", "python generate_meters.py ${BATCH_SIZE:-500} | python ingest_meters.py"]
