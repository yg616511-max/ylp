from app.core.db import SessionLocal
from app.core.models import Card
from app.core.security import get_current_user
from sqlalchemy.orm import Session


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


class CardService:
    def __init__(self, db: Session):
        self.db = db

    def bind_card(self, user_id: int, card_data: dict):
        # Decrypt card_number if needed
        from app.core.utils.crypto import decrypt

        decrypt(card_data["card_number"])
        card = Card(
            user_id=user_id,
            card_number=card_data["card_number"],
            type=card_data["type"],
            last4=card_data["last4"],
            expiry=card_data["expiry"],
            status=True,
        )
        self.db.add(card)
        self.db.commit()
        self.db.refresh(card)
        return card

    def list_cards(self, user_id: int):
        return (
            self.db.query(Card)
            .filter(Card.user_id == user_id, Card.status == True)
            .all()
        )

    def update_card(self, card_id: int, updates: dict):
        current_user = get_current_user()
        card = (
            self.db.query(Card)
            .filter(Card.id == card_id, Card.user_id == current_user.id)
            .first()
        )
        if card:
            for key, value in updates.items():
                setattr(card, key, value)
            self.db.commit()
            return card
        return None
