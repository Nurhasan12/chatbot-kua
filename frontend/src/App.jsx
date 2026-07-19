import { useState, useEffect } from "react";
import "./App.css";
import { API_BASE } from "./config";
import Notification from "./components/Notification";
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
  
  // Navigation / Views: 'login' | 'register' | 'chat' | 'admin'
  const [view, setView] = useState(() => {
    const initialToken = localStorage.getItem("authToken") || "";
    const initialRole = localStorage.getItem("userRole") || "";
    if (initialToken) {
      return initialRole === "admin" ? "admin" : "chat";
    }
    return "login";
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
      await fetch(`${API_BASE}/auth/logout`, {
        method: "POST",
        headers: {
          "Authorization": `Bearer ${token}`
        }
      });
    } catch (e) {
      console.error("Logout failed", e);
    }
    setToken("");
    setUserRole("");
    setUsername("");
    setView("login");
  };

  const handleLoginSuccess = (userToken, role, name) => {
    setToken(userToken);
    setUserRole(role);
    setUsername(name);
    setView(role === "admin" ? "admin" : "chat");
  };

  const handleRegisterSuccess = () => {
    setView("login");
    showAlert("Pendaftaran sukses! Silakan login dengan akun Anda.", "success");
  };

  return (
    <>
      <Notification
        notification={notification}
        onClose={() => setNotification({ show: false, message: "", type: "success" })}
      />

      {view === "login" && (
        <Login
          onLoginSuccess={handleLoginSuccess}
          onNavigateToRegister={() => setView("register")}
          showAlert={showAlert}
        />
      )}

      {view === "register" && (
        <Register
          onRegisterSuccess={handleRegisterSuccess}
          onNavigateToLogin={() => setView("login")}
          showAlert={showAlert}
        />
      )}

      {view === "admin" && (
        <AdminPanel
          token={token}
          username={username}
          onLogout={logout}
          showAlert={showAlert}
        />
      )}

      {view === "chat" && (
        <Chatbot
          token={token}
          username={username}
          onLogout={logout}
        />
      )}
    </>
  );
}

export default App;