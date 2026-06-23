export const API_BASE = "/api";
export const TOKEN_KEY = "hotel_staff_token";
export const STAFF_KEY = "hotel_staff_info";

export const AGENT_INFO = {
  booking: { name: "预订 Agent", icon: "📋", color: "agent-booking" },
  checkin: { name: "入住 Agent", icon: "🏨", color: "agent-checkin" },
  checkout: { name: "退房 Agent", icon: "🚪", color: "agent-checkout" },
  query: { name: "咨询 Agent", icon: "💬", color: "agent-query" },
  unknown: { name: "AI 助手", icon: "🤖", color: "primary" },
};

export const ROOM_STATUS_LABELS = {
  available: "可入住",
  occupied: "已入住",
  cleaning: "清扫中",
  maintenance: "维修中",
};

export const ROOM_STATUS_COLORS = {
  available: "bg-green-500/10 text-green-400 border-green-500/30",
  occupied: "bg-blue-500/10 text-blue-400 border-blue-500/30",
  cleaning: "bg-yellow-500/10 text-yellow-400 border-yellow-500/30",
  maintenance: "bg-red-500/10 text-red-400 border-red-500/30",
};

export const BOOKING_STATUS_LABELS = {
  booked: "已预订",
  checked_in: "已入住",
  checked_out: "已退房",
  cancelled: "已取消",
};

export const BOOKING_STATUS_COLORS = {
  booked: "bg-purple-500/10 text-purple-400 border-purple-500/30",
  checked_in: "bg-green-500/10 text-green-400 border-green-500/30",
  checked_out: "bg-text-muted/10 text-text-muted border-text-muted/30",
  cancelled: "bg-red-500/10 text-red-400 border-red-500/30",
};
