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

## Cara Menjalankan Lokal
1. **Jalankan Back-end (Port 5000):**
   ```bash
   cd backend
   pip install -r requirements.txt
   python app.py
   ```
2. **Jalankan Front-end (Port 8080):**
   ```bash
   cd frontend
   python -m http.server 8080
   ```
3. Buka browser ke `http://localhost:8080/index.html`.
   - Akun Masyarakat demo: `budi@lacakfasum.id` / `masyarakat123`
   - Akun Administrator demo: `admin@lacakfasum.id` / `admin123`

## Cara Push ke GitHub
```bash
git init
git add .
git commit -m "feat: initial frontend, backend HTTP REST API, and EC2 bash script (Tugas 11)"
git branch -M main
git remote add origin https://github.com/<username>/lacak-fasum.git
git push -u origin main
```
