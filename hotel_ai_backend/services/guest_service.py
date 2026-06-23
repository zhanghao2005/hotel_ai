from sqlalchemy.orm import Session

from crud.guest import GuestRepository


class GuestService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = GuestRepository(db)

    def find_or_create(self, name: str, phone: str):
        return self.repo.find_or_create(name, phone)

    def find_or_create_batch(self, guests: list[dict]):
        return self.repo.find_or_create_batch(guests)

    def get_all(self):
        return self.repo.get_all()
