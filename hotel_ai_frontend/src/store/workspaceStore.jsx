import { createContext, useContext, useReducer } from "react";

const initialState = {
  commands: [],         // 指令历史: [{id, user, ai, timestamp}]
  rooms: [],            // 房间列表
  bookings: [],         // 预订列表
  auditLogs: [],        // 审计日志
  loading: false,       // 加载状态
  operationStatus: "idle",  // idle/extracting/awaiting_confirm/executing/success/failed
  activeIntent: null,   // 当前活跃意图
};

const Actions = {
  ADD_COMMAND: "ADD_COMMAND",
  SET_LOADING: "SET_LOADING",
  SET_ROOMS: "SET_ROOMS",
  UPDATE_ROOM: "UPDATE_ROOM",
  SET_BOOKINGS: "SET_BOOKINGS",
  SET_AUDIT_LOGS: "SET_AUDIT_LOGS",
  SET_OPERATION_STATUS: "SET_OPERATION_STATUS",
  SET_INTENT: "SET_INTENT",
  CLEAR_COMMANDS: "CLEAR_COMMANDS",
};

function workspaceReducer(state, action) {
  switch (action.type) {
    case Actions.ADD_COMMAND:
      return { ...state, commands: [...state.commands, action.payload] };

    case Actions.SET_LOADING:
      return { ...state, loading: action.payload };

    case Actions.SET_ROOMS:
      return { ...state, rooms: action.payload };

    case Actions.UPDATE_ROOM: {
      const updated = action.payload;
      return {
        ...state,
        rooms: state.rooms.map((r) => (r.room_number === updated.room_number ? { ...r, ...updated } : r)),
      };
    }

    case Actions.SET_BOOKINGS:
      return { ...state, bookings: action.payload };

    case Actions.SET_AUDIT_LOGS:
      return { ...state, auditLogs: action.payload };

    case Actions.SET_OPERATION_STATUS:
      return { ...state, operationStatus: action.payload };

    case Actions.SET_INTENT:
      return { ...state, activeIntent: action.payload };

    case Actions.CLEAR_COMMANDS:
      return { ...state, commands: [] };

    default:
      return state;
  }
}

const WorkspaceContext = createContext(null);
const WorkspaceDispatch = createContext(null);

export function WorkspaceProvider({ children }) {
  const [state, dispatch] = useReducer(workspaceReducer, initialState);
  return (
    <WorkspaceContext.Provider value={state}>
      <WorkspaceDispatch.Provider value={dispatch}>{children}</WorkspaceDispatch.Provider>
    </WorkspaceContext.Provider>
  );
}

export function useWorkspaceState() {
  return useContext(WorkspaceContext);
}

export function useWorkspaceDispatch() {
  return useContext(WorkspaceDispatch);
}

// Action Creators
export function addCommand(user, ai) {
  return {
    type: Actions.ADD_COMMAND,
    payload: { id: crypto.randomUUID(), user, ai, timestamp: Date.now() },
  };
}

export { Actions };
