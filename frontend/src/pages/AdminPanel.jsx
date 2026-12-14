/* eslint-disable react-hooks/set-state-in-effect */
import { useState, useEffect, useRef, useCallback } from "react";
import { API_BASE } from "../config";
import ScheduleManager from "../components/ScheduleManager";

export default function AdminPanel({ token, username, onLogout, showAlert, onNavigateChat }) {
  // --- Admin Dashboard States ---
  const [activeTab, setActiveTab] = useState("dataset"); // 'dataset' | 'schedules'
  const [adminStats, setAdminStats] = useState({
    total_users: 0,
    total_dataset_items: 0,
    total_schedule_couples: 0,
  });
  const [dataset, setDataset] = useState([]);
  const [datasetSearch, setDatasetSearch] = useState("");
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [editingItem, setEditingItem] = useState({ kategori: "", pertanyaan: "", jawaban: "", tags: "" });
  const [isReindexing, setIsReindexing] = useState(false);
  const [reindexMessage, setReindexMessage] = useState(
    "Sedang membangun ulang database vektor Chroma dengan data baru. Mohon tunggu beberapa detik, chatbot sedang diselaraskan."
  );

  const fileInputRef = useRef(null);

  const handleApiError = useCallback((response) => {
    if (response.status === 401) {
      onLogout();
      return true;
    }
    return false;
  }, [onLogout]);

  // ─── Admin Dashboard API Handlers ──────────────────────────────────────────
  const fetchAdminStats = useCallback(async () => {
    try {
      const res = await fetch(`${API_BASE}/admin/stats`, {
        headers: { "Authorization": `Bearer ${token}` }
      });
      if (handleApiError(res)) return;
      const data = await res.json();
      setAdminStats(data);
    } catch (e) {
      console.error("Gagal memuat statistik admin", e);
    }
  }, [token, handleApiError]);

  const fetchDataset = async () => {
    try {
      const res = await fetch(`${API_BASE}/admin/dataset`, {
        headers: { "Authorization": `Bearer ${token}` }
      });
      if (handleApiError(res)) return;
      const data = await res.json();
      setDataset(data);
    } catch (e) {
      console.error("Gagal memuat dataset", e);
    }
  };

  const handleSaveQA = async (e) => {
    e.preventDefault();
    setIsReindexing(true);
    setIsModalOpen(false);
    
    // Parse tags string to array
    const tagsArray = editingItem.tags
      ? editingItem.tags.split(",").map(t => t.trim()).filter(t => t.length > 0)
      : [];

    const payload = {
      kategori: editingItem.kategori,
      pertanyaan: editingItem.pertanyaan,
      jawaban: editingItem.jawaban,
      tags: tagsArray
    };

    try {
      let res;
      if (editingItem.id) {
        // Edit Mode
        res = await fetch(`${API_BASE}/admin/dataset/${editingItem.id}`, {
          method: "PUT",
          headers: {
            "Content-Type": "application/json",
            "Authorization": `Bearer ${token}`
          },
          body: JSON.stringify(payload)
        });
      } else {
        // Create Mode
        res = await fetch(`${API_BASE}/admin/dataset`, {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "Authorization": `Bearer ${token}`
          },
          body: JSON.stringify(payload)
        });
      }

      if (handleApiError(res)) return;
      
      if (!res.ok) {
        const errorData = await res.json();
        throw new Error(errorData.detail || "Gagal menyimpan data.");
      }

      // Re-fetch to get updated data and rebuild vectorstore success status
      await fetchDataset();
      await fetchAdminStats();
      
      showAlert(editingItem.id ? "Data tanya-jawab berhasil diperbarui!" : "Data tanya-jawab baru berhasil ditambahkan!", "success");
    } catch (err) {
      showAlert(err.message, "error");
    } finally {
      setIsReindexing(false);
      setEditingItem({ kategori: "", pertanyaan: "", jawaban: "", tags: "" });
    }
  };

  const handleDeleteQA = async (itemId) => {
    if (!window.confirm("Apakah Anda yakin ingin menghapus data tanya-jawab ini dari dataset? Chatbot akan otomatis di-reindex.")) return;
    
    setIsReindexing(true);
    try {
      const res = await fetch(`${API_BASE}/admin/dataset/${itemId}`, {
        method: "DELETE",
        headers: { "Authorization": `Bearer ${token}` }
      });
      
      if (handleApiError(res)) return;

      if (!res.ok) {
        const errorData = await res.json();
        throw new Error(errorData.detail || "Gagal menghapus data.");
      }

      await fetchDataset();
      await fetchAdminStats();
      showAlert("Data berhasil dihapus dari dataset.", "success");
    } catch (err) {
      showAlert(err.message, "error");
    } finally {
      setIsReindexing(false);
    }
  };

  const handleExcelUpload = async (e) => {
    const file = e.target.files[0];
    if (!file) return;

    setIsReindexing(true);
    const formData = new FormData();
    formData.append("file", file);

    try {
      const res = await fetch(`${API_BASE}/admin/dataset/upload`, {
        method: "POST",
        headers: {
          "Authorization": `Bearer ${token}`
        },
        body: formData
      });

      if (handleApiError(res)) return;

      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.detail || "Gagal mengunggah file Excel.");
      }

      await fetchDataset();
      await fetchAdminStats();
      showAlert(data.message, "success");
    } catch (err) {
      showAlert(err.message, "error");
    } finally {
      setIsReindexing(false);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  };

  const runDatasetAction = async ({ confirmText, loadingText, endpoint, fallbackError }) => {
    if (!window.confirm(confirmText)) return;

    setReindexMessage(loadingText);
    setIsReindexing(true);
    try {
      const res = await fetch(`${API_BASE}${endpoint}`, {
        method: "POST",
        headers: { "Authorization": `Bearer ${token}` }
      });

      if (handleApiError(res)) return;

      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.detail || fallbackError);
      }

      await fetchDataset();
      await fetchAdminStats();
      showAlert(data.message, "success");
    } catch (err) {
      showAlert(err.message, "error");
    } finally {
      setIsReindexing(false);
      setReindexMessage(
        "Sedang membangun ulang database vektor Chroma dengan data baru. Mohon tunggu beberapa detik, chatbot sedang diselaraskan."
      );
    }
  };

  const handleReindexChroma = () =>
    runDatasetAction({
      confirmText: "Sinkronkan ulang ChromaDB dari dataset saat ini (kua_qa.json)? Data QA tidak akan berubah, hanya indeks vektor yang dibangun ulang.",
      loadingText: "Sedang menyinkronkan ulang indeks vektor ChromaDB dari dataset aktif (kua_qa.json)...",
      endpoint: "/admin/dataset/reindex",
      fallbackError: "Gagal melakukan reindex ChromaDB."
    });

  const handleResetDataset = () =>
    runDatasetAction({
      confirmText: "PERINGATAN: Tindakan ini akan MENGOSONGKAN seluruh data tanya-jawab di kua_qa.json dan menghapus semua data vektor di ChromaDB.\n\nGunakan jika ingin mengulang dari awal (misal setelah salah import Excel). Lanjutkan?",
      loadingText: "Sedang mengosongkan dataset (kua_qa.json) dan menghapus seluruh data vektor di ChromaDB...",
      endpoint: "/admin/dataset/reset",
      fallbackError: "Gagal mengosongkan dataset dan ChromaDB."
    });

  const openAddModal = () => {
    setEditingItem({ kategori: "", pertanyaan: "", jawaban: "", tags: "" });
    setIsModalOpen(true);
  };

  const openEditModal = (item) => {
    setEditingItem({
      id: item.id,
      kategori: item.kategori,
      pertanyaan: item.pertanyaan,
      jawaban: item.jawaban,
      tags: item.tags ? item.tags.join(", ") : ""
    });
    setIsModalOpen(true);
  };

  // Sync token to fetch admin stats and dataset (Placed below API functions to satisfy lexical ordering)
  useEffect(() => {
    if (token) {
      fetchAdminStats();
      fetchDataset();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token]);

  // Filter dataset items based on search query
  const filteredDataset = dataset.filter((item) => {
    const q = datasetSearch.toLowerCase();
    return (
      item.kategori.toLowerCase().includes(q) ||
      item.pertanyaan.toLowerCase().includes(q) ||
      item.jawaban.toLowerCase().includes(q) ||
      (item.tags && item.tags.some(t => t.toLowerCase().includes(q)))
    );
  });

  return (
    <div className="admin-shell">
      {isReindexing && (
        <div className="admin-loading-overlay">
          <div className="admin-loading-spinner-card">
            <div className="spinner"></div>
            <p className="loading-text">Menyelaraskan Data RAG...</p>
            <p className="loading-subtext">{reindexMessage}</p>
          </div>
        </div>
      )}
      <header className="admin-topbar">
        <div className="admin-brand">
          <span className="admin-brand-icon">☘</span>
          <span className="admin-brand-text">
            SiNikah <span className="admin-badge">Admin Panel</span>
          </span>
        </div>
        <div className="admin-user-menu">
          {onNavigateChat && (
            <button
              className="admin-switch-chat-btn"
              onClick={onNavigateChat}
              style={{
                marginRight: "12px",
                padding: "8px 14px",
                borderRadius: "8px",
                border: "1px solid #22c55e",
                background: "#f0fdf4",
                color: "#16a34a",
                fontWeight: "600",
                fontSize: "0.85rem",
                cursor: "pointer",
              }}
            >
              💬 Buka Chat
            </button>
          )}
          <span className="admin-username">Administrator: <strong>{username}</strong></span>
          <button className="admin-logout-btn" onClick={onLogout}>
            Keluar
          </button>
        </div>
      </header>

      <main className="admin-container">
        {/* Statistics Section */}
        <section className="admin-metrics-grid">
          <div className="admin-metric-card">
            <div className="metric-icon-wrapper">
              👥
            </div>
            <div className="metric-info">
              <span className="metric-value">{adminStats.total_users}</span>
              <span className="metric-label">Pengguna Terdaftar</span>
            </div>
          </div>

          <div className="admin-metric-card">
            <div className="metric-icon-wrapper yellow">
              📚
            </div>
            <div className="metric-info">
              <span className="metric-value">{adminStats.total_dataset_items}</span>
              <span className="metric-label">Total Pengetahuan (Q&A)</span>
            </div>
          </div>

          <div className="admin-metric-card">
            <div className="metric-icon-wrapper blue">
              📅
            </div>
            <div className="metric-info">
              <span className="metric-value">{adminStats.total_schedule_couples ?? 0}</span>
              <span className="metric-label">Total Jadwal Nikah</span>
            </div>
          </div>
        </section>

        {/* Tab Switcher */}
        <div className="admin-tabs">
          <button
            type="button"
            className={`admin-tab-btn ${activeTab === "dataset" ? "active" : ""}`}
            onClick={() => setActiveTab("dataset")}
          >
            📚 Dataset Q&A (RAG)
          </button>
          <button
            type="button"
            className={`admin-tab-btn ${activeTab === "schedules" ? "active" : ""}`}
            onClick={() => setActiveTab("schedules")}
          >
            📅 Jadwal Nikah
          </button>
        </div>

        {/* Dataset Table Manager or Schedule Manager */}
        {activeTab === "schedules" ? (
          <ScheduleManager
            token={token}
            handleApiError={handleApiError}
            showAlert={showAlert}
            onDataChanged={fetchAdminStats}
          />
        ) : (
        <section className="dataset-manager-card">
          <div className="card-header-actions">
            <h2>Data Pengetahuan RAG (kua_qa.json)</h2>
            <div className="dataset-actions">
              <div className="search-input-wrapper">
                <span className="search-icon">🔍</span>
                <input
                  type="text"
                  placeholder="Cari pertanyaan, jawaban, atau tags..."
                  className="search-bar"
                  value={datasetSearch}
                  onChange={(e) => setDatasetSearch(e.target.value)}
                />
              </div>
              <button 
                type="button"
                className="btn-cancel" 
                onClick={() => fileInputRef.current?.click()}
                style={{ display: "flex", alignItems: "center", gap: "8px", border: "1px solid var(--border)", padding: "10px 16px" }}
                title="Unggah dataset dari file Excel (.xlsx)"
              >
                📥 Unggah Excel
              </button>
              <input
                type="file"
                ref={fileInputRef}
                onChange={handleExcelUpload}
                style={{ display: "none" }}
                accept=".xlsx,.xls"
              />
              <button
                type="button"
                className="dataset-secondary-btn"
                onClick={handleReindexChroma}
                disabled={isReindexing}
                title="Bangun ulang indeks ChromaDB dari kua_qa.json saat ini"
              >
                🔄 Reindex Chroma
              </button>
              <button
                type="button"
                className="dataset-reset-btn"
                onClick={handleResetDataset}
                disabled={isReindexing}
                title="Kosongkan seluruh dataset (kua_qa.json) dan data ChromaDB"
              >
                🗑️ Reset Dataset
              </button>
              <button className="add-dataset-btn" onClick={openAddModal}>
                ➕ Tambah Data QA
              </button>
            </div>
          </div>

          <div className="table-responsive">
            <table className="dataset-table">
              <thead>
                <tr>
                  <th className="col-id">ID</th>
                  <th className="col-category">Kategori</th>
                  <th className="col-q">Pertanyaan</th>
                  <th className="col-a">Jawaban</th>
                  <th className="col-tags">Tags</th>
                  <th className="col-actions">Aksi</th>
                </tr>
              </thead>
              <tbody>
                {filteredDataset.length > 0 ? (
                  filteredDataset.map((item) => (
                    <tr key={item.id}>
                      <td>#{item.id}</td>
                      <td>
                        <span className="badge-cat">{item.kategori}</span>
                      </td>
                      <td><strong>{item.pertanyaan}</strong></td>
                      <td>{item.jawaban}</td>
                      <td>
                        <div className="tags-container">
                          {item.tags && item.tags.map((t, idx) => (
                            <span key={idx} className="badge-tag-pill">{t}</span>
                          ))}
                        </div>
                      </td>
                      <td>
                        <div className="actions-cell">
                          <button
                            className="row-edit-btn"
                            title="Edit QA"
                            onClick={() => openEditModal(item)}
                          >
                            ✏️
                          </button>
                          <button
                            className="row-delete-btn"
                            title="Hapus QA"
                            onClick={() => handleDeleteQA(item.id)}
                          >
                            🗑️
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))
                ) : (
                  <tr>
                    <td colSpan="6" className="table-empty">
                      Tidak ada data tanya-jawab ditemukan.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </section>
        )}
      </main>

      {/* Add/Edit Modal */}
      {isModalOpen && (
        <div className="modal-overlay">
          <div className="modal-content">
            <div className="modal-header">
              <h3>{editingItem.id ? `Edit Data QA (#${editingItem.id})` : "Tambah Data QA Baru"}</h3>
              <button className="modal-close-btn" onClick={() => setIsModalOpen(false)}>×</button>
            </div>
            <form onSubmit={handleSaveQA}>
              <div className="modal-body-form">
                <div className="form-group">
                  <label htmlFor="modal-category">Kategori</label>
                  <input
                    type="text"
                    id="modal-category"
                    className="form-input"
                    placeholder="Contoh: Prosedur, Biaya, Dokumen"
                    value={editingItem.kategori}
                    onChange={(e) => setEditingItem({ ...editingItem, kategori: e.target.value })}
                    required
                  />
                </div>

                <div className="form-group">
                  <label htmlFor="modal-question">Pertanyaan</label>
                  <input
                    type="text"
                    id="modal-question"
                    className="form-input"
                    placeholder="Masukkan pertanyaan dari pengguna"
                    value={editingItem.pertanyaan}
                    onChange={(e) => setEditingItem({ ...editingItem, pertanyaan: e.target.value })}
                    required
                  />
                </div>

                <div className="form-group">
                  <label htmlFor="modal-answer">Jawaban Acuan RAG</label>
                  <textarea
                    id="modal-answer"
                    className="form-textarea"
                    placeholder="Masukkan jawaban lengkap sebagai acuan RAG"
                    value={editingItem.jawaban}
                    onChange={(e) => setEditingItem({ ...editingItem, jawaban: e.target.value })}
                    required
                  />
                </div>

                <div className="form-group">
                  <label htmlFor="modal-tags">Tags (pisahkan dengan koma)</label>
                  <input
                    type="text"
                    id="modal-tags"
                    className="form-input"
                    placeholder="Contoh: syarat, dokumen, pendaftaran"
                    value={editingItem.tags}
                    onChange={(e) => setEditingItem({ ...editingItem, tags: e.target.value })}
                  />
                </div>
              </div>
              <div className="modal-footer">
                <button type="button" className="btn-cancel" onClick={() => setIsModalOpen(false)}>
                  Batal
                </button>
                <button type="submit" className="btn-save">
                  Simpan & Reindex
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
