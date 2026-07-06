import { useState, useEffect } from "react";

export default function CommandInput({ onSend, loading }) {
  const [input, setInput] = useState("");

  useEffect(() => {
    const handler = (e) => setInput(e.detail);
    window.addEventListener("workspace:quickcmd", handler);
    return () => window.removeEventListener("workspace:quickcmd", handler);
  }, []);

  function handleSubmit() {
    const trimmed = input.trim();
    if (!trimmed || loading) return;
    onSend(trimmed);
    setInput("");
  }

  return (
    <div className="border-t border-surface-border bg-surface-raised p-3">
      <div className="flex gap-2">
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => { if (e.key === "Enter") handleSubmit(); }}
          className="flex-1 bg-surface border border-surface-border rounded-xl px-4 py-2.5 text-sm text-text-primary placeholder:text-text-muted focus:outline-none focus:border-primary/50"
          placeholder="输入前台指令，如：给张浩办理301入住"
          disabled={loading}
        />
        <button
          onClick={handleSubmit}
          disabled={loading || !input.trim()}
          className="bg-primary text-white rounded-xl px-5 py-2.5 text-sm font-medium hover:opacity-90 disabled:opacity-40 transition-opacity"
        >
          {loading ? "..." : "发送"}
        </button>
      </div>
    </div>
  );
}
