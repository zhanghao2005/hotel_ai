from typing import Generic, TypeVar, Type
from uuid import UUID

from sqlalchemy.orm import Session
from db.session import Base

ModelType = TypeVar("ModelType", bound=Base)


class BaseRepository(Generic[ModelType]):
    def __init__(self, model: Type[ModelType], db: Session):
        self.model = model
        self.db = db

    def get_by_id(self, id_: UUID) -> ModelType | None:
        return self.db.query(self.model).filter(self.model.id == id_).first()

    def get_all(self):
        return self.db.query(self.model).all()

    def add(self, instance: ModelType) -> ModelType:
        self.db.add(instance)
        self.db.flush()
        return instance

    def add_all(self, instances: list[ModelType]) -> list[ModelType]:
        self.db.add_all(instances)
        self.db.flush()
        return instances
