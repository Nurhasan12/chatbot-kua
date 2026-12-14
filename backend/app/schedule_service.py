import calendar
import hashlib
import re
from datetime import date, datetime, timedelta
from io import BytesIO
from typing import Any, Dict, List, Optional, Set, Tuple

import openpyxl

from backend.core.database import (
    BULAN_ID,
    HARI_ID,
    get_available_schedule_months,
    get_date_range_schedule_details,
    get_date_schedule_detail,
    get_month_schedule_details,
    get_schedule_coverage,
    get_weekend_schedule_summary,
    has_schedule_calendar_data,
)

MONTH_ALIASES: Dict[str, int] = {
    "januari": 1,
    "jan": 1,
    "februari": 2,
    "feb": 2,
    "pebruari": 2,
    "maret": 3,
    "mar": 3,
    "april": 4,
    "apr": 4,
    "mei": 5,
    "juni": 6,
    "jun": 6,
    "juli": 7,
    "jul": 7,
    "agustus": 8,
    "ags": 8,
    "agt": 8,
    "aug": 8,
    "september": 9,
    "sep": 9,
    "sept": 9,
    "oktober": 10,
    "okt": 10,
    "oct": 10,
    "november": 11,
    "nov": 11,
    "nopember": 11,
    "desember": 12,
    "des": 12,
    "dec": 12,
}

MONTH_SHORT: Tuple[str, ...] = (
    "",
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "Mei",
    "Jun",
    "Jul",
    "Ags",
    "Sep",
    "Okt",
    "Nov",
    "Des",
)

MONTH_NAME_PATTERN = "|".join(sorted(MONTH_ALIASES.keys(), key=len, reverse=True))
MONTH_REGEX = re.compile(rf"\b({MONTH_NAME_PATTERN})(?:\s+(20\d{{2}}))?\b", re.IGNORECASE)
DATE_MONTH_REGEX = re.compile(
    rf"\b(?:tanggal|tgl)?\s*(\d{{1,2}})\s+({MONTH_NAME_PATTERN})(?:\s+(20\d{{2}}))?\b",
    re.IGNORECASE,
)
NUMERIC_DATE_REGEX = re.compile(r"\b(\d{1,2})[-/.](\d{1,2})[-/.](\d{2,4})\b")
ISO_DATE_REGEX = re.compile(r"\b(20\d{2})[-/.](\d{1,2})[-/.](\d{1,2})\b")

# Date ranges like "1-6 September 2026" or "1 September 2026 sampai 6 September 2026"
SAME_MONTH_RANGE_REGEX = re.compile(
    rf"\b(\d{{1,2}})\s*(?:-|–|s/?d|sampai(?:\s+dengan)?|hingga)\s*(\d{{1,2}})\s+({MONTH_NAME_PATTERN})(?:\s+(20\d{{2}}))?\b",
    re.IGNORECASE,
)
CROSS_MONTH_RANGE_REGEX = re.compile(
    rf"\b(\d{{1,2}})\s+({MONTH_NAME_PATTERN})(?:\s+(20\d{{2}}))?\s*(?:-|–|s/?d|sampai(?:\s+dengan)?|hingga)\s*(\d{{1,2}})\s+({MONTH_NAME_PATTERN})(?:\s+(20\d{{2}}))?\b",
    re.IGNORECASE,
)

DIRECT_SCHEDULE_KEYWORDS = (
    "jadwal",
    "ada jadwal",
    "jadwal nikah",
    "slot",
    "terisi",
    "jadwal kosong",
    "tanggal kosong",
    "hari kosong",
    "masih kosong",
    "belum terisi",
    "berapa yang nikah",
    "berapa orang nikah",
    "berapa pasangan",
    "yang menikah",
    "ketersediaan",
    "akhir pekan",
    "weekend",
    "minggu tanggal",
    "rentang tanggal",
    "cakupan data",
)

RELATIVE_TIME_TERMS = (
    "hari ini",
    "besok",
    "lusa",
    "bulan ini",
    "bulan depan",
    "minggu ini",
    "minggu depan",
)

AVAILABILITY_CONTEXT_TERMS = (
    "nikah",
    "akad",
    "kosong",
    "tersedia",
    "ada",
    "berapa",
    "kapan",
    "penuh",
    "isi",
    "terisi",
    "tanggal",
    "jadwal",
    "ramai",
    "padat",
    "sabtu",
    "minggu",
)


