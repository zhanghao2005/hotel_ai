import axios from "axios";
import { API_BASE, TOKEN_KEY } from "../utils/constants";

const api = axios.create({
  baseURL: API_BASE,
  timeout: 30000,
  headers: { "Content-Type": "application/json" },
});

// 请求拦截器：附加 token
api.interceptors.request.use((config) => {
  const token = localStorage.getItem(TOKEN_KEY);
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// 响应拦截器
api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      localStorage.removeItem(TOKEN_KEY);
      window.location.href = "/login";
    }
    return Promise.reject(error);
  }
);

// ————— 员工认证 —————
export function sendCode(phone) {
  return api.post("/staff/send-code", { phone });
}

export function verifyCode(phone, code) {
  return api.post("/staff/verify-code", { phone, code });
}

export function logout() {
  return api.post("/staff/logout");
}

export function getStaffMe() {
  return api.get("/staff/me");
}

// ————— 前台工作台 —————
export function sendCommand(command, sessionId, idempotencyKey) {
  return api.post("/workspace/command", {
    command,
    session_id: sessionId || undefined,
    idempotency_key: idempotencyKey,
  });
}

// ————— 房间 —————
export function getRooms() {
  return api.get("/rooms");
}

export function getRoomDetail(roomNumber) {
  return api.get(`/rooms/${roomNumber}`);
}

export function getRoomBookings(roomNumber) {
  return api.get(`/rooms/${roomNumber}/bookings`);
}

// ————— 预订 —————
export function getBookings() {
  return api.get("/bookings");
}

// ————— 宾客 —————
export function getGuests() {
  return api.get("/guests");
}

// ————— 审计日志 —————
export function getAuditLogs(params) {
  return api.get("/audit", { params });
}

export default api;
