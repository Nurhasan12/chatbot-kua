import { useState } from "react";
import { API_BASE } from "../config";

export default function AuthModal({
  isOpen,
  initialMode = "login", // 'login' | 'register'
  onClose,
  onLoginSuccess,
  showAlert,
}) {
  const [mode, setMode] = useState(initialMode);
  const [usernameInput, setUsernameInput] = useState("");
  const [passwordInput, setPasswordInput] = useState("");
  const [confirmPasswordInput, setConfirmPasswordInput] = useState("");
  const [error, setError] = useState("");
  const [isLoading, setIsLoading] = useState(false);

  if (!isOpen) return null;

  const handleSwitchMode = (newMode) => {
    setMode(newMode);
    setError("");
  };

  const handleLoginSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setIsLoading(true);

    try {
      const res = await fetch(`${API_BASE}/auth/login`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username: usernameInput, password: passwordInput }),
      });
      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.detail || "Username atau password salah.");
      }
      showAlert(`Selamat datang kembali, ${data.username}!`, "success");
      onLoginSuccess(data.token, data.role, data.username);
      onClose();
    } catch (err) {
      setError(err.message);
    } finally {
      setIsLoading(false);
    }
  };

  const handleRegisterSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setIsLoading(true);

    if (passwordInput !== confirmPasswordInput) {
      setError("Konfirmasi password tidak cocok.");
      setIsLoading(false);
      return;
    }

    try {
      const res = await fetch(`${API_BASE}/auth/register`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username: usernameInput, password: passwordInput }),
      });
      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.detail || "Registrasi gagal.");
      }

      // Auto login after successful registration
      const loginRes = await fetch(`${API_BASE}/auth/login`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username: usernameInput, password: passwordInput }),
      });
      const loginData = await loginRes.json();
      if (loginRes.ok) {
        showAlert("Akun berhasil dibuat dan otomatis masuk!", "success");
        onLoginSuccess(loginData.token, loginData.role, loginData.username);
        onClose();
      } else {
        showAlert("Pendaftaran sukses! Silakan masuk.", "success");
        handleSwitchMode("login");
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="auth-modal-overlay" onClick={onClose}>
      <div className="auth-modal-content" onClick={(e) => e.stopPropagation()}>
        <button className="auth-modal-close-btn" onClick={onClose} title="Tutup">
          ✕
        </button>

        <div className="auth-brand">
          <span className="auth-brand-icon">☘</span>
          <span className="auth-brand-text">SiNikah</span>
        </div>

        <div className="auth-modal-tabs">
          <button
            type="button"
            className={`auth-modal-tab ${mode === "login" ? "active" : ""}`}
            onClick={() => handleSwitchMode("login")}
          >
            Masuk
          </button>
          <button
            type="button"
            className={`auth-modal-tab ${mode === "register" ? "active" : ""}`}
            onClick={() => handleSwitchMode("register")}
          >
            Daftar Akun
          </button>
        </div>

        <p className="auth-subtitle" style={{ marginBottom: "20px" }}>
          {mode === "login"
            ? "Masuk untuk mulai berkonsultasi & menyimpan riwayat obrolan"
            : "Buat akun baru untuk mengakses asisten pernikahan SaKa"}
        </p>

        {error && <div className="auth-error">{error}</div>}

        {mode === "login" ? (
          <form className="auth-form" onSubmit={handleLoginSubmit}>
            <div className="auth-group">
              <label htmlFor="modal-login-username">Username</label>
              <div className="auth-input-wrapper">
                <input
                  type="text"
                  id="modal-login-username"
                  className="auth-input"
                  placeholder="Masukkan username"
                  value={usernameInput}
                  onChange={(e) => setUsernameInput(e.target.value)}
                  required
                  autoFocus
                />
              </div>
            </div>

            <div className="auth-group">
              <label htmlFor="modal-login-password">Password</label>
              <div className="auth-input-wrapper">
                <input
                  type="password"
                  id="modal-login-password"
                  className="auth-input"
                  placeholder="Masukkan password"
                  value={passwordInput}
                  onChange={(e) => setPasswordInput(e.target.value)}
                  required
                />
              </div>
            </div>

            <button type="submit" className="auth-submit-btn" disabled={isLoading}>
              {isLoading ? "Memproses..." : "Masuk Sekarang"}
            </button>

            <p className="auth-toggle-hint">
              Belum punya akun?{" "}
              <button
                type="button"
                className="auth-toggle-btn"
                onClick={() => handleSwitchMode("register")}
              >
                Daftar Sekarang
              </button>
            </p>
          </form>
        ) : (
          <form className="auth-form" onSubmit={handleRegisterSubmit}>
            <div className="auth-group">
              <label htmlFor="modal-reg-username">Username</label>
              <div className="auth-input-wrapper">
                <input
                  type="text"
                  id="modal-reg-username"
                  className="auth-input"
                  placeholder="Pilih username"
                  value={usernameInput}
                  onChange={(e) => setUsernameInput(e.target.value)}
                  required
                  autoFocus
                />
              </div>
            </div>

            <div className="auth-group">
              <label htmlFor="modal-reg-password">Password</label>
              <div className="auth-input-wrapper">
                <input
                  type="password"
                  id="modal-reg-password"
                  className="auth-input"
                  placeholder="Minimal 6 karakter"
                  value={passwordInput}
                  onChange={(e) => setPasswordInput(e.target.value)}
                  required
                />
              </div>
            </div>

            <div className="auth-group">
              <label htmlFor="modal-reg-confirm">Konfirmasi Password</label>
              <div className="auth-input-wrapper">
                <input
                  type="password"
                  id="modal-reg-confirm"
                  className="auth-input"
                  placeholder="Ketik ulang password"
                  value={confirmPasswordInput}
                  onChange={(e) => setConfirmPasswordInput(e.target.value)}
                  required
                />
              </div>
            </div>

            <button type="submit" className="auth-submit-btn" disabled={isLoading}>
              {isLoading ? "Memproses..." : "Daftar & Masuk"}
            </button>

            <p className="auth-toggle-hint">
              Sudah memiliki akun?{" "}
              <button
                type="button"
                className="auth-toggle-btn"
                onClick={() => handleSwitchMode("login")}
              >
                Masuk di sini
              </button>
            </p>
          </form>
        )}
      </div>
    </div>
  );
}
