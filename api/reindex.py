"""Rebuild only missing or outdated catalog vectors."""

import argparse

from sqlalchemy import select

from ai_service import update_course_embedding
from db import SessionLocal
from models import Course
from service_error import ServiceError


def reindex() -> int:
    updated = 0
    with SessionLocal() as db:
        for course_id in db.scalars(select(Course.id).order_by(Course.id)).all():
            course = db.get(Course, course_id)
            if course:
                updated += update_course_embedding(db, course)
    return updated


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--startup", action="store_true")
    args = parser.parse_args()
    try:
        print(f"Updated embeddings: {reindex()}")
    except ServiceError as exc:
        print(f"Indexing deferred ({exc.code}). Retry with python reindex.py")
        if not args.startup:
            raise SystemExit(1)
