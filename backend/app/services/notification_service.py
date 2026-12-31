from sqlalchemy.orm import Session


class NotificationService:
    def __init__(self, db: Session):
        self.db = db

    def send_webhook(self, order_id: int, status: str, transaction_id: int):
        # Placeholder for webhook sending logic
        # In real app, send HTTP POST to configured endpoint
        pass
