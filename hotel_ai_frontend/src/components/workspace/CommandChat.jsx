import { useRef, useEffect } from "react";
import { useWorkspaceState } from "../../store/workspaceStore";
import ConfirmDialog from "./ConfirmDialog";

function SkeletonBubble() {
  return (
    <div className="flex gap-2 animate-pulse py-3">
      <div className="w-6 h-6 rounded-full bg-surface-overlay flex-shrink-0" />
      <div className="space-y-2 flex-1">
        <div className="h-3 bg-surface-overlay rounded w-16" />
        <div className="h-4 bg-surface-overlay rounded w-3/4" />
        <div className="h-4 bg-surface-overlay rounded w-1/2" />
      </div>
    </div>
  );
}

export default function CommandChat({ loading, onConfirm, onCancel }) {
  const { commands } = useWorkspaceState();
  const bottomRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [commands, loading]);

  return (
    <div className="flex-1 overflow-y-auto p-4 space-y-2">
      {commands.length === 0 ? (
        <div className="flex flex-col items-center justify-center h-full text-center">
          <div className="w-12 h-12 rounded-xl bg-gradient-to-br from-primary/20 to-primary/5 flex items-center justify-center mb-3 border border-primary/20">
            <span className="text-lg">💬</span>
          </div>
          <h3 className="text-sm font-medium text-text-primary mb-1">AI 前台工作台</h3>
          <p className="text-xs text-text-secondary max-w-xs">
            输入自然语言指令，如"给张浩办理301入住"、"查房态"、"退掉302"
          </p>
          <div className="mt-4 grid grid-cols-2 gap-2">
            {["查房态", "给张浩办301入住", "退掉302", "查301详情"].map((cmd) => (
              <button
                key={cmd}
                onClick={() => {
                  const e = new CustomEvent("workspace:quickcmd", { detail: cmd });
                  window.dispatchEvent(e);
                }}
                className="text-xs bg-surface-overlay border border-surface-border rounded-lg px-3 py-1.5 text-text-secondary hover:text-text-primary hover:border-primary/30 transition-colors"
              >
                {cmd}
              </button>
            ))}
          </div>
        </div>
      ) : (
        commands.map((cmd) => (
          <div key={cmd.id} className="space-y-3">
            {/* 用户指令 */}
            <div className="flex gap-2 justify-end">
              <div className="bg-primary/15 text-text-primary rounded-2xl rounded-tr-md px-3 py-2 text-sm max-w-[85%]">
                {cmd.user.content}
              </div>
              <div className="w-6 h-6 rounded-full bg-primary/20 flex items-center justify-center text-xs flex-shrink-0 mt-1">
                👤
              </div>
            </div>

            {/* AI 响应 */}
            {cmd.ai && (
              <div className="flex gap-2">
                <div className="w-6 h-6 rounded-full bg-surface-overlay flex items-center justify-center text-xs flex-shrink-0 mt-1">
                  🤖
                </div>
                <div className="bg-surface-overlay border border-surface-border rounded-2xl rounded-tl-md px-3 py-2 text-sm text-text-primary max-w-[85%]">
                  <p className="whitespace-pre-wrap">{cmd.ai.content}</p>

                  {/* 确认按钮 */}
                  {cmd.ai.needs_confirmation && (
                    <ConfirmDialog
                      card={cmd.ai.confirmation_card}
                      message={cmd.ai.content}
                      onConfirm={() => onConfirm?.(cmd)}
                      onCancel={() => onCancel?.(cmd)}
                    />
                  )}

                  {/* 结果卡片 */}
                  {cmd.ai.result_card?.status && (
                    <div className={`mt-2 rounded-lg border p-2.5 ${
                      cmd.ai.result_card.status === "success"
                        ? "border-green-500/30 bg-green-500/5"
                        : "border-red-500/30 bg-red-500/5"
                    }`}>
                      <div className="text-xs font-medium mb-1.5 text-text-primary">
                        {cmd.ai.result_card.title || "操作结果"}
                      </div>
                      {cmd.ai.result_card.fields?.map((f, i) => (
                        <div key={i} className="flex justify-between text-xs py-0.5">
                          <span className="text-text-muted">{f.label}</span>
                          <span className="text-text-primary font-medium">{f.value}</span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            )}
          </div>
        ))
      )}

      {loading && <SkeletonBubble />}
      <div ref={bottomRef} />
    </div>
  );
}
