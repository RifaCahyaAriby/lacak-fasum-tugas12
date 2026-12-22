# Lacak Fasum — Aplikasi Web Pelaporan Kerusakan Fasilitas Umum

**Mata Kuliah:** CAK3EAB3 Komputasi Awan dan Terdistribusi  
**Kelompok:** Rahul (Kelas IF-12-05 — Universitas Telkom Purwokerto)  
**Anggota:**
- Tri Setyono Martyantoro (103112400279)
- Rifa Cahya Ariby (103112400268)
- Shafa Farel Azka (103112400259)
- Muhammad Haidar Amanullah (103112400262)

## Arsitektur Komunikasi HTTP
- **Front-end (`frontend/`):** Static Web (HTML, CSS, JavaScript) yang berkomunikasi ke Back-end melalui protokol **HTTP** (`fetch()` API dengan `credentials: 'include'`).
- **Back-end (`backend/`):** Flask REST API (Python) dengan autentikasi **Flask Session** (signed cookie), password hashing (PBKDF2-SHA256), dan persistensi data menggunakan **JSON/dict** (`backend/data/store.json`, tanpa database sesuai ketentuan Tugas 9).
- **Script Linux IaaS (`scripts/lacak_fasum_monitor.sh`):** Script Bash untuk pemantauan sumber daya EC2 Linux dan status HTTP layanan Lacak Fasum.