def _parse_excel_date(value: Any) -> Optional[str]:
    """Parse Excel date cells (date/datetime or string) into YYYY-MM-DD."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()

    raw = str(value).strip()
    if not raw:
        return None

    for fmt in ("%d-%m-%Y", "%d/%m/%Y", "%Y-%m-%d", "%Y/%m/%d", "%d.%m.%Y", "%d-%m-%y", "%d/%m/%y"):
        try:
            return datetime.strptime(raw, fmt).date().isoformat()
        except ValueError:
            continue

    m = re.match(rf"^(\d{{1,2}})\s+({MONTH_NAME_PATTERN})\s+(\d{{4}})$", raw.lower())
    if m:
        day_num = int(m.group(1))
        month_num = MONTH_ALIASES.get(m.group(2))
        year_num = int(m.group(3))
        if month_num:
            try:
                return date(year_num, month_num, day_num).isoformat()
            except ValueError:
                return None
    return None


def _parse_int_safe(val: Any) -> int:
    if val is None:
        return 0
    if isinstance(val, (int, float)):
        return max(0, int(val))
    digits = re.sub(r"[^\d]", "", str(val))
    return int(digits) if digits else 0


def _find_calendar_master_headers(rows: List[Tuple[Any, ...]]) -> Optional[Dict[str, int]]:
    """Locate header columns for 'Kalender Harian (Master)' format."""
    checked = 0
    for row_idx, row in enumerate(rows):
        if not any(row):
            continue
        checked += 1
        headers = [str(cell).strip().lower() if cell is not None else "" for cell in row]

        col_map: Dict[str, int] = {"header_idx": row_idx}
        for idx, h in enumerate(headers):
            if "tanggal" in h and "tanggal" not in col_map:
                col_map["tanggal"] = idx
            elif h == "hari" and "hari" not in col_map:
                col_map["hari"] = idx
            elif "kategori hari" in h and "kategori_hari" not in col_map:
                col_map["kategori_hari"] = idx
            elif ("jumlah jadwal" in h or h == "jumlah") and "jumlah_jadwal" not in col_map:
                col_map["jumlah_jadwal"] = idx
            elif h == "status" and "status" not in col_map:
                col_map["status"] = idx
            elif ("keterangan" in h or "catatan" in h) and "keterangan" not in col_map:
                col_map["keterangan"] = idx

        if "tanggal" in col_map and ("jumlah_jadwal" in col_map or "status" in col_map):
            return col_map

        if checked >= 10:
            break
    return None


def parse_calendar_master_excel(
    file_bytes: bytes, source_file: str = ""
) -> Optional[Dict[str, Any]]:
    """
    Parse a workbook containing a 'Kalender Harian (Master)' sheet (or any sheet with
    Tanggal + Jumlah Jadwal / Status columns). Returns None if no such sheet exists.
    """
    wb = openpyxl.load_workbook(filename=BytesIO(file_bytes), read_only=True, data_only=True)
    try:
        sheet_names = list(wb.sheetnames)
        prioritized = sorted(
            sheet_names,
            key=lambda s: (0 if ("kalender" in s.lower() or "master" in s.lower()) else 1),
        )

        target_rows: Optional[List[Tuple[Any, ...]]] = None
        col_map: Optional[Dict[str, int]] = None

        for sname in prioritized:
            ws = wb[sname]
            rows = list(ws.iter_rows(values_only=True))
            if not rows:
                continue
            found = _find_calendar_master_headers(rows)
            if found is not None:
                target_rows = rows
                col_map = found
                break
    finally:
        wb.close()

    if target_rows is None or col_map is None:
        return None

    parsed_rows: List[Dict[str, Any]] = []
    total_rows_read = 0
    skipped_rows = 0

    t_idx = col_map["tanggal"]
    h_idx = col_map.get("hari", -1)
    k_idx = col_map.get("kategori_hari", -1)
    j_idx = col_map.get("jumlah_jadwal", -1)
    s_idx = col_map.get("status", -1)
    note_idx = col_map.get("keterangan", -1)

    for row in target_rows[col_map["header_idx"] + 1 :]:
        if not any(row):
            continue
        total_rows_read += 1

        raw_date = row[t_idx] if t_idx < len(row) else None
        iso_date = _parse_excel_date(raw_date)
        if not iso_date:
            skipped_rows += 1
            continue

        d_obj = date.fromisoformat(iso_date)
        default_hari = HARI_ID[d_obj.weekday()]
        default_kat = "Akhir Pekan" if d_obj.weekday() >= 5 else "Hari Kerja"

        hari = (
            str(row[h_idx]).strip()
            if h_idx != -1 and h_idx < len(row) and row[h_idx] is not None
            else default_hari
        ) or default_hari
        kategori_hari = (
            str(row[k_idx]).strip()
            if k_idx != -1 and k_idx < len(row) and row[k_idx] is not None
            else default_kat
        ) or default_kat
        jumlah_jadwal = (
            _parse_int_safe(row[j_idx])
            if j_idx != -1 and j_idx < len(row)
            else 0
        )
        raw_status = (
            str(row[s_idx]).strip()
            if s_idx != -1 and s_idx < len(row) and row[s_idx] is not None
            else ""
        )
        keterangan = (
            str(row[note_idx]).strip()
            if note_idx != -1 and note_idx < len(row) and row[note_idx] is not None
            else ""
        )

        parsed_rows.append({
            "tanggal": iso_date,
            "hari": hari,
            "kategori_hari": kategori_hari,
            "jumlah_jadwal": jumlah_jadwal,
            "status": raw_status,
            "keterangan": keterangan,
            "source_file": source_file,
        })

    return {
        "format": "kalender_master",
        "rows": parsed_rows,
        "total_rows_read": total_rows_read,
        "skipped_rows": skipped_rows,
    }


def _find_simkah_columns(rows: List[Tuple[Any, ...]]) -> Optional[Tuple[int, int, int]]:
    """Locate (header_row_idx, name_col_idx, date_col_idx) for raw SIMKAH Excel."""
    checked = 0
    for row_idx, row in enumerate(rows):
        if not any(row):
            continue
        checked += 1
        headers = [str(cell).strip().lower() if cell is not None else "" for cell in row]

        date_idx = -1
        name_idx = -1
        for col_idx, header in enumerate(headers):
            if date_idx == -1 and ("tanggal akad" in header or "tgl akad" in header or header == "tanggal"):
                date_idx = col_idx
            if name_idx == -1 and ("nama catin" in header or "nama pasangan" in header or header in ("catin", "pasangan")):
                name_idx = col_idx

        if date_idx != -1 and name_idx != -1:
            return row_idx, name_idx, date_idx

        if checked == 1 and len(headers) >= 7 and "no" in headers and "status" in headers:
            return row_idx, 5, 6

        if checked >= 10:
            break
    return None


def _parse_simkah_raw_to_calendar(file_bytes: bytes, source_file: str = "") -> Dict[str, Any]:
    """Fallback parser for raw SIMKAH Excel (Nama Catin + Tanggal Akad, Status ignored)."""
    wb = openpyxl.load_workbook(filename=BytesIO(file_bytes), read_only=True, data_only=True)
    try:
        sheet = wb.active
        rows = list(sheet.iter_rows(values_only=True))
    finally:
        wb.close()

    if not rows:
        raise ValueError("File Excel kosong.")

    cols = _find_simkah_columns(rows)
    if cols is None:
        raise ValueError(
            "Format Excel tidak dikenali. Gunakan sheet 'Kalender Harian (Master)' "
            "(kolom Tanggal, Jumlah Jadwal, Status) atau file SIMKAH (kolom Nama Catin, Tanggal Akad)."
        )

    header_idx, name_idx, date_idx = cols
    seen_keys: Set[Tuple[str, str]] = set()
    counts_by_date: Dict[str, int] = {}
    months_seen: Set[Tuple[int, int]] = set()
    total_rows_read = 0
    skipped_rows = 0

    for row in rows[header_idx + 1 :]:
        if not any(row):
            continue
        total_rows_read += 1

        raw_name = row[name_idx] if name_idx < len(row) else None
        raw_date = row[date_idx] if date_idx < len(row) else None
        norm_name = " ".join(str(raw_name).strip().lower().split()) if raw_name is not None else ""
        iso_date = _parse_excel_date(raw_date)

        if not norm_name or not iso_date:
            skipped_rows += 1
            continue

        couple_hash = hashlib.sha256(f"{iso_date}|{norm_name}".encode("utf-8")).hexdigest()
        key = (iso_date, couple_hash)
        if key in seen_keys:
            continue
        seen_keys.add(key)

        counts_by_date[iso_date] = counts_by_date.get(iso_date, 0) + 1
        d_obj = date.fromisoformat(iso_date)
        if d_obj.year >= 2024:
            months_seen.add((d_obj.year, d_obj.month))

    calendar_rows: List[Dict[str, Any]] = []
    covered_dates: Set[str] = set()

    for year_val, month_val in sorted(months_seen):
        _, num_days = calendar.monthrange(year_val, month_val)
        for day_num in range(1, num_days + 1):
            d_obj = date(year_val, month_val, day_num)
            iso = d_obj.isoformat()
            covered_dates.add(iso)
            count = counts_by_date.get(iso, 0)
            calendar_rows.append({
                "tanggal": iso,
                "hari": HARI_ID[d_obj.weekday()],
                "kategori_hari": "Akhir Pekan" if d_obj.weekday() >= 5 else "Hari Kerja",
                "jumlah_jadwal": count,
                "status": "ADA JADWAL" if count > 0 else "KOSONG",
                "keterangan": "Ada jadwal tercatat" if count > 0 else "0 jadwal tercatat — konfirmasi KUA",
                "source_file": source_file,
            })

    # Include any remaining dates outside recent months
    for iso, count in sorted(counts_by_date.items()):
        if iso in covered_dates:
            continue
        d_obj = date.fromisoformat(iso)
        calendar_rows.append({
            "tanggal": iso,
            "hari": HARI_ID[d_obj.weekday()],
            "kategori_hari": "Akhir Pekan" if d_obj.weekday() >= 5 else "Hari Kerja",
            "jumlah_jadwal": count,
            "status": "ADA JADWAL",
            "keterangan": "Ada jadwal tercatat",
            "source_file": source_file,
        })

    return {
        "format": "simkah_raw",
        "rows": calendar_rows,
        "total_rows_read": total_rows_read,
        "skipped_rows": skipped_rows,
    }


def parse_schedule_excel(file_bytes: bytes, source_file: str = "") -> Dict[str, Any]:
    """
    Parse schedule Excel: prefers 'Kalender Harian (Master)' format,
    and falls back to raw SIMKAH Excel (Nama Catin + Tanggal Akad).
    """
    master_res = parse_calendar_master_excel(file_bytes, source_file=source_file)
    if master_res is not None and master_res["rows"]:
        return master_res
    return _parse_simkah_raw_to_calendar(file_bytes, source_file=source_file)


def _format_long_date_id(iso_date: str) -> str:
    d = date.fromisoformat(iso_date)
    return f"{d.day} {BULAN_ID[d.month]} {d.year}"


def _format_day_date_id(iso_date: str, hari: str) -> str:
    d = date.fromisoformat(iso_date)
    return f"{hari}, {d.day} {BULAN_ID[d.month]} {d.year}"


def _format_short_day_date_id(iso_date: str, hari: str) -> str:
    d = date.fromisoformat(iso_date)
    return f"{hari} {d.day} {MONTH_SHORT[d.month]}"


def is_schedule_query(question: str) -> bool:
    """Detect whether a user question asks about marriage schedule or open dates."""
    q = question.lower().strip()
    if not q:
        return False

    if any(kw in q for kw in DIRECT_SCHEDULE_KEYWORDS):
        return True

    has_explicit_date_or_month = bool(
        MONTH_REGEX.search(q)
        or NUMERIC_DATE_REGEX.search(q)
        or ISO_DATE_REGEX.search(q)
        or any(term in q for term in RELATIVE_TIME_TERMS)
    )
    if has_explicit_date_or_month and any(ctx in q for ctx in AVAILABILITY_CONTEXT_TERMS):
        return True

    return False


def _resolve_year_for_month(
    month_num: int,
    available_months: List[Dict[str, Any]],
    today: date,
) -> int:
    """Pick the most relevant year when the user specifies a month name without a year."""
    matching_years: List[int] = []
    for item in available_months:
        try:
            y, m = map(int, item["month"].split("-"))
            if m == month_num:
                matching_years.append(y)
        except Exception:
            continue

    if matching_years:
        return max(matching_years)

    years_in_db = []
    for item in available_months:
        try:
            years_in_db.append(int(item["month"].split("-")[0]))
        except Exception:
            continue
    if years_in_db:
        return max(years_in_db)

    if month_num < today.month:
        return today.year + 1
    return today.year


def _add_month_offset(year: int, month: int, offset: int) -> Tuple[int, int]:
    total = (year * 12 + (month - 1)) + offset
    return total // 12, (total % 12) + 1


def _extract_targets(
    question: str,
    available_months: List[Dict[str, Any]],
    today: date,
) -> Tuple[List[Tuple[str, str]], List[str], List[Tuple[int, int]]]:
    """
    Extract date ranges, specific YYYY-MM-DD dates, and (year, month) targets.
    Returns: (date_ranges, specific_dates, target_months)
    """
    q = question.lower()
    date_ranges: List[Tuple[str, str]] = []
    seen_ranges: Set[Tuple[str, str]] = set()
    specific_dates: List[str] = []
    seen_dates: Set[str] = set()
    target_months: List[Tuple[int, int]] = []
    seen_months: Set[Tuple[int, int]] = set()
    range_spans: List[Tuple[int, int]] = []

    def add_range(s_iso: str, e_iso: str):
        pair = (s_iso, e_iso) if s_iso <= e_iso else (e_iso, s_iso)
        if pair not in seen_ranges:
            seen_ranges.add(pair)
            date_ranges.append(pair)

    def add_date(iso: str):
        if iso not in seen_dates:
            seen_dates.add(iso)
            specific_dates.append(iso)

    def add_month(y: int, m: int):
        if (y, m) not in seen_months and len(target_months) < 4:
            seen_months.add((y, m))
            target_months.append((y, m))

    # 1. Cross-month explicit ranges: e.g. "28 September 2026 sampai 4 Oktober 2026"
    for m in CROSS_MONTH_RANGE_REGEX.finditer(q):
        d1, m1_s, y1_s, d2, m2_s, y2_s = m.groups()
        m1 = MONTH_ALIASES.get(m1_s.lower())
        m2 = MONTH_ALIASES.get(m2_s.lower())
        if not m1 or not m2:
            continue
        y2 = int(y2_s) if y2_s else _resolve_year_for_month(m2, available_months, today)
        y1 = int(y1_s) if y1_s else (y2 if m1 <= m2 else y2 - 1)
        try:
            add_range(date(y1, m1, int(d1)).isoformat(), date(y2, m2, int(d2)).isoformat())
            range_spans.append((m.start(), m.end()))
        except ValueError:
            continue

    # 2. Same-month explicit ranges: e.g. "7-13 September 2026" or "1 sampai 6 September 2026"
    for m in SAME_MONTH_RANGE_REGEX.finditer(q):
        if any(s <= m.start() < e for s, e in range_spans):
            continue
        d1, d2, mon_s, y_s = m.groups()
        m_num = MONTH_ALIASES.get(mon_s.lower())
        if not m_num:
            continue
        y_num = int(y_s) if y_s else _resolve_year_for_month(m_num, available_months, today)
        try:
            add_range(date(y_num, m_num, int(d1)).isoformat(), date(y_num, m_num, int(d2)).isoformat())
            range_spans.append((m.start(), m.end()))
        except ValueError:
            continue

    # 3. Relative week ranges
    if "minggu ini" in q:
        start_w = today - timedelta(days=today.weekday())
        add_range(start_w.isoformat(), (start_w + timedelta(days=6)).isoformat())
    if "minggu depan" in q:
        start_w = today - timedelta(days=today.weekday()) + timedelta(days=7)
        add_range(start_w.isoformat(), (start_w + timedelta(days=6)).isoformat())

    # 4. Specific ISO / numeric / Indonesian dates outside range spans
    for y_s, m_s, d_s in ISO_DATE_REGEX.findall(q):
        try:
            add_date(date(int(y_s), int(m_s), int(d_s)).isoformat())
        except ValueError:
            continue

    for d_s, m_s, y_s in NUMERIC_DATE_REGEX.findall(q):
        y_num = int(y_s)
        if y_num < 100:
            y_num += 2000
        try:
            add_date(date(y_num, int(m_s), int(d_s)).isoformat())
        except ValueError:
            continue

    for m in DATE_MONTH_REGEX.finditer(q):
        if any(s <= m.start() < e for s, e in range_spans):
            continue
        d_s, mon_name, y_s = m.groups()
        m_num = MONTH_ALIASES.get(mon_name.lower())
        if not m_num:
            continue
        y_num = int(y_s) if y_s else _resolve_year_for_month(m_num, available_months, today)
        try:
            add_date(date(y_num, m_num, int(d_s)).isoformat())
        except ValueError:
            continue

    # 5. Relative single days
    if "hari ini" in q:
        add_date(today.isoformat())
    if "besok" in q:
        add_date((today + timedelta(days=1)).isoformat())
    if "lusa" in q:
        add_date((today + timedelta(days=2)).isoformat())

    # 6. Relative months
    if "bulan ini" in q:
        add_month(today.year, today.month)
    if "bulan depan" in q:
        add_month(*_add_month_offset(today.year, today.month, 1))

    # 7. Explicit month names (unless purely covered by a range/single-date already)
    if not date_ranges:
        for m in MONTH_REGEX.finditer(q):
            mon_name, y_s = m.groups()
            m_num = MONTH_ALIASES.get(mon_name.lower())
            if not m_num:
                continue
            y_num = int(y_s) if y_s else _resolve_year_for_month(m_num, available_months, today)
            same_month_date = any(d.startswith(f"{y_num:04d}-{m_num:02d}-") for d in specific_dates)
            if not same_month_date or "bulan" in q:
                add_month(y_num, m_num)

    return date_ranges, specific_dates, target_months


def _coverage_note(coverage: Optional[Dict[str, Any]]) -> str:
    if not coverage or not coverage["min_date"] or not coverage["max_date"]:
        return "Belum ada cakupan tanggal jadwal yang tersedia."
    return (
        f"Cakupan data tersedia: {_format_long_date_id(coverage['min_date'])} "
        f"s/d {_format_long_date_id(coverage['max_date'])}."
    )


def _format_range_context(start_iso: str, end_iso: str, coverage: Optional[Dict[str, Any]]) -> str:
    info = get_date_range_schedule_details(start_iso, end_iso)
    header = (
        f"[DATA JADWAL RESMI KUA - RENTANG {_format_long_date_id(info['start_date']).upper()} "
        f"S/D {_format_long_date_id(info['end_date']).upper()}]"
    )
    if not info["has_any_data"]:
        return "\n".join([
            header,
            "- Status: TIDAK ADA DATA (belum tersedia di sistem untuk seluruh rentang tanggal ini).",
            f"- {_coverage_note(coverage)}",
            "- Arahan: Sampaikan bahwa data belum tersedia dan arahkan user menghubungi KUA bersangkutan.",
        ])

    lines = [
        header,
        f"- Total Jadwal Tercatat: {info['total_jadwal']} jadwal",
        f"- Hari Ada Jadwal: {info['days_with_schedule']} hari | Hari Kosong (0 jadwal): {info['days_empty']} hari | Belum Ada Data: {info['days_no_data']} hari",
    ]
    booked = [d for d in info["days"] if d["status"] == "ADA JADWAL"]
    if booked:
        lines.append("Tanggal yang ADA JADWAL:")
        for d in booked:
            lines.append(f"  - {_format_day_date_id(d['tanggal'], d['hari'])}: {d['jumlah_jadwal']} jadwal")

    empty = [_format_short_day_date_id(d["tanggal"], d["hari"]) for d in info["days"] if d["status"] == "KOSONG"]
    if empty:
        lines.append(f"Tanggal yang MASIH KOSONG (0 jadwal): {', '.join(empty)}")
    elif info["days_no_data"] == 0:
        lines.append("Tanggal yang MASIH KOSONG (0 jadwal): Tidak ada (seluruh hari pada rentang ini terisi).")

    no_data = [_format_short_day_date_id(d["tanggal"], d["hari"]) for d in info["days"] if d["status"] == "TIDAK ADA DATA"]
    if no_data:
        lines.append(f"Tanggal BELUM ADA DATA (di luar cakupan): {', '.join(no_data)}")
    return "\n".join(lines)


def _format_date_context(iso_date: str, coverage: Optional[Dict[str, Any]]) -> str:
    detail = get_date_schedule_detail(iso_date)
    d = date.fromisoformat(iso_date)
    header = f"[DATA JADWAL RESMI KUA - TANGGAL {_format_long_date_id(iso_date).upper()}]"

    if detail["status"] == "TIDAK ADA DATA":
        return "\n".join([
            header,
            f"- Hari / Tanggal: {_format_day_date_id(iso_date, detail['hari'])} ({detail['kategori_hari']})",
            "- Status: TIDAK ADA DATA (data untuk tanggal ini belum tersedia di sistem).",
            f"- Keterangan: {detail['keterangan']}",
            f"- {_coverage_note(coverage)}",
            "- Arahan: Sampaikan bahwa data belum tersedia untuk tanggal tersebut dan arahkan user menghubungi KUA bersangkutan.",
        ])

    month_info = get_month_schedule_details(d.year, d.month)
    empty_same_month = [
        _format_short_day_date_id(day["tanggal"], day["hari"])
        for day in month_info["days"]
        if day["status"] == "KOSONG"
    ]
    lines = [
        header,
        f"- Hari / Tanggal: {_format_day_date_id(iso_date, detail['hari'])} ({detail['kategori_hari']})",
        f"- Status: {detail['status']}",
        f"- Jumlah Jadwal Tercatat: {detail['jumlah_jadwal']} jadwal",
    ]
    if detail["keterangan"]:
        lines.append(f"- Keterangan: {detail['keterangan']}")
    if empty_same_month:
        lines.append(
            f"- Daftar Tanggal Lain yang Masih Kosong (0 jadwal) di {month_info['month_name']} {month_info['year']}: "
            + ", ".join(empty_same_month)
        )
    lines.append("- Catatan: Sistem mencatat jumlah jadwal akad per hari. Untuk kepastian jam akad & slot pendaftaran, hubungi KUA bersangkutan.")
    return "\n".join(lines)


def _format_month_context(year: int, month: int, coverage: Optional[Dict[str, Any]]) -> str:
    info = get_month_schedule_details(year, month)
    header = f"[DATA JADWAL RESMI KUA - {info['month_name'].upper()} {info['year']}]"

    if not info["has_any_data"]:
        return "\n".join([
            header,
            f"- Status Bulan: TIDAK ADA DATA (belum ada jadwal untuk bulan {info['month_name']} {info['year']} di sistem).",
            f"- {_coverage_note(coverage)}",
            "- Arahan: Sampaikan bahwa data untuk bulan tersebut belum tersedia di sistem (jangan anggap kosong), lalu arahkan user menghubungi KUA bersangkutan.",
        ])

    lines = [
        header,
        f"- Total Jadwal Tercatat: {info['total_jadwal']} jadwal",
        f"- Hari Ada Jadwal: {info['days_with_schedule']} hari | Hari Kosong (0 jadwal): {info['days_empty']} hari | Tanggal Belum Ada Data: {info['days_no_data']} hari",
    ]
    if info["busiest_day"]:
        b = info["busiest_day"]
        lines.append(
            f"- Hari Paling Ramai: {_format_day_date_id(b['tanggal'], b['hari'])} ({b['jumlah_jadwal']} jadwal)"
        )

    booked_days = [d for d in info["days"] if d["status"] == "ADA JADWAL"]
    if booked_days:
        lines.append("Daftar Tanggal yang ADA JADWAL:")
        for d in booked_days:
            lines.append(f"  - {_format_day_date_id(d['tanggal'], d['hari'])}: {d['jumlah_jadwal']} jadwal")

    empty_days = [_format_short_day_date_id(d["tanggal"], d["hari"]) for d in info["days"] if d["status"] == "KOSONG"]
    if empty_days:
        lines.append(f"Daftar Tanggal yang MASIH KOSONG (0 jadwal, {len(empty_days)} hari): {', '.join(empty_days)}")
    else:
        lines.append("Daftar Tanggal yang MASIH KOSONG (0 jadwal): Tidak ada.")

    no_data_days = [_format_short_day_date_id(d["tanggal"], d["hari"]) for d in info["days"] if d["status"] == "TIDAK ADA DATA"]
    if no_data_days:
        lines.append(f"Tanggal BELUM ADA DATA (di luar cakupan): {', '.join(no_data_days)}")

    lines.append("- Catatan: Sistem mencatat jumlah jadwal akad per hari. Untuk kepastian jam akad dan pendaftaran, hubungi KUA bersangkutan.")
    return "\n".join(lines)


def _format_weekend_context(target_months: List[Tuple[int, int]]) -> str:
    if len(target_months) == 1:
        y, m = target_months[0]
        summary = get_weekend_schedule_summary(y, m)
        scope = f"{BULAN_ID[m].upper()} {y}"
    else:
        summary = get_weekend_schedule_summary()
        scope = "SELURUH PERIODE DATA"

    lines = [f"[RINGKASAN AKHIR PEKAN (SABTU & MINGGU) - {scope}]"]
    empty_w = [_format_day_date_id(d["tanggal"], d["hari"]) for d in summary["empty_weekends"]]
    booked_w = [f"{_format_day_date_id(d['tanggal'], d['hari'])} ({d['jumlah_jadwal']} jadwal)" for d in summary["booked_weekends"]]
    no_data_w = [_format_day_date_id(d["tanggal"], d["hari"]) for d in summary["no_data_weekends"]]

    lines.append(
        "- Akhir Pekan yang MASIH KOSONG (0 jadwal): "
        + (", ".join(empty_w) if empty_w else "Tidak ada yang kosong dalam data tersedia.")
    )
    if booked_w:
        lines.append(f"- Akhir Pekan yang Sudah Ada Jadwal ({len(booked_w)} hari): {', '.join(booked_w)}")
    if no_data_w:
        lines.append(f"- Akhir Pekan Belum Ada Data: {', '.join(no_data_w)}")
    return "\n".join(lines)


def _format_overview_context(
    available_months: List[Dict[str, Any]], coverage: Optional[Dict[str, Any]]
) -> str:
    if not available_months:
        return "[DATA JADWAL RESMI KUA]\nBelum ada data jadwal nikah yang tersedia."

    ordered = sorted(available_months, key=lambda m: m["month"])
    lines = [
        "[DATA JADWAL RESMI KUA - RINGKASAN CAKUPAN DATA]",
        f"- {_coverage_note(coverage)}",
    ]
    if coverage:
        lines.append(
            f"- Total Keseluruhan: {coverage['total_jadwal']} jadwal pada "
            f"{coverage['days_with_schedule']} hari terisi, {coverage['days_empty']} hari kosong (0 jadwal), "
            f"dan {coverage['days_no_data']} hari belum ada data."
        )
    for item in ordered:
        lines.append(
            f"  - {item['label']}: {item['total_jadwal']} jadwal | "
            f"{item['days_with_schedule']} hari terisi | {item['days_empty']} hari kosong"
            + (f" | {item['days_no_data']} hari belum ada data" if item["days_no_data"] else "")
        )
    return "\n".join(lines)


def get_schedule_context_for_question(
    question: str,
    today: Optional[date] = None,
) -> Optional[str]:
    """Return exact SQLite-backed 3-state schedule context if data exists and question asks about schedule."""
    if not has_schedule_calendar_data():
        return None
    if not is_schedule_query(question):
        return None

    ref_today = today or date.today()
    available_months = get_available_schedule_months()
    coverage = get_schedule_coverage()
    date_ranges, specific_dates, target_months = _extract_targets(question, available_months, ref_today)

    sections: List[str] = [
        f"Tanggal hari ini: {ref_today.day} {BULAN_ID[ref_today.month]} {ref_today.year}."
    ]

    for start_iso, end_iso in date_ranges:
        sections.append(_format_range_context(start_iso, end_iso, coverage))

    for iso in specific_dates:
        sections.append(_format_date_context(iso, coverage))

    for y, m in target_months:
        sections.append(_format_month_context(y, m, coverage))

    q_lower = question.lower()
    if any(w in q_lower for w in ("sabtu", "minggu", "akhir pekan", "weekend")) and not date_ranges and not specific_dates:
        sections.append(_format_weekend_context(target_months))

    if not date_ranges and not specific_dates and not target_months and len(sections) == 1:
        sections.append(_format_overview_context(available_months, coverage))

    return "\n\n".join(sections)
