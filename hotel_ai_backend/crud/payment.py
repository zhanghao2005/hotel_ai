from uuid import UUID

from sqlalchemy.orm import Session

from models import Payment
from crud.base import BaseRepository


class PaymentRepository(BaseRepository[Payment]):
    def __init__(self, db: Session):
        super().__init__(Payment, db)

    def get_by_booking(self, booking_id: UUID):
        return self.db.query(Payment).filter(Payment.booking_id == booking_id).all()

    def get_by_guest(self, guest_id: UUID):
        return self.db.query(Payment).filter(Payment.guest_id == guest_id).order_by(Payment.created_at.desc()).all()

    def create(self, **kwargs) -> Payment:
        payment = Payment(id=None, **kwargs)
        self.db.add(payment)
        self.db.flush()
        return payment
