import { BOOKING_STATUS_LABELS, BOOKING_STATUS_COLORS } from "../../utils/constants";

export default function BookingCard({ booking }) {
  const statusLabel = BOOKING_STATUS_LABELS[booking.status] || booking.status;
  const statusColor = BOOKING_STATUS_COLORS[booking.status] || BOOKING_STATUS_COLORS.booked;

  const formatDate = (d) => {
    if (!d) return "—";
    return new Date(d).toLocaleDateString("zh-CN", {
      month: "short",
      day: "numeric",
    });
  };

  return (
    <div className="bg-surface-overlay rounded-xl border border-surface-border p-3 hover:border-primary/30 transition-all">
      <div className="flex items-center justify-between mb-2">
        <div className="flex items-center gap-2">
          <span className="text-lg">📋</span>
          <span className="text-xs text-text-muted font-mono">
            {booking.id?.slice(0, 8)}...
          </span>
        </div>
        <span
          className={`text-[11px] font-medium px-2 py-0.5 rounded-full border ${statusColor}`}
        >
          {statusLabel}
        </span>
      </div>

      <div className="space-y-1 text-xs">
        {booking.guest && (
          <p className="text-text-primary font-medium">{booking.guest.name}</p>
        )}
        <div className="flex items-center gap-3 text-text-muted">
          <span>📅 {formatDate(booking.checkin_date)}</span>
          <span>→</span>
          <span>{formatDate(booking.checkout_date)}</span>
        </div>
        {booking.total_amount > 0 && (
          <p className="text-primary font-medium">
            ¥{booking.total_amount.toFixed(2)}
          </p>
        )}
      </div>
    </div>
  );
}
