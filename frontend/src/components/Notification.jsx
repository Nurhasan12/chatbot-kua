export default function Notification({ notification, onClose }) {
  if (!notification || !notification.show) return null;

  return (
    <div className="custom-notification-overlay">
      <div className={`custom-notification-card ${notification.type}`}>
        <div className="notification-icon-container">
          {notification.type === "success" ? "✅" : "❌"}
        </div>
        <p className="notification-message">{notification.message}</p>
        <button
          type="button"
          className="notification-btn"
          onClick={onClose}
        >
          OK
        </button>
      </div>
    </div>
  );
}
