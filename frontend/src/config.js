export const API_BASE =
  import.meta.env.VITE_API_BASE ||
  (import.meta.env.DEV ? "http://localhost:8000/api/v1" : "https://api.chatbotsaka.my.id/api/v1");

export const SUGGESTIONS = [
  "Apa syarat utama daftar nikah di KUA?",
  "Berapa biaya nikah di kantor KUA?",
  "Bagaimana cara daftar nikah online?",
  "Apa itu wali hakim?",
  "Berapa usia minimal untuk menikah?",
];
