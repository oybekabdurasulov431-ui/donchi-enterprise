"""Read-only PostgreSQL dump to private S3 bucket. Intended for Railway cron job."""
import datetime
import os
import subprocess
import tempfile
from pathlib import Path

import boto3
from botocore.config import Config


def main():
    required = (
        "DATABASE_URL", "S3_ENDPOINT", "S3_BUCKET",
        "S3_ACCESS_KEY_ID", "S3_SECRET_ACCESS_KEY", "S3_REGION",
    )
    missing = [key for key in required if not os.environ.get(key)]
    if missing:
        raise RuntimeError("Missing required variable(s): " + ", ".join(missing))

    timestamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    name = f"mezon-postgres-{timestamp}.dump"
    key = f"postgres/daily/{name}"

    with tempfile.TemporaryDirectory(prefix="mezon-backup-") as directory:
        output = Path(directory) / name
        env = os.environ.copy()
        env.setdefault("PGCONNECT_TIMEOUT", "20")
        # Never include credentials in logging or command output.
        result = subprocess.run(
            ["pg_dump", "--format=custom", "--no-password",
             "--dbname", env["DATABASE_URL"], "--file", str(output)],
            env=env, capture_output=True, text=True,
        )
        if result.returncode != 0:
            raise RuntimeError("pg_dump failed. Check PostgreSQL network access and credentials.")

        if not output.is_file() or output.stat().st_size < 100:
            raise RuntimeError("Backup file is missing or unexpectedly small.")

        verification = subprocess.run(
            ["pg_restore", "--list", str(output)],
            capture_output=True, text=True,
        )
        if verification.returncode != 0 or "TABLE DATA" not in verification.stdout:
            raise RuntimeError("pg_restore validation failed or archive has no table data entries.")

        client = boto3.client(
            "s3",
            endpoint_url=env["S3_ENDPOINT"],
            region_name=env["S3_REGION"],
            aws_access_key_id=env["S3_ACCESS_KEY_ID"],
            aws_secret_access_key=env["S3_SECRET_ACCESS_KEY"],
            config=Config(s3={"addressing_style": "virtual"}, retries={"max_attempts": 3}),
        )
        client.upload_file(str(output), env["S3_BUCKET"], key)
        remote = client.head_object(Bucket=env["S3_BUCKET"], Key=key)
        if int(remote.get("ContentLength", -1)) != output.stat().st_size:
            raise RuntimeError("Uploaded backup size mismatch.")

        print(f"BACKUP_OK key={key} bytes={output.stat().st_size} UTC={timestamp}")


if __name__ == "__main__":
    main()
