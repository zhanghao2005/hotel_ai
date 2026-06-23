import { useState } from "react";
import { useWorkspaceState } from "../../store/workspaceStore";
import { ROOM_STATUS_LABELS, ROOM_STATUS_COLORS } from "../../utils/constants";
import { getRoomDetail, getRoomBookings } from "../../services/api";

const BOOKING_STATUS_LABELS = {
  booked: "已预订",
  checked_in: "已入住",
  checked_out: "已退房",
  cancelled: "已取消",
};

export default function RoomPanel({ onQuickCommand, wsConnected }) {
  const { rooms, bookings } = useWorkspaceState();
  const [selectedRoom, setSelectedRoom] = useState(null);
  const [queryState, setQueryState] = useState({
    type: null,       // "status" | "bookings" | null
    loading: false,
    data: null,       // API 返回的数据
    error: null,      // 错误信息
  });

  const floors = {};
  rooms.forEach((r) => {
    const floor = r.floor || Math.floor(parseInt(r.room_number) / 100);
    if (!floors[floor]) floors[floor] = [];
    floors[floor].push(r);
  });

  const sortedFloors = Object.keys(floors).sort((a, b) => a - b);

  const statusCount = { available: 0, occupied: 0, cleaning: 0, maintenance: 0 };
  rooms.forEach((r) => { if (statusCount[r.status] !== undefined) statusCount[r.status]++; });

  function findActiveBooking(roomNumber) {
    // 先从 bookings 数组查找
    const fromBookings = (bookings || []).find((b) => {
      const bStatus = b.status;
      if (bStatus !== "booked" && bStatus !== "checked_in") return false;
      const roomItems = b.room_items || [];
      return roomItems.some((ri) => ri.room?.room_number === roomNumber);
    });
    if (fromBookings) return fromBookings;

    // 从 WebSocket 推送的 room.active_guest 构建虚拟 booking
    const room = (rooms || []).find((r) => r.room_number === roomNumber);
    if (room?.active_guest?.name) {
      return {
        guest: { name: room.active_guest.name, phone: room.active_guest.phone },
        status: room.active_guest.booking_status || room.status,
        checkin_date: room.active_guest.checkin_date,
        checkout_date: room.active_guest.checkout_date,
        special_requests: room.active_guest.special_requests,
        room_items: [{ room: { room_number: roomNumber } }],
      };
    }
    return null;
  }

  function getRoomTypeInfo(room) {
    if (room.room_type && typeof room.room_type === "object") {
      return { name: room.room_type.name, price: room.room_type.base_price };
    }
    return { name: room.room_type || "—", price: null };
  }

  // 查询房态 — 直接调用 API
  async function handleQueryStatus() {
    if (!selectedRoom) return;
    const roomNumber = selectedRoom.room_number;
    setQueryState({ type: "status", loading: true, data: null, error: null });
    try {
      const { data } = await getRoomDetail(roomNumber);
      setQueryState({ type: "status", loading: false, data, error: null });
    } catch (err) {
      const msg = err.response?.data?.detail || err.message || "未知错误";
      setQueryState({ type: "status", loading: false, data: null, error: `数据库查询失败：${msg}` });
    }
  }

  // 查询预订 — 直接调用 API
  async function handleQueryBookings() {
    if (!selectedRoom) return;
    const roomNumber = selectedRoom.room_number;
    setQueryState({ type: "bookings", loading: true, data: null, error: null });
    try {
      const { data } = await getRoomBookings(roomNumber);
      setQueryState({ type: "bookings", loading: false, data, error: null });
    } catch (err) {
      const msg = err.response?.data?.detail || err.message || "未知错误";
      setQueryState({ type: "bookings", loading: false, data: null, error: `数据库查询失败：${msg}` });
    }
  }

  // 返回列表时清除查询状态
  function handleBack() {
    setSelectedRoom(null);
    setQueryState({ type: null, loading: false, data: null, error: null });
  }

  const ROOM_STATUS_COLORS_SIMPLE = {
    available: "bg-green-400",
    occupied: "bg-blue-400",
    cleaning: "bg-yellow-400",
    maintenance: "bg-red-400",
  };

  // ============================================================
  // 详情视图
  // ============================================================
  if (selectedRoom) {
    const room = selectedRoom;
    const typeInfo = getRoomTypeInfo(room);
    const activeBooking = findActiveBooking(room.room_number);
    const statusLabel = ROOM_STATUS_LABELS[room.status] || room.status;

    return (
      <div className="h-full flex flex-col bg-surface-raised border-r border-surface-border w-60">
        {/* 顶部：返回按钮 */}
        <div className="h-10 border-b border-surface-border flex items-center px-3 flex-shrink-0">
          <button
            onClick={handleBack}
            className="text-xs text-primary hover:opacity-80 flex items-center gap-1"
          >
            ← 返回列表
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-3 space-y-3">
          {/* 房间号 & 状态 */}
          <div className="text-center">
            <div className="text-2xl font-mono font-bold text-text-primary">{room.room_number}</div>
            <span className={`inline-block mt-1 text-[11px] px-2 py-0.5 rounded-full ${ROOM_STATUS_COLORS[room.status] || ""}`}>
              {statusLabel}
            </span>
          </div>

          {/* 基本信息 */}
          <div className="bg-surface border border-surface-border rounded-lg p-2.5 space-y-1.5">
            <div className="text-[10px] font-semibold text-text-muted uppercase tracking-wider">基本信息</div>
            <DetailRow label="房型" value={typeInfo.name} />
            {typeInfo.price != null && <DetailRow label="房价/晚" value={`¥${typeInfo.price}`} />}
            <DetailRow label="楼层" value={`${room.floor || Math.floor(parseInt(room.room_number) / 100)}F`} />
            <DetailRow label="状态" value={statusLabel} highlight />
          </div>

          {/* 当前宾客（来自本地缓存） */}
          {activeBooking && (
            <div className="bg-surface border border-surface-border rounded-lg p-2.5 space-y-1.5">
              <div className="text-[10px] font-semibold text-text-muted uppercase tracking-wider">当前宾客</div>
              {activeBooking.guest && (
                <DetailRow label="姓名" value={activeBooking.guest.name} />
              )}
              {activeBooking.guest?.phone && (
                <DetailRow label="电话" value={activeBooking.guest.phone} />
              )}
              {activeBooking.checkin_date && (
                <DetailRow label="入住日期" value={new Date(activeBooking.checkin_date).toLocaleDateString("zh-CN")} />
              )}
              {activeBooking.checkout_date && (
                <DetailRow label="预计退房" value={new Date(activeBooking.checkout_date).toLocaleDateString("zh-CN")} />
              )}
              {activeBooking.special_requests && (
                <DetailRow label="备注" value={activeBooking.special_requests} />
              )}
              <div className="pt-1">
                <span className={`text-[10px] px-1.5 py-0.5 rounded ${
                  activeBooking.status === "checked_in"
                    ? "bg-green-500/10 text-green-400"
                    : "bg-purple-500/10 text-purple-400"
                }`}>
                  {activeBooking.status === "checked_in" ? "已入住" : "已预订"}
                </span>
              </div>
            </div>
          )}

          {/* 无宾客时显示提示 */}
          {!activeBooking && room.status === "available" && (
            <div className="bg-green-500/5 border border-green-500/20 rounded-lg p-2.5">
              <p className="text-[10px] text-green-400 text-center py-2 font-medium">可入住</p>
            </div>
          )}

          {/* 快捷操作 — 直接调用 API */}
          <div className="space-y-1">
            <div className="text-[10px] font-semibold text-text-muted uppercase tracking-wider">快捷操作</div>
            <div className="grid grid-cols-2 gap-1">
              <button
                onClick={handleQueryStatus}
                disabled={queryState.loading}
                className="text-[10px] bg-surface-overlay border border-surface-border rounded px-2 py-1.5 text-text-secondary hover:text-text-primary hover:border-primary/30 transition-colors disabled:opacity-50"
              >
                {queryState.type === "status" && queryState.loading ? "查询中..." : "查房态"}
              </button>
              <button
                onClick={handleQueryBookings}
                disabled={queryState.loading}
                className="text-[10px] bg-surface-overlay border border-surface-border rounded px-2 py-1.5 text-text-secondary hover:text-text-primary hover:border-primary/30 transition-colors disabled:opacity-50"
              >
                {queryState.type === "bookings" && queryState.loading ? "查询中..." : "查预订"}
              </button>
            </div>
          </div>

          {/* === API 查询结果区域 === */}

          {/* 错误态 */}
          {queryState.error && (
            <div className="bg-red-500/10 border border-red-500/30 rounded-lg p-2.5">
              <div className="text-[10px] font-semibold text-red-400 mb-0.5">查询失败</div>
              <p className="text-[10px] text-red-300">{queryState.error}</p>
            </div>
          )}

          {/* 房态查询结果（来自 API） */}
          {queryState.type === "status" && queryState.data && (
            <div className="bg-surface border border-primary/30 rounded-lg p-2.5 space-y-1.5">
              <div className="text-[10px] font-semibold text-primary uppercase tracking-wider">房态详情（实时）</div>
              <DetailRow label="状态" value={ROOM_STATUS_LABELS[queryState.data.status] || queryState.data.status} highlight />
              {queryState.data.room_type && (
                <>
                  <DetailRow label="房型" value={queryState.data.room_type.name} />
                  <DetailRow label="房价/晚" value={`¥${queryState.data.room_type.base_price}`} />
                </>
              )}
              {queryState.data.active_guest ? (
                <>
                  <div className="border-t border-surface-border pt-1.5 mt-1.5">
                    <div className="text-[10px] font-semibold text-text-muted mb-1">当前宾客</div>
                    <DetailRow label="姓名" value={queryState.data.active_guest.name} />
                    {queryState.data.active_guest.phone && (
                      <DetailRow label="电话" value={queryState.data.active_guest.phone} />
                    )}
                    {queryState.data.active_guest.checkin_date && (
                      <DetailRow label="入住日期" value={new Date(queryState.data.active_guest.checkin_date).toLocaleDateString("zh-CN")} />
                    )}
                    {queryState.data.active_guest.checkout_date && (
                      <DetailRow label="预计退房" value={new Date(queryState.data.active_guest.checkout_date).toLocaleDateString("zh-CN")} />
                    )}
                  </div>
                </>
              ) : (
                <p className="text-[10px] text-text-muted py-1">该房间暂无宾客</p>
              )}
            </div>
          )}

          {/* 预订查询结果（来自 API） */}
          {queryState.type === "bookings" && queryState.data && (
            <div className="bg-surface border border-primary/30 rounded-lg p-2.5 space-y-1.5">
              <div className="text-[10px] font-semibold text-primary uppercase tracking-wider">
                预订记录（{queryState.data.total || 0}条）
              </div>
              {queryState.data.bookings && queryState.data.bookings.length > 0 ? (
                <div className="space-y-2">
                  {queryState.data.bookings.map((b) => (
                    <div key={b.booking_id} className="bg-surface-overlay border border-surface-border rounded p-2 space-y-0.5">
                      <div className="flex items-center justify-between">
                        <span className="text-[11px] font-medium text-text-primary">{b.guest_name}</span>
                        <span className={`text-[10px] px-1 py-0.5 rounded ${
                          b.status === "checked_in" ? "bg-green-500/10 text-green-400" :
                          b.status === "booked" ? "bg-purple-500/10 text-purple-400" :
                          b.status === "checked_out" ? "bg-gray-500/10 text-gray-400" :
                          "bg-red-500/10 text-red-400"
                        }`}>
                          {BOOKING_STATUS_LABELS[b.status] || b.status}
                        </span>
                      </div>
                      {b.guest_phone && <div className="text-[10px] text-text-muted">电话: {b.guest_phone}</div>}
                      {b.checkin_date && (
                        <div className="text-[10px] text-text-muted">
                          入住: {new Date(b.checkin_date).toLocaleDateString("zh-CN")}
                          {b.checkout_date && ` → 退房: ${new Date(b.checkout_date).toLocaleDateString("zh-CN")}`}
                        </div>
                      )}
                      {b.special_requests && (
                        <div className="text-[10px] text-text-muted">备注: {b.special_requests}</div>
                      )}
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-[10px] text-text-muted text-center py-2">该房间暂无预订记录</p>
              )}
            </div>
          )}
        </div>
      </div>
    );
  }

  // ============================================================
  // 列表视图
  // ============================================================
  return (
    <div className="h-full flex flex-col bg-surface-raised border-r border-surface-border w-60">
      <div className="h-10 border-b border-surface-border flex items-center px-3 flex-shrink-0">
        <span className="text-xs font-semibold text-text-muted uppercase tracking-wider">房态面板</span>
        <span className="ml-auto flex items-center gap-1">
          <span className={`w-1.5 h-1.5 rounded-full ${wsConnected ? "bg-green-400" : "bg-red-400"}`} />
          <span className="text-[10px] text-text-muted">{rooms.length}间</span>
        </span>
      </div>

      {/* 状态统计 */}
      <div className="grid grid-cols-4 gap-1 p-2 border-b border-surface-border">
        {Object.entries(statusCount).map(([status, count]) => (
          <div key={status} className="text-center">
            <span className={`inline-block w-2 h-2 rounded-full ${ROOM_STATUS_COLORS_SIMPLE[status]}`} />
            <span className="block text-[10px] text-text-muted mt-0.5">{count}</span>
          </div>
        ))}
      </div>

      {/* 按楼层分组 */}
      <div className="flex-1 overflow-y-auto p-2 space-y-3">
        {sortedFloors.map((floor) => (
          <div key={floor}>
            <div className="text-[10px] text-text-muted font-medium mb-1 px-1">
              {floor}F
            </div>
            <div className="grid grid-cols-2 gap-1">
              {floors[floor].map((room) => {
                const activeBooking = findActiveBooking(room.room_number);
                const bookingStatus = activeBooking?.status;
                const guestName = activeBooking?.guest?.name;
                const typeName = room.room_type?.name;
                const isAvailable = room.status === "available" && !activeBooking;
                return (
                  <button
                    key={room.room_number}
                    onClick={() => setSelectedRoom(room)}
                    className={`text-left rounded-lg border px-2 py-1.5 transition-colors hover:border-primary/40 ${ROOM_STATUS_COLORS[room.status] || "bg-surface border-surface-border"}`}
                    title={`${room.room_number} - ${ROOM_STATUS_LABELS[room.status] || room.status}`}
                  >
                    <div className="flex items-center justify-between">
                      <div className="text-xs font-mono text-text-primary">{room.room_number}</div>
                      {bookingStatus && (
                        <span className={`text-[9px] px-1 rounded ${
                          bookingStatus === "checked_in"
                            ? "bg-green-500/15 text-green-400"
                            : "bg-purple-500/15 text-purple-400"
                        }`}>
                          {bookingStatus === "checked_in" ? "已入住" : "已预订"}
                        </span>
                      )}
                    </div>
                    <div className="text-[10px] truncate mt-0.5">
                      {guestName || (isAvailable ? "可入住" : (typeName || ROOM_STATUS_LABELS[room.status] || room.status))}
                    </div>
                  </button>
                );
              })}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

function DetailRow({ label, value, highlight }) {
  return (
    <div className="flex justify-between text-[11px]">
      <span className="text-text-muted">{label}</span>
      <span className={`text-text-primary ${highlight ? "font-medium" : ""}`}>{value}</span>
    </div>
  );
}
