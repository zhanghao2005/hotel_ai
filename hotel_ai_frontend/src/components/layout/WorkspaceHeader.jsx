import { useAuth } from "../../context/AuthContext";

export default function WorkspaceHeader() {
  const { staff, logout } = useAuth();

  return (
    <header className="h-14 border-b border-surface-border bg-surface-raised flex items-center justify-between px-4 flex-shrink-0">
      <div className="flex items-center gap-2">
        <div className="w-7 h-7 rounded-lg bg-gradient-to-br from-primary/20 to-primary/5 flex items-center justify-center border border-primary/20">
          <span className="text-sm">🏨</span>
        </div>
        <span className="text-sm font-semibold text-text-primary">AI 前台工作台</span>
      </div>

      <div className="flex items-center gap-3">
        <span className="text-xs text-text-secondary">
          {staff?.staff_name} · {staff?.role === "admin" ? "管理员" : staff?.role === "front_desk" ? "前台" : "客房"}
        </span>
        <button
          onClick={logout}
          className="text-xs text-text-muted hover:text-danger transition-colors px-2 py-1"
        >
          退出
        </button>
      </div>
    </header>
  );
}
