import { useState, useEffect } from "react";
import "./App.css";
import { API_BASE } from "./config";
import Notification from "./components/Notification";
import AuthModal from "./components/AuthModal";
import Login from "./pages/Login";
import Register from "./pages/Register";
import AdminPanel from "./pages/AdminPanel";
import Chatbot from "./pages/Chatbot";

function App() {
  // --- Auth Session States ---
  const [token, setToken] = useState(() => localStorage.getItem("authToken") || "");
  const [userRole, setUserRole] = useState(() => localStorage.getItem("userRole") || "");
  const [username, setUsername] = useState(() => localStorage.getItem("username") || "");
  const [notification, setNotification] = useState({ show: false, message: "", type: "success" });

  // Modal Auth State (ChatGPT style popup)
  const [authModal, setAuthModal] = useState({
    isOpen: false,
    mode: "login", // 'login' | 'register'
  });
  const [pendingMessage, setPendingMessage] = useState("");

  // Views: 'chat' | 'admin' | 'login' | 'register'
  // Default to 'chat' so non-logged-in users land directly on the ChatGPT-like chat interface
  const [view, setView] = useState(() => {
    const initialToken = localStorage.getItem("authToken") || "";
    const initialRole = localStorage.getItem("userRole") || "";
    if (initialToken && initialRole === "admin") {
      return "admin";
    }
    return "chat";
  });

  const showAlert = (message, type = "success") => {
    setNotification({ show: true, message, type });
  };

  // Sync token changes to localstorage
  useEffect(() => {
    if (token) {
      localStorage.setItem("authToken", token);
      localStorage.setItem("userRole", userRole);
      localStorage.setItem("username", username);
    } else {
      localStorage.removeItem("authToken");
      localStorage.removeItem("userRole");
      localStorage.removeItem("username");
    }
  }, [token, userRole, username]);

  const logout = async () => {
    try {
      if (token) {
        await fetch(`${API_BASE}/auth/logout`, {
          method: "POST",
          headers: {
            Authorization: `Bearer ${token}`,
          },
        });
      }
    } catch (e) {
      console.error("Logout failed", e);
    }
    setToken("");
    setUserRole("");
    setUsername("");
    setView("chat");
    showAlert("Berhasil keluar dari akun.", "info");
  };

  const handleLoginSuccess = (userToken, role, name) => {
    setToken(userToken);
    setUserRole(role);
    setUsername(name);
    setAuthModal({ isOpen: false, mode: "login" });
    if (role === "admin" && view === "admin") {
      setView("admin");
    } else {
      setView("chat");
    }
  };

  const openAuthModal = (mode = "login", promptToSave = "") => {
    if (promptToSave) {
      setPendingMessage(promptToSave);
    }
    setAuthModal({ isOpen: true, mode });
  };

  return (
    <>
      <Notification
        notification={notification}
        onClose={() => setNotification({ show: false, message: "", type: "success" })}
      />

      <AuthModal
        isOpen={authModal.isOpen}
        initialMode={authModal.mode}
        onClose={() => setAuthModal((prev) => ({ ...prev, isOpen: false }))}
        onLoginSuccess={handleLoginSuccess}
        showAlert={showAlert}
      />

      {view === "admin" && (
        <AdminPanel
          token={token}
          username={username}
          onLogout={logout}
          showAlert={showAlert}
          onNavigateChat={() => setView("chat")}
        />
      )}

      {view === "login" && (
        <Login
          onLoginSuccess={handleLoginSuccess}
          onNavigateToRegister={() => setView("register")}
          showAlert={showAlert}
        />
      )}

      {view === "register" && (
        <Register
          onRegisterSuccess={() => {
            setView("login");
            showAlert("Pendaftaran sukses! Silakan login dengan akun Anda.", "success");
          }}
          onNavigateToLogin={() => setView("login")}
          showAlert={showAlert}
        />
      )}

      {view === "chat" && (
        <Chatbot
          token={token}
          username={username}
          userRole={userRole}
          onLogout={logout}
          onOpenAuth={openAuthModal}
          pendingMessage={pendingMessage}
          clearPendingMessage={() => setPendingMessage("")}
          onNavigateAdmin={() => setView("admin")}
        />
      )}
    </>
  );
}

export default App;