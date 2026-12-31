from app.core.db import SessionLocal
from sqlalchemy.orm import Session


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


class ConfigService:
    def __init__(self, db: Session):
        self.db = db

    def set_receive_address(self, address: str):
        # In real app, store in config table or env var
        # config = Config(key="receive_address", value=address)
        # self.db.merge(config)
        # self.db.commit()
        return address
