import { useState } from "react";
import { API_BASE } from "../config";

export default function Login({ onLoginSuccess, onNavigateToRegister }) {
  const [usernameInput, setUsernameInput] = useState("");
  const [passwordInput, setPasswordInput] = useState("");
  const [error, setError] = useState("");
  const [isLoading, setIsLoading] = useState(false);

  const handleSubmit = async (e) => {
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
        throw new Error(data.detail || "Login gagal.");
      }
      
      onLoginSuccess(data.token, data.role, data.username);
    } catch (err) {
      setError(err.message);
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="auth-wrapper">
      <div className="auth-card">
        <div className="auth-brand">
          <span className="auth-brand-icon">☘</span>
          <span className="auth-brand-text">SiNikah</span>
        </div>
        <h2 className="auth-title">Masuk ke Akun</h2>
        <p className="auth-subtitle">
          Silakan login untuk berkonsultasi dengan asisten SaKa
        </p>

        {error && <div className="auth-error">{error}</div>}

        <form className="auth-form" onSubmit={handleSubmit}>
          <div className="auth-group">
            <label htmlFor="username">Username</label>
            <div className="auth-input-wrapper">
              <input
                type="text"
                id="username"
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
            <label htmlFor="password">Password</label>
            <div className="auth-input-wrapper">
              <input
                type="password"
                id="password"
                className="auth-input"
                placeholder="Masukkan password"
                value={passwordInput}
                onChange={(e) => setPasswordInput(e.target.value)}
                required
              />
            </div>
          </div>

          <button type="submit" className="auth-submit-btn" disabled={isLoading}>
            {isLoading ? "Memproses..." : "Masuk"}
          </button>
        </form>

        <p className="auth-toggle-hint">
          Belum punya akun?
          <button
            className="auth-toggle-btn"
            onClick={onNavigateToRegister}
          >
            Daftar Sekarang
          </button>
        </p>

        {/* <div className="auth-note">
          💡 <strong>Akun Admin Uji Coba:</strong>
          <br />
          Username: <code>admin</code>
          <br />
          Password: <code>admin123</code>
        </div> */}
      </div>
    </div>
  );
}
