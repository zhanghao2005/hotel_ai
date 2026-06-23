from sqlalchemy.orm import Session

from models import Guest
from crud.base import BaseRepository


class GuestRepository(BaseRepository[Guest]):
    def __init__(self, db: Session):
        super().__init__(Guest, db)

    def get_by_phone(self, phone: str) -> Guest | None:
        return self.db.query(Guest).filter(Guest.phone == phone).first()

    def find_or_create(self, name: str, phone: str) -> Guest:
        # 手机号为空时直接创建新宾客（phone=NULL 不触发唯一约束）
        if not phone or not phone.strip():
            guest = Guest(id=None, name=name, phone=None)
            self.db.add(guest)
            self.db.flush()
            return guest

        guest = self.get_by_phone(phone)
        if guest:
            if guest.name != name:
                guest.name = name
                self.db.flush()
            return guest
        guest = Guest(id=None, name=name, phone=phone)
        self.db.add(guest)
        self.db.flush()
        return guest

    def find_or_create_batch(self, guests: list[dict]) -> list[Guest]:
        """批量查找或创建宾客。

        Args:
            guests: [{"name": "张浩", "phone": "156xxxx"}, ...]

        Returns:
            Guest ORM 对象列表，顺序与输入一致
        """
        result: list[Guest] = []
        # 预加载所有有效手机号对应的 guest（空手机号不参与匹配）
        valid_phones = [g["phone"] for g in guests if g.get("phone") and g["phone"].strip()]
        phone_map = {}
        if valid_phones:
            existing = self.db.query(Guest).filter(Guest.phone.in_(valid_phones)).all()
            phone_map = {g.phone: g for g in existing}

        for g in guests:
            name = g["name"]
            phone = (g.get("phone") or "").strip()
            # 手机号为空时直接创建新宾客（phone=NULL 不触发唯一约束）
            if not phone:
                guest = Guest(id=None, name=name, phone=None)
                self.db.add(guest)
                self.db.flush()
                result.append(guest)
            else:
                guest = phone_map.get(phone)
                if guest:
                    if guest.name != name:
                        guest.name = name
                    result.append(guest)
                else:
                    guest = Guest(id=None, name=name, phone=phone)
                    self.db.add(guest)
                    self.db.flush()
                    phone_map[phone] = guest
                    result.append(guest)

        return result
