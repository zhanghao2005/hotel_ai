export default function ConfirmDialog({ card, message, onConfirm, onCancel }) {
  return (
    <div className="mt-2 p-3 bg-yellow-500/5 border border-yellow-500/20 rounded-xl">
      <p className="text-xs text-text-secondary mb-2">⚠️ {message}</p>
      {card?.fields?.length > 0 && (
        <div className="mb-3 space-y-1">
          {card.fields.map((f, i) => (
            <div key={i} className="flex justify-between text-xs">
              <span className="text-text-muted">{f.label}</span>
              <span className="text-text-primary font-medium">{f.value}</span>
            </div>
          ))}
        </div>
      )}
      <div className="flex gap-2">
        <button
          onClick={onConfirm}
          className="flex-1 bg-primary text-white rounded-lg py-1.5 text-xs font-medium hover:opacity-90 transition-opacity"
        >
          确认
        </button>
        <button
          onClick={onCancel}
          className="flex-1 bg-surface border border-surface-border text-text-secondary rounded-lg py-1.5 text-xs hover:bg-surface-hover transition-colors"
        >
          取消
        </button>
      </div>
    </div>
  );
}
