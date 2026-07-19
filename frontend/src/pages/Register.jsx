import { useState } from "react";
import { API_BASE } from "../config";

export default function Register({ onRegisterSuccess, onNavigateToLogin }) {
  const [usernameInput, setUsernameInput] = useState("");
  const [passwordInput, setPasswordInput] = useState("");
  const [confirmPasswordInput, setConfirmPasswordInput] = useState("");
  const [error, setError] = useState("");
  const [isLoading, setIsLoading] = useState(false);

  const handleSubmit = async (e) => {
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
      
      onRegisterSuccess();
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
        <h2 className="auth-title">Daftar Akun Baru</h2>
        <p className="auth-subtitle">
          Lengkapi data untuk membuat akun konsultasi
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

          <div className="auth-group">
            <label htmlFor="confirm-password">Konfirmasi Password</label>
            <div className="auth-input-wrapper">
              <input
                type="password"
                id="confirm-password"
                className="auth-input"
                placeholder="Ketik ulang password"
                value={confirmPasswordInput}
                onChange={(e) => setConfirmPasswordInput(e.target.value)}
                required
              />
            </div>
          </div>

          <button type="submit" className="auth-submit-btn" disabled={isLoading}>
            {isLoading ? "Memproses..." : "Daftar"}
          </button>
        </form>

        <p className="auth-toggle-hint">
          Sudah memiliki akun?
          <button
            className="auth-toggle-btn"
            onClick={onNavigateToLogin}
          >
            Masuk di sini
          </button>
        </p>
      </div>
    </div>
  );
}
