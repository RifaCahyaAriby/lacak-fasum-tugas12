import hashlib
import json
import os
import secrets
from datetime import datetime, timezone
from threading import Lock

BASE_DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
SEED_FILE = os.path.join(BASE_DATA_DIR, "store.json")
DATA_DIR = "/tmp/lacak-fasum-data" if os.environ.get("VERCEL") else BASE_DATA_DIR
DATA_FILE = os.path.join(DATA_DIR, "store.json")
_file_lock = Lock()


def hash_password(password: str, salt: str | None = None) -> str:
    """Hash password menggunakan PBKDF2-HMAC-SHA256 agar tidak bergantung paket eksternal."""
    if salt is None:
        salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000
    ).hex()
    return f"pbkdf2_sha256${salt}${digest}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        _, salt, expected = stored_hash.split("$", 2)
    except ValueError:
        return False
    candidate = hash_password(password, salt).split("$", 2)[2]
    return secrets.compare_digest(candidate, expected)


def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M:%S")


def _default_seed() -> dict:
    """Data awal persisten dalam format JSON/dict (tanpa database, sesuai Tugas 9)."""
    return {
        "next_ids": {
            "users": 3,
            "categories": 5,
            "reports": 4,
            "status_histories": 7,
        },
        "users": [
            {
                "id": 1,
                "nama": "Budi Santoso",
                "email": "budi@lacakfasum.id",
                "password_hash": hash_password("masyarakat123"),
                "role": "masyarakat",
                "created_at": "2026-11-10 08:00:00",
            },
            {
                "id": 2,
                "nama": "Admin Lacak Fasum",
                "email": "admin@lacakfasum.id",
                "password_hash": hash_password("admin123"),
                "role": "administrator",
                "created_at": "2026-11-01 08:00:00",
            },
        ],
        "categories": [
            {"id": 1, "nama": "Jalan Rusak", "deskripsi": "Jalan berlubang, retak, atau amblas"},
            {"id": 2, "nama": "Lampu Penerangan", "deskripsi": "Lampu PJU mati, redup, atau tiang miring"},
            {"id": 3, "nama": "Drainase", "deskripsi": "Saluran air tersumbat, meluap, atau rusak"},
            {"id": 4, "nama": "Taman & Fasilitas Publik", "deskripsi": "Bangku taman, halte, atau rambu rusak"},
        ],
        "reports": [
            {
                "id": 1,
                "user_id": 1,
                "category_id": 1,
                "judul": "Jalan berlubang di Jalan Merdeka",
                "deskripsi": "Terdapat lubang cukup besar di tengah jalan yang membahayakan pengendara motor terutama saat malam hari.",
                "lokasi": "Jalan Merdeka No. 14, Purwokerto",
                "status": "Menunggu",
                "created_at": "2026-11-16 10:20:00",
                "updated_at": "2026-11-16 10:20:00",
            },
            {
                "id": 2,
                "user_id": 1,
                "category_id": 2,
                "judul": "Lampu jalan tidak menyala",
                "deskripsi": "Tiga titik lampu penerangan jalan di sekitar simpang Sudirman padam sejak tiga hari terakhir.",
                "lokasi": "Jl. Jenderal Sudirman KM 2",
                "status": "Diproses",
                "created_at": "2026-11-15 19:10:00",
                "updated_at": "2026-11-16 09:05:00",
            },
            {
                "id": 3,
                "user_id": 1,
                "category_id": 3,
                "judul": "Drainase tersumbat di RT 01",
                "deskripsi": "Saluran air dipenuhi endapan sedimen dan sampah sehingga air meluap ke badan jalan saat hujan.",
                "lokasi": "Jl. Melati RT 01 / RW 03",
                "status": "Selesai",
                "created_at": "2026-11-10 07:45:00",
                "updated_at": "2026-11-14 15:30:00",
            },
        ],
        "status_histories": [
            {
                "id": 1,
                "report_id": 1,
                "status": "Menunggu",
                "catatan": "Laporan dibuat oleh warga dan menunggu verifikasi.",
                "changed_by": 1,
                "created_at": "2026-11-16 10:20:00",
            },
            {
                "id": 2,
                "report_id": 2,
                "status": "Menunggu",
                "catatan": "Laporan dibuat oleh warga.",
                "changed_by": 1,
                "created_at": "2026-11-15 19:10:00",
            },
            {
                "id": 3,
                "report_id": 2,
                "status": "Diproses",
                "catatan": "Tim teknis PJU telah dijadwalkan untuk pengecekan jaringan listrik.",
                "changed_by": 2,
                "created_at": "2026-11-16 09:05:00",
            },
            {
                "id": 4,
                "report_id": 3,
                "status": "Menunggu",
                "catatan": "Laporan dibuat oleh warga.",
                "changed_by": 1,
                "created_at": "2026-11-10 07:45:00",
            },
            {
                "id": 5,
                "report_id": 3,
                "status": "Diproses",
                "catatan": "Petugas dinas kebersihan mulai membersihkan saluran.",
                "changed_by": 2,
                "created_at": "2026-11-12 08:30:00",
            },
            {
                "id": 6,
                "report_id": 3,
                "status": "Selesai",
                "catatan": "Saluran drainase sudah dibersihkan dan aliran air kembali normal.",
                "changed_by": 2,
                "created_at": "2026-11-14 15:30:00",
            },
        ],
    }


def load_store() -> dict:
    with _file_lock:
        os.makedirs(DATA_DIR, exist_ok=True)
        if not os.path.exists(DATA_FILE):
            if os.path.exists(SEED_FILE) and os.path.abspath(SEED_FILE) != os.path.abspath(DATA_FILE):
                with open(SEED_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
            else:
                data = _default_seed()
            with open(DATA_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            return data
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)


def save_store(data: dict) -> None:
    with _file_lock:
        os.makedirs(DATA_DIR, exist_ok=True)
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)


def next_id(data: dict, key: str) -> int:
    current = data["next_ids"].get(key, 1)
    data["next_ids"][key] = current + 1
    return current
