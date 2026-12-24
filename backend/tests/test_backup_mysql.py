import gzip
from pathlib import Path
from unittest.mock import Mock

from scripts import backup_mysql


def test_mysql_backup_uses_private_option_file_and_writes_gzip(
    monkeypatch, tmp_path
):
    monkeypatch.setenv(
        "DATABASE_URL",
        "mysql+pymysql://backup-user:p%40ssword@db.example.com:3307/construction",
    )
    monkeypatch.setenv("BACKUP_DIR", str(tmp_path))
    monkeypatch.setattr(backup_mysql.shutil, "which", lambda _command: "mysqldump")
    captured = {}

    def fake_dump(command, stdout, check):
        captured["command"] = command
        option_file = Path(command[1].split("=", 1)[1])
        captured["option_file"] = option_file
        captured["credentials"] = option_file.read_text(encoding="utf-8")
        stdout.write(b"-- test database dump\n")
        assert check is True
        return Mock(returncode=0)

    monkeypatch.setattr(backup_mysql.subprocess, "run", fake_dump)

    backup_mysql.main()

    assert "--defaults-extra-file=" in captured["command"][1]
    assert "p@ssword" in captured["credentials"]
    assert "p@ssword" not in " ".join(captured["command"])
    assert not captured["option_file"].exists()
    backup_path = next(tmp_path.glob("mysql-*.sql.gz"))
    with gzip.open(backup_path, "rb") as backup:
        assert backup.read() == b"-- test database dump\n"
