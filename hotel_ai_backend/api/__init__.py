from api.rooms import router as rooms_router
from api.bookings import router as bookings_router
from api.checkin import router as checkin_router
from api.chat import router as chat_router

__all__ = ["rooms_router", "bookings_router", "checkin_router", "chat_router"]
