"""Database connections and catalog initialization."""

import json
from pathlib import Path
from sqlalchemy import create_engine, event, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker
from .core.config import settings
from .models import Base, Category, TrafficSign


ROOT = Path(__file__).resolve().parents[1]
url = make_url(settings.database_url)
if url.get_backend_name() == "sqlite" and url.database not in (None, "", ":memory:"):
    Path(url.database).parent.mkdir(parents=True, exist_ok=True)
engine = create_engine(url, pool_pre_ping=True)
SessionLocal = sessionmaker(engine, expire_on_commit=False)

if url.get_backend_name() == "sqlite":
    @event.listens_for(engine, "connect")
    def configure_sqlite(connection, _record):
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 5000")


CATEGORIES = {"P": ("cam", "Biển cấm"), "W": ("canh-bao", "Biển cảnh báo"), "R": ("hieu-lenh", "Biển hiệu lệnh"),
              "I": ("chi-dan", "Biển chỉ dẫn"), "S": ("bien-phu", "Biển phụ"), "DP": ("het-han-che", "Biển hết hạn chế")}


def get_db():
    with SessionLocal() as db:
        yield db


def init_database():
    Base.metadata.create_all(engine)
    classes = json.loads((ROOT / "ai/classes.json").read_text(encoding="utf-8"))
    meanings = json.loads((ROOT / "database/sign_meanings.json").read_text(encoding="utf-8"))
    with SessionLocal.begin() as db:
        categories = {row.slug: row for row in db.scalars(select(Category))}
        for slug, name in CATEGORIES.values():
            if slug not in categories:
                categories[slug] = Category(slug=slug, name=name)
                db.add(categories[slug])
        db.flush()
        known = set(db.scalars(select(TrafficSign.yolo_name)))
        for item in classes:
            if item["yolo_name"] not in known:
                slug = CATEGORIES[item["code"].split(".")[0]][0]
                db.add(TrafficSign(category_id=categories[slug].id, code=item["code"], yolo_name=item["yolo_name"],
                                   name=item["name_vi"], meaning=meanings.get(item["yolo_name"], item["name_vi"]),
                                   class_id=item["class_id"]))
