import { useState, useEffect } from "react";
import { getAuditLogs } from "../../services/api";

export default function ResultPanel() {
  const [logs, setLogs] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    loadLogs();
    const timer = setInterval(loadLogs, 10000);  // 10 秒轮询，减少请求频率
    return () => clearInterval(timer);
  }, []);

  async function loadLogs() {
    setLoading(true);
    setError("");
    try {
      const res = await getAuditLogs({ page_size: 10 });
      setLogs(res.data.items || []);
    } catch (e) {
      console.error("[ResultPanel] 操作日志加载失败:", e);
      setError("加载失败，点击刷新重试");
    } finally {
      setLoading(false);
    }
  }

  const actionLabels = {
    booking: "预订", checkin: "入住", checkout: "退房",
    cancel: "取消预订", room_status: "房态变更", query: "查询",
  };

  // 格式化时间显示：后端已返回上海时区字符串 (YYYY-MM-DD HH:mm:ss)
  function formatTime(timeStr) {
    if (!timeStr) return "";
    // 后端已格式化为 "2024-06-21 14:30:25"，直接显示
    return timeStr;
  }

  return (
    <div className="h-full flex flex-col bg-surface-raised border-l border-surface-border w-72">
      <div className="h-10 border-b border-surface-border flex items-center px-3 flex-shrink-0">
        <span className="text-xs font-semibold text-text-muted uppercase tracking-wider">操作日志</span>
        <button onClick={loadLogs} className="ml-auto text-[10px] text-text-muted hover:text-text-secondary">
          {loading ? "刷新中..." : "刷新"}
        </button>
      </div>

      <div className="flex-1 overflow-y-auto p-2">
        {logs.length === 0 ? (
          <p className="text-xs text-text-muted text-center py-8">
            {error || (loading ? "加载中..." : "暂无操作记录")}
          </p>
        ) : (
          <div className="space-y-1.5">
            {logs.map((log) => (
              <div key={log.id} className="bg-surface border border-surface-border rounded-lg p-2.5">
                <div className="flex items-center justify-between mb-1">
                  <span className="text-xs font-medium text-text-primary">{log.staff_name}</span>
                  <span className={`text-[10px] px-1.5 py-0.5 rounded ${log.status === "success" ? "bg-green-500/10 text-green-400" : log.status === "cancelled" ? "bg-yellow-500/10 text-yellow-400" : "bg-red-500/10 text-red-400"}`}>
                    {actionLabels[log.action] || log.action}
                  </span>
                </div>
                {log.detail && Object.keys(log.detail).length > 0 && (
                  <div className="text-[10px] text-text-muted space-y-0.5">
                    {log.detail.guest_name && <div>宾客: {log.detail.guest_name}</div>}
                    {log.detail.room_number && <div>房间: {log.detail.room_number}</div>}
                    {log.detail.room_type && <div>房型: {log.detail.room_type}</div>}
                  </div>
                )}
                <div className="text-[10px] text-text-muted mt-1">
                  {formatTime(log.created_at)}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
