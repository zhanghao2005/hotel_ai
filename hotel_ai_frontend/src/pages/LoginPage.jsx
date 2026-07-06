import { useState } from "react";
import { sendCode, verifyCode } from "../services/api";
import { useAuth } from "../context/AuthContext";

export default function LoginPage() {
  const { login } = useAuth();
  const [step, setStep] = useState("phone");
  const [phone, setPhone] = useState("");
  const [code, setCode] = useState("");
  const [sentCode, setSentCode] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function handleSendCode() {
    if (phone.length !== 11) { setError("请输入正确的手机号"); return; }
    setError("");
    setLoading(true);
    try {
      const res = await sendCode(phone);
      if (res.data.success) {
        setSentCode(res.data.code || "");
        setStep("code");
      } else {
        setError(res.data.message);
      }
    } catch {
      setError("发送失败，请稍后重试");
    } finally {
      setLoading(false);
    }
  }

  async function handleVerifyCode() {
    if (code.length !== 6) { setError("请输入6位验证码"); return; }
    setError("");
    setLoading(true);
    try {
      const res = await verifyCode(phone, code);
      if (res.data.success) {
        login(res.data.token, {
          staff_id: res.data.staff_id,
          staff_name: res.data.staff_name,
          role: res.data.role,
        });
      } else {
        setError(res.data.message);
      }
    } catch {
      setError("验证失败，请稍后重试");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="min-h-screen bg-surface flex items-center justify-center p-4">
      <div className="w-full max-w-sm">
        <div className="text-center mb-8">
          <div className="w-14 h-14 rounded-2xl bg-gradient-to-br from-primary/20 to-primary/5 flex items-center justify-center mb-4 mx-auto border border-primary/20">
            <span className="text-xl">🏨</span>
          </div>
          <h1 className="text-xl font-semibold text-text-primary">云栖智慧酒店</h1>
          <p className="text-sm text-text-secondary mt-1">AI 前台工作台</p>
        </div>

        <div className="bg-surface-raised border border-surface-border rounded-2xl p-6">
          {step === "phone" ? (
            <>
              <label className="block text-sm text-text-secondary mb-2">手机号</label>
              <input
                type="tel"
                maxLength={11}
                value={phone}
                onChange={(e) => setPhone(e.target.value.replace(/\D/g, ""))}
                onKeyDown={(e) => e.key === "Enter" && handleSendCode()}
                className="w-full bg-surface border border-surface-border rounded-xl px-4 py-3 text-sm text-text-primary placeholder:text-text-muted focus:outline-none focus:border-primary/50"
                placeholder="输入员工手机号"
                autoFocus
              />
              <button
                onClick={handleSendCode}
                disabled={loading}
                className="w-full mt-4 bg-primary text-white rounded-xl py-3 text-sm font-medium hover:opacity-90 disabled:opacity-50 transition-opacity"
              >
                {loading ? "发送中..." : "获取验证码"}
              </button>
            </>
          ) : (
            <>
              <p className="text-sm text-text-secondary mb-3">
                验证码已发送至 <span className="text-text-primary">{phone}</span>
              </p>
              {sentCode && (
                <div className="mb-3 bg-primary/5 border border-primary/20 rounded-xl px-4 py-3 text-center">
                  <span className="text-xs text-text-secondary">验证码</span>
                  <p className="text-2xl font-bold text-primary tracking-[0.3em] mt-1">{sentCode}</p>
                </div>
              )}
              <label className="block text-sm text-text-secondary mb-2">验证码</label>
              <input
                type="text"
                maxLength={6}
                value={code}
                onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))}
                onKeyDown={(e) => e.key === "Enter" && handleVerifyCode()}
                className="w-full bg-surface border border-surface-border rounded-xl px-4 py-3 text-sm text-text-primary placeholder:text-text-muted tracking-[0.5em] text-center text-lg focus:outline-none focus:border-primary/50"
                placeholder="000000"
                autoFocus
              />
              <button
                onClick={handleVerifyCode}
                disabled={loading}
                className="w-full mt-4 bg-primary text-white rounded-xl py-3 text-sm font-medium hover:opacity-90 disabled:opacity-50 transition-opacity"
              >
                {loading ? "验证中..." : "登录"}
              </button>
              <button
                onClick={() => { setStep("phone"); setError(""); }}
                className="w-full mt-2 text-xs text-text-muted hover:text-text-secondary"
              >
                返回修改手机号
              </button>
            </>
          )}

          {error && (
            <p className="mt-3 text-xs text-danger bg-danger/5 border border-danger/20 rounded-lg px-3 py-2">
              {error}
            </p>
          )}
        </div>

        <p className="text-xs text-text-muted text-center mt-6">
          云栖智慧酒店 AI 前台工作台 v1.0
        </p>
      </div>
    </div>
  );
}
