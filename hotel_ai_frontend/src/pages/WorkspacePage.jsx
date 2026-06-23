import useWorkspace from "../hooks/useWorkspace";
import WorkspaceHeader from "../components/layout/WorkspaceHeader";
import RoomPanel from "../components/workspace/RoomPanel";
import CommandChat from "../components/workspace/CommandChat";
import CommandInput from "../components/workspace/CommandInput";
import ResultPanel from "../components/workspace/ResultPanel";

export default function WorkspacePage() {
  const { loading, send } = useWorkspace();

  function handleQuickCommand(cmd) {
    send(cmd);
  }

  function handleConfirm(cmd) {
    send("确认");
  }

  function handleCancel() {
    send("取消");
  }

  return (
    <div className="h-screen flex flex-col bg-surface">
      <WorkspaceHeader />

      <div className="flex-1 flex min-h-0">
        {/* 左侧：房态面板 */}
        <RoomPanel onQuickCommand={handleQuickCommand} wsConnected={true} />

        {/* 中间：AI 操作聊天区 */}
        <div className="flex-1 flex flex-col min-w-0">
          <CommandChat loading={loading} onConfirm={handleConfirm} onCancel={handleCancel} />
          <CommandInput onSend={send} loading={loading} />
        </div>

        {/* 右侧：操作日志 */}
        <ResultPanel />
      </div>
    </div>
  );
}
