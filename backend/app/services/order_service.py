from app.core.db import SessionLocal
from app.core.models import Transaction
from app.core.security import get_current_user
from sqlalchemy.orm import Session


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


class OrderService:
    def __init__(self, db: Session):
        self.db = db

    def create_transaction(
        self,
        amount: float,
        currency: str = "CNY",
        card_id: int | None = None,
        wallet_id: int | None = None,
    ):
        current_user = get_current_user()
        transaction = Transaction(
            user_id=current_user.id,
            amount=amount,
            currency=currency,
            card_id=card_id,
            wallet_id=wallet_id,
            status="pending",
        )
        self.db.add(transaction)
        self.db.commit()
        self.db.refresh(transaction)
        return transaction
