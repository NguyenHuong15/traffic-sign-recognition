"""Database connections and catalog initialization."""

import json
from pathlib import Path
from sqlalchemy import create_engine, event, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker
from ai.image_signs import STOP_CODE, STOP_NAME
from ai.inference import EXPANSION_WEIGHTS, expansion_catalog
from ai.photo_signs import PHOTO_SIGN_NAMES
from .core.config import settings
from .models import Base, Category, TrafficSign


ROOT = Path(__file__).resolve().parents[1]
raw_url = settings.database_url
if raw_url.startswith("postgres://"):
    raw_url = "postgresql+psycopg://" + raw_url[len("postgres://"):]
elif raw_url.startswith("postgresql://"):
    raw_url = "postgresql+psycopg://" + raw_url[len("postgresql://"):]
url = make_url(raw_url)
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
CATEGORY_ALIASES = {"B": "cam", "Camera": "chi-dan"}


def category_slug_for(code: str) -> str:
    prefix = code.split(".")[0]
    if prefix in CATEGORIES:
        return CATEGORIES[prefix][0]
    return CATEGORY_ALIASES.get(prefix, "chi-dan")


def get_db():
    with SessionLocal() as db:
        yield db


def init_database():
    Base.metadata.create_all(engine)
    catalog = json.loads((ROOT / "ai/classes.json").read_text(encoding="utf-8"))
    full_path = ROOT / "ai/full_classes.json"
    if full_path.is_file():
        catalog.extend({**row, "class_id": None} for row in json.loads(full_path.read_text(encoding="utf-8")))
    catalog.append({"code": STOP_CODE, "yolo_name": STOP_CODE, "name_vi": STOP_NAME, "class_id": None})
    catalog.extend({"code": code, "yolo_name": code, "name_vi": name, "class_id": None}
                   for code, name in PHOTO_SIGN_NAMES.items())
    if EXPANSION_WEIGHTS.is_file():
        catalog.extend({**row, "class_id": None} for row in expansion_catalog().values())
    meanings = json.loads((ROOT / "database/sign_meanings.json").read_text(encoding="utf-8"))
    with SessionLocal.begin() as db:
        categories = {row.slug: row for row in db.scalars(select(Category))}
        for slug, name in CATEGORIES.values():
            if slug not in categories:
                categories[slug] = Category(slug=slug, name=name)
                db.add(categories[slug])
        db.flush()
        known = set(db.scalars(select(TrafficSign.yolo_name)))
        for item in catalog:
            if item["yolo_name"] not in known:
                slug = category_slug_for(item["code"])
                db.add(TrafficSign(category_id=categories[slug].id, code=item["code"], yolo_name=item["yolo_name"],
                                   name=item["name_vi"], meaning=meanings.get(item["yolo_name"], item["name_vi"]),
                                   class_id=item["class_id"]))
                known.add(item["yolo_name"])
