import { useState, useEffect, useRef, useCallback } from "react";
import { API_BASE } from "../config";

const FILTER_OPTIONS = [
  { key: "all", label: "Semua Hari" },
  { key: "booked", label: "Ada Jadwal" },
  { key: "empty", label: "Kosong (0)" },
  { key: "no_data", label: "Tidak Ada Data" },
];

const STATUS_BADGE_CLASS = {
  "ADA JADWAL": "status-badge-tersedia",
  KOSONG: "status-badge-kosong",
  "TIDAK ADA DATA": "status-badge-libur",
};

export default function ScheduleManager({ token, handleApiError, showAlert, onDataChanged }) {
  const [scheduleData, setScheduleData] = useState(null);
  const [selectedMonth, setSelectedMonth] = useState("");
  const [filterMode, setFilterMode] = useState("all");
  const [isLoading, setIsLoading] = useState(false);
  const [editDayModal, setEditDayModal] = useState(null);

  const excelInputRef = useRef(null);

  const loadScheduleMonth = useCallback(
    async (monthParam = "") => {
      setIsLoading(true);
      try {
        const query = monthParam ? `?month=${encodeURIComponent(monthParam)}` : "";
        const res = await fetch(`${API_BASE}/admin/schedules${query}`, {
          headers: { Authorization: `Bearer ${token}` },
        });
        if (handleApiError(res)) return;
        const data = await res.json();
        if (!res.ok) {
          throw new Error(data.detail || "Gagal memuat data jadwal nikah.");
        }
        setScheduleData(data);
        setSelectedMonth(data.month);
      } catch (err) {
        showAlert(err.message, "error");
      } finally {
        setIsLoading(false);
      }
    },
    [token, handleApiError, showAlert]
  );

  useEffect(() => {
    let cancelled = false;
    async function initLoad() {
      if (!token) return;
      try {
        const res = await fetch(`${API_BASE}/admin/schedules`, {
          headers: { Authorization: `Bearer ${token}` },
        });
        if (cancelled) return;
        if (handleApiError(res)) return;
        const data = await res.json();
        if (!res.ok) {
          throw new Error(data.detail || "Gagal memuat data jadwal nikah.");
        }
        if (!cancelled) {
          setScheduleData(data);
          setSelectedMonth(data.month);
        }
      } catch (err) {
        if (!cancelled) showAlert(err.message, "error");
      }
    }
    initLoad();
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token]);

  const handleMonthChange = (newMonth) => {
    if (!newMonth) return;
    setSelectedMonth(newMonth);
    loadScheduleMonth(newMonth);
  };

  const handleUploadExcel = async (e) => {
    const files = Array.from(e.target.files || []);
    if (files.length === 0) return;

    setIsLoading(true);
    const formData = new FormData();
    files.forEach((f) => formData.append("files", f));

    try {
      const res = await fetch(`${API_BASE}/admin/schedules/upload`, {
        method: "POST",
        headers: { Authorization: `Bearer ${token}` },
        body: formData,
      });
      if (handleApiError(res)) return;
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Gagal mengunggah Excel jadwal.");

      const nextMonth = data.recommended_month || selectedMonth;
      await loadScheduleMonth(nextMonth);
      if (onDataChanged) await onDataChanged();
      showAlert(data.message, "success");
    } catch (err) {
      showAlert(err.message, "error");
    } finally {
      setIsLoading(false);
      if (excelInputRef.current) excelInputRef.current.value = "";
    }
  };

  const handleResetSchedules = async (monthOnly) => {
    const label = monthOnly
      ? `${scheduleData?.month_name || ""} ${scheduleData?.year || selectedMonth}`
      : "SELURUH BULAN";
    const confirmed = window.confirm(
      `PERINGATAN: Kosongkan seluruh data jadwal nikah untuk ${label}? Gunakan jika ingin mengganti atau menghapus hasil import sebelumnya.`
    );
    if (!confirmed) return;

    setIsLoading(true);
    try {
      const res = await fetch(`${API_BASE}/admin/schedules/reset`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({ month: monthOnly ? selectedMonth : null }),
      });
      if (handleApiError(res)) return;
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Gagal mengosongkan jadwal.");

      await loadScheduleMonth(monthOnly ? selectedMonth : "");
      if (onDataChanged) await onDataChanged();
      showAlert(data.message, "success");
    } catch (err) {
      showAlert(err.message, "error");
    } finally {
      setIsLoading(false);
    }
  };

  const openEditDayModal = (day) => {
    setEditDayModal({
      tanggal: day.tanggal,
      hari: day.hari,
      kategori_hari: day.kategori_hari,
      jumlah_jadwal: String(day.jumlah_jadwal ?? 0),
      status: day.status,
      keterangan: day.keterangan || "",
    });
  };

  const handleSaveDay = async (e) => {
    e.preventDefault();
    if (!editDayModal) return;

    const parsedCount =
      editDayModal.status === "ADA JADWAL"
        ? Math.max(1, parseInt(editDayModal.jumlah_jadwal || "1", 10) || 1)
        : 0;

    setIsLoading(true);
    try {
      const res = await fetch(`${API_BASE}/admin/schedules/day`, {
        method: "PUT",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({
          tanggal: editDayModal.tanggal,
          jumlah_jadwal: parsedCount,
          status: editDayModal.status,
          keterangan: editDayModal.keterangan,
        }),
      });
      if (handleApiError(res)) return;
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Gagal menyimpan jadwal tanggal.");

      setEditDayModal(null);
      await loadScheduleMonth(selectedMonth);
      if (onDataChanged) await onDataChanged();
      showAlert(data.message, "success");
    } catch (err) {
      showAlert(err.message, "error");
    } finally {
      setIsLoading(false);
    }
  };

  const availableMonths = scheduleData?.available_months || [];
  const days = scheduleData?.days || [];

  const filteredDays = days.filter((day) => {
    if (filterMode === "booked") return day.status === "ADA JADWAL";
    if (filterMode === "empty") return day.status === "KOSONG";
    if (filterMode === "no_data") return day.status === "TIDAK ADA DATA";
    return true;
  });

  return (
    <section className="dataset-manager-card">
      <div className="card-header-actions">
        <div>
          <h2>Jadwal Nikah ({scheduleData ? `${scheduleData.month_name} ${scheduleData.year}` : "Memuat..."})</h2>
          <p className="schedule-subtitle">
            Upload file Excel rangkuman (sheet Kalender Harian) atau Excel SIMKAH (.xlsx). Sistem membedakan tanggal Ada Jadwal, Kosong (0 jadwal), dan Belum Ada Data.
          </p>
        </div>

        <div className="dataset-actions">
          <button
            type="button"
            className="add-dataset-btn"
            onClick={() => excelInputRef.current?.click()}
            disabled={isLoading}
            title="Unggah Excel Kalender Harian atau file SIMKAH (.xlsx)"
          >
            📥 Import Excel Jadwal
          </button>
          <input
            type="file"
            ref={excelInputRef}
            onChange={handleUploadExcel}
            style={{ display: "none" }}
            accept=".xlsx"
            multiple
          />

          <button
            type="button"
            className="dataset-secondary-btn"
            onClick={() => handleResetSchedules(true)}
            disabled={isLoading || !selectedMonth}
            title="Kosongkan jadwal di bulan yang sedang dipilih"
          >
            🧹 Reset Bulan Ini
          </button>

          <button
            type="button"
            className="dataset-reset-btn"
            onClick={() => handleResetSchedules(false)}
            disabled={isLoading}
            title="Kosongkan seluruh data jadwal di semua bulan"
          >
            🗑️ Reset Semua
          </button>
        </div>
      </div>

      {/* Toolbar: Month Selector */}
      <div className="schedule-toolbar">
        <div className="schedule-month-controls">
          <label htmlFor="schedule-month-select">Pilih Bulan:</label>
          {availableMonths.length > 0 && (
            <select
              id="schedule-month-select"
              className="form-input schedule-select"
              value={availableMonths.some((m) => m.month === selectedMonth) ? selectedMonth : ""}
              onChange={(e) => handleMonthChange(e.target.value)}
            >
              <option value="" disabled>
                -- Bulan Terimport --
              </option>
              {availableMonths.map((m) => (
                <option key={m.month} value={m.month}>
                  {m.label} ({m.total_jadwal} jadwal)
                </option>
              ))}
            </select>
          )}
          <input
            type="month"
            aria-label="Pilih bulan kalender"
            className="form-input schedule-month-input"
            value={selectedMonth}
            onChange={(e) => handleMonthChange(e.target.value)}
          />
        </div>

        {scheduleData?.coverage?.min_date && scheduleData?.coverage?.max_date && (
          <div className="schedule-coverage-pill">
            Cakupan Data: <strong>{scheduleData.coverage.min_date}</strong> s/d{" "}
            <strong>{scheduleData.coverage.max_date}</strong>
          </div>
        )}
      </div>

      {/* Monthly Summary Grid */}
      {scheduleData && (
        <div className="schedule-summary-grid">
          <div className="schedule-summary-card">
            <span className="schedule-summary-label">Total Jadwal Nikah</span>
            <strong className="schedule-summary-value">{scheduleData.total_jadwal} jadwal</strong>
            <span className="schedule-summary-sub">
              {scheduleData.busiest_day
                ? `Terpadat: ${scheduleData.busiest_day.hari}, ${scheduleData.busiest_day.tanggal} (${scheduleData.busiest_day.jumlah_jadwal})`
                : "Belum ada jadwal tercatat"}
            </span>
          </div>
          <div className="schedule-summary-card">
            <span className="schedule-summary-label">Hari Ada Jadwal</span>
            <strong className="schedule-summary-value">{scheduleData.days_with_schedule} hari</strong>
            <span className="schedule-summary-sub">Dari {scheduleData.total_days} hari kalender</span>
          </div>
          <div className="schedule-summary-card">
            <span className="schedule-summary-label">Hari Kosong (0 Jadwal)</span>
            <strong className="schedule-summary-value">{scheduleData.days_empty} hari</strong>
            <span className="schedule-summary-sub">Tercatat kosong di kalender</span>
          </div>
          <div className="schedule-summary-card">
            <span className="schedule-summary-label">Belum Ada Data</span>
            <strong className="schedule-summary-value">{scheduleData.days_no_data} hari</strong>
            <span className="schedule-summary-sub">Perlu konfirmasi ke KUA</span>
          </div>
        </div>
      )}

      {/* Filter Pills */}
      <div className="schedule-filter-pills">
        {FILTER_OPTIONS.map((opt) => (
          <button
            key={opt.key}
            type="button"
            className={`schedule-pill ${filterMode === opt.key ? "active" : ""}`}
            onClick={() => setFilterMode(opt.key)}
          >
            {opt.label}
          </button>
        ))}
      </div>

      {/* Day-by-Day Table */}
      <div className="table-responsive">
        <table className="dataset-table">
          <thead>
            <tr>
              <th>Tanggal</th>
              <th>Hari</th>
              <th>Kategori Hari</th>
              <th>Jumlah Jadwal</th>
              <th>Status</th>
              <th>Keterangan</th>
              <th className="col-actions">Aksi</th>
            </tr>
          </thead>
          <tbody>
            {filteredDays.length > 0 ? (
              filteredDays.map((day) => (
                <tr key={day.tanggal}>
                  <td><strong>{day.tanggal}</strong></td>
                  <td>{day.hari}</td>
                  <td>{day.kategori_hari}</td>
                  <td><strong>{day.jumlah_jadwal}</strong></td>
                  <td>
                    <span className={`status-badge ${STATUS_BADGE_CLASS[day.status] || "status-badge-libur"}`}>
                      {day.status}
                    </span>
                  </td>
                  <td>{day.keterangan || "-"}</td>
                  <td>
                    <div className="actions-cell">
                      <button
                        type="button"
                        className="row-edit-btn"
                        title="Edit status atau jumlah jadwal tanggal ini"
                        onClick={() => openEditDayModal(day)}
                      >
                        ✏️
                      </button>
                    </div>
                  </td>
                </tr>
              ))
            ) : (
              <tr>
                <td colSpan="7" className="table-empty">
                  {isLoading ? "Memuat jadwal..." : "Tidak ada tanggal yang cocok dengan filter."}
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      {/* Edit Day Modal */}
      {editDayModal && (
        <div className="modal-overlay">
          <div className="modal-content">
            <div className="modal-header">
              <h3>
                Edit Jadwal: {editDayModal.hari}, {editDayModal.tanggal}
              </h3>
              <button
                type="button"
                className="modal-close-btn"
                onClick={() => setEditDayModal(null)}
              >
                ×
              </button>
            </div>
            <form onSubmit={handleSaveDay}>
              <div className="modal-body-form">
                <div className="form-group">
                  <label htmlFor="day-status-select">Status Tanggal</label>
                  <select
                    id="day-status-select"
                    className="form-input"
                    value={editDayModal.status}
                    onChange={(e) => {
                      const nextStatus = e.target.value;
                      setEditDayModal({
                        ...editDayModal,
                        status: nextStatus,
                        jumlah_jadwal:
                          nextStatus === "ADA JADWAL"
                            ? String(Math.max(1, parseInt(editDayModal.jumlah_jadwal || "1", 10) || 1))
                            : "0",
                      });
                    }}
                  >
                    <option value="ADA JADWAL">ADA JADWAL</option>
                    <option value="KOSONG">KOSONG (0 jadwal)</option>
                    <option value="TIDAK ADA DATA">TIDAK ADA DATA</option>
                  </select>
                </div>

                {editDayModal.status === "ADA JADWAL" && (
                  <div className="form-group">
                    <label htmlFor="day-count-input">Jumlah Jadwal Akad</label>
                    <input
                      id="day-count-input"
                      type="number"
                      min="1"
                      max="500"
                      className="form-input"
                      value={editDayModal.jumlah_jadwal}
                      onChange={(e) =>
                        setEditDayModal({ ...editDayModal, jumlah_jadwal: e.target.value })
                      }
                      required
                    />
                  </div>
                )}

                <div className="form-group">
                  <label htmlFor="day-note-input">Keterangan</label>
                  <input
                    id="day-note-input"
                    type="text"
                    className="form-input"
                    placeholder="Contoh: Ada jadwal tercatat / 0 jadwal tercatat"
                    value={editDayModal.keterangan}
                    onChange={(e) =>
                      setEditDayModal({ ...editDayModal, keterangan: e.target.value })
                    }
                  />
                </div>
              </div>
              <div className="modal-footer">
                <button
                  type="button"
                  className="btn-cancel"
                  onClick={() => setEditDayModal(null)}
                >
                  Batal
                </button>
                <button type="submit" className="btn-save">
                  Simpan Jadwal
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </section>
  );
}
