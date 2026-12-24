#!/usr/bin/env python3
"""Create a compressed, single-transaction MySQL backup."""

import gzip
import os
import shutil
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy.engine import make_url


def _option_file_value(value):
    return '"' + (
        value.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\n", "\\n")
        .replace("\r", "\\r")
    ) + '"'


def main():
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        raise RuntimeError("DATABASE_URL must be configured")
    url = make_url(database_url)
    if url.get_backend_name() != "mysql" or not url.database:
        raise RuntimeError("DATABASE_URL must point to a MySQL database")

    mysqldump = shutil.which("mysqldump")
    if not mysqldump:
        raise RuntimeError("mysqldump must be installed and available on PATH")

    backup_dir = Path(os.environ.get("BACKUP_DIR", "backups"))
    backup_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup_path = backup_dir / f"mysql-{timestamp}.sql.gz"
    temporary_backup = backup_path.with_suffix(".tmp.gz")

    with tempfile.NamedTemporaryFile(
        mode="w",
        encoding="utf-8",
        prefix="mysql-backup-",
        suffix=".cnf",
        delete=False,
    ) as option_file:
        option_file_path = Path(option_file.name)
        option_file.write("[client]\n")
        option_file.write(f"host={_option_file_value(url.host or 'localhost')}\n")
        if url.port:
            option_file.write(f"port={url.port}\n")
        if url.username:
            option_file.write(f"user={_option_file_value(url.username)}\n")
        if url.password:
            option_file.write(f"password={_option_file_value(url.password)}\n")

    try:
        if os.name != "nt":
            option_file_path.chmod(0o600)
        command = [
            mysqldump,
            f"--defaults-extra-file={option_file_path}",
            "--single-transaction",
            "--routines",
            "--triggers",
            "--events",
            "--hex-blob",
            "--databases",
            url.database,
        ]
        with gzip.open(temporary_backup, "wb") as backup:
            subprocess.run(command, stdout=backup, check=True)
        temporary_backup.replace(backup_path)
    finally:
        option_file_path.unlink(missing_ok=True)
        temporary_backup.unlink(missing_ok=True)

    print(f"Created MySQL backup: {backup_path}")


if __name__ == "__main__":
    main()
