import { ROOM_STATUS_LABELS, ROOM_STATUS_COLORS } from "../../utils/constants";

export default function RoomCard({ room }) {
  const statusLabel = ROOM_STATUS_LABELS[room.status] || room.status;
  const statusColor = ROOM_STATUS_COLORS[room.status] || ROOM_STATUS_COLORS.available;

  return (
    <div className="group bg-surface-overlay rounded-xl border border-surface-border p-3 hover:border-primary/30 transition-all cursor-pointer">
      {/* 顶部: 房间号 + 状态 */}
      <div className="flex items-center justify-between mb-2">
        <div className="flex items-center gap-2">
          <span className="text-lg">🚪</span>
          <span className="font-semibold text-sm text-text-primary">
            {room.room_number}
          </span>
        </div>
        <span
          className={`text-[11px] font-medium px-2 py-0.5 rounded-full border ${statusColor}`}
        >
          {statusLabel}
        </span>
      </div>

      {/* 楼层 + 房型信息 */}
      {room.room_type && (
        <div className="space-y-1">
          <p className="text-xs text-text-secondary truncate">
            {room.room_type.name}
          </p>
          <div className="flex items-center gap-3 text-xs text-text-muted">
            {room.floor && <span>📍 {room.floor} 楼</span>}
            {room.room_type.max_occupancy && (
              <span>👤 ×{room.room_type.max_occupancy}</span>
            )}
          </div>
          {room.room_type.base_price && (
            <p className="text-xs font-medium text-primary mt-1">
              ¥{room.room_type.base_price}
              <span className="text-text-muted font-normal"> /晚</span>
            </p>
          )}
        </div>
      )}

      {/* 设施标签 */}
      {room.room_type?.amenities && (
        <div className="flex flex-wrap gap-1 mt-2">
          {Object.entries(room.room_type.amenities)
            .filter(([, v]) => v)
            .slice(0, 4)
            .map(([key]) => (
              <span
                key={key}
                className="text-[10px] px-1.5 py-0.5 rounded bg-surface-raised text-text-muted"
              >
                {key}
              </span>
            ))}
        </div>
      )}
    </div>
  );
}

export function RoomCardSkeleton() {
  return (
    <div className="bg-surface-overlay rounded-xl border border-surface-border p-3 animate-pulse">
      <div className="flex items-center justify-between mb-2">
        <div className="h-4 w-16 bg-surface-border rounded" />
        <div className="h-4 w-12 bg-surface-border rounded-full" />
      </div>
      <div className="space-y-1.5">
        <div className="h-3 w-24 bg-surface-border rounded" />
        <div className="h-3 w-20 bg-surface-border rounded" />
        <div className="h-3 w-14 bg-surface-border rounded" />
      </div>
    </div>
  );
}
