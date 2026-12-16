"""Back up the configured database into a new output file."""

import argparse
from contextlib import closing
import os
from pathlib import Path
import sqlite3
import subprocess
from tempfile import TemporaryDirectory

from sqlalchemy.engine import make_url
from backend.core.config import settings


def backup(output, mysql_dump):
    url = make_url(settings.database_url)
    if output.exists():
        raise FileExistsError(output)
    with TemporaryDirectory(dir=output.parent) as stage:
        copy = Path(stage) / output.name
        if url.get_backend_name() == "sqlite":
            source = Path(url.database).resolve().as_uri() + "?mode=ro"
            with closing(sqlite3.connect(source, uri=True)) as db, closing(sqlite3.connect(copy)) as target:
                db.backup(target)
        else:
            command = [mysql_dump, "--single-transaction", "--no-tablespaces", "--host", url.host or "localhost",
                       "--port", str(url.port or 3306), "--user", url.username or "", "--", url.database]
            with copy.open("wb") as target:
                subprocess.run(command, stdout=target, env={**os.environ, "MYSQL_PWD": url.password or ""}, check=True)
        copy.rename(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--mysqldump", default="mysqldump")
    args = parser.parse_args()
    backup(args.output, args.mysqldump)
