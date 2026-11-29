FROM postgres:18
RUN apt-get update && apt-get install -y --no-install-recommends python3 python3-boto3 ca-certificates && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY backup.py /app/backup.py
CMD ["python3", "/app/backup.py"]
