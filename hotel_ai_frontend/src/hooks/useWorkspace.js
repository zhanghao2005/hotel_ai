import { useCallback, useEffect, useRef } from "react";
import { sendCommand, getRooms, getBookings } from "../services/api";
import {
  useWorkspaceState,
  useWorkspaceDispatch,
  addCommand,
  Actions,
} from "../store/workspaceStore";

export default function useWorkspace() {
  const { commands, rooms, bookings, loading, operationStatus } = useWorkspaceState();
  const dispatch = useWorkspaceDispatch();
  const sessionIdRef = useRef(null); // 保持会话上下文（确认流程需要）
  const loadingRef = useRef(loading); // 避免 useCallback 闭包捕获过时的 loading
  loadingRef.current = loading;

  // 首次加载数据
  useEffect(() => {
    refreshData();
  }, []);

  // WebSocket 房态实时更新
  useEffect(() => {
    const protocol = window.location.protocol === "https:" ? "wss" : "ws";
    const ws = new WebSocket(`${protocol}://${window.location.host}/api/ws/rooms`);

    ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        if (data.type === "room_update" && data.room) {
          dispatch({ type: Actions.UPDATE_ROOM, payload: data.room });
        } else if (Array.isArray(data)) {
          dispatch({ type: Actions.SET_ROOMS, payload: data });
        }
      } catch {}
    };

    ws.onclose = () => console.debug("[WS] 房态连接已关闭");
    ws.onerror = () => console.debug("[WS] 房态连接失败");

    return () => ws.close();
  }, [dispatch]);

  const refreshData = useCallback(async () => {
    try {
      const [roomsRes, bookingsRes] = await Promise.all([getRooms(), getBookings()]);
      dispatch({ type: Actions.SET_ROOMS, payload: roomsRes.data });
      dispatch({ type: Actions.SET_BOOKINGS, payload: bookingsRes.data });
    } catch {}
  }, [dispatch]);

  const send = useCallback(async (text) => {
    const trimmed = text.trim();
    if (!trimmed || loadingRef.current) return;

    dispatch({ type: Actions.SET_LOADING, payload: true });
    dispatch({ type: Actions.SET_INTENT, payload: null });

    try {
      const { data } = await sendCommand(trimmed, sessionIdRef.current);

      // 保存 session_id 用于后续请求（确认/取消需要同一会话）
      if (data.session_id) {
        sessionIdRef.current = data.session_id;
      }

      dispatch({ type: Actions.SET_INTENT, payload: data.intent });
      dispatch({ type: Actions.SET_OPERATION_STATUS, payload: data.operation_status });
      dispatch(
        addCommand(
          { content: trimmed, role: "user" },
          {
            content: data.result,
            role: "ai",
            intent: data.intent,
            needs_confirmation: data.needs_confirmation,
            confirmation_card: data.confirmation_card,
            result_card: data.result_card,
          }
        )
      );

      // 操作完成后刷新数据
      if (data.operation_status === "success") {
        refreshData();
      }
    } catch (e) {
      console.error("[Workspace] 指令执行失败:", e);
      dispatch(
        addCommand(
          { content: trimmed, role: "user" },
          { content: "系统出现了一些问题，请稍后重试。", role: "ai", error: true }
        )
      );
    } finally {
      dispatch({ type: Actions.SET_LOADING, payload: false });
    }
  }, [dispatch, refreshData]);

  return { commands, rooms, bookings, loading, operationStatus, send, refreshData };
}
