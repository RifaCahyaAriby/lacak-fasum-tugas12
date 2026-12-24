import base64
import os
import re
import sys
import uuid
from functools import wraps
from flask import Flask, jsonify, request, send_from_directory, session

BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from data_store import (
    DATA_DIR,
    hash_password,
    load_store,
    next_id,
    now_iso,
    save_store,
    verify_password,
)

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("LACAK_FASUM_SECRET_KEY", "lacak-fasum-dev-secret-key-2026")
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = os.environ.get("LACAK_FASUM_COOKIE_SAMESITE", "Lax")
app.config["SESSION_COOKIE_SECURE"] = (
    os.environ.get("LACAK_FASUM_COOKIE_SECURE", "1" if os.environ.get("VERCEL") else "0") == "1"
)

VALID_STATUSES = {"Menunggu", "Diproses", "Selesai"}
FRONTEND_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "frontend")
UPLOAD_DIR = os.path.join(DATA_DIR, "uploads")
MAX_IMAGE_BYTES = 5 * 1024 * 1024
DATA_URL_IMAGE_RE = re.compile(r"^data:image/(png|jpeg|jpg|webp|gif);base64,(.+)$", re.DOTALL)
SAFE_FILENAME_RE = re.compile(r"^[a-zA-Z0-9_-]+\.(png|jpg|jpeg|webp|gif)$")
EXT_MAP = {"png": "png", "jpeg": "jpg", "jpg": "jpg", "webp": "webp", "gif": "gif"}


@app.after_request
def add_cors_headers(response):
    origin = request.headers.get("Origin")
    if origin:
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Access-Control-Allow-Credentials"] = "true"
        response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
        response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, PATCH, DELETE, OPTIONS"
    return response


@app.before_request
def handle_preflight():
    if request.method == "OPTIONS":
        return jsonify({"status": "ok"}), 200


def sanitize_user(user: dict) -> dict:
    return {
        "id": user["id"],
        "nama": user["nama"],
        "email": user["email"],
        "role": user["role"],
        "created_at": user["created_at"],
    }


def _save_image_data_url(data_url: str) -> str:
    match = DATA_URL_IMAGE_RE.match(data_url.strip())
    if not match:
        raise ValueError("Format foto tidak valid. Gunakan gambar PNG, JPG, WEBP, atau GIF.")
    mime_ext, b64_data = match.groups()
    try:
        raw = base64.b64decode(b64_data, validate=True)
    except Exception as exc:
        raise ValueError("Data foto tidak dapat dibaca.") from exc
    if not raw or len(raw) > MAX_IMAGE_BYTES:
        raise ValueError("Ukuran foto maksimal 5 MB.")
    ext = EXT_MAP[mime_ext]
    filename = f"bukti_{uuid.uuid4().hex}.{ext}"
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    with open(os.path.join(UPLOAD_DIR, filename), "wb") as f:
        f.write(raw)
    return filename


def _remove_image_file(filename: str | None) -> None:
    if not filename or not SAFE_FILENAME_RE.match(filename):
        return
    path = os.path.join(UPLOAD_DIR, filename)
    if os.path.exists(path):
        try:
            os.remove(path)
        except OSError:
            pass


def enrich_history(history: dict, store: dict) -> dict:
    user = next((u for u in store["users"] if u["id"] == history["changed_by"]), None)
    return {
        **history,
        "changed_by_nama": user["nama"] if user else "Sistem",
        "changed_by_role": user["role"] if user else "",
    }


def enrich_report(report: dict, store: dict) -> dict:
    user = next((u for u in store["users"] if u["id"] == report["user_id"]), None)
    cat = next((c for c in store["categories"] if c["id"] == report["category_id"]), None)
    histories = [h for h in store["status_histories"] if h["report_id"] == report["id"]]
    foto = report.get("foto")
    return {
        **report,
        "pelapor_nama": user["nama"] if user else "Tidak diketahui",
        "kategori_nama": cat["nama"] if cat else "Umum",
        "riwayat_count": len(histories),
        "foto_url": f"/uploads/{foto}" if foto else None,
    }


def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            return jsonify({"error": "Silakan login terlebih dahulu."}), 401
        return fn(*args, **kwargs)
    return wrapper


def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            return jsonify({"error": "Silakan login terlebih dahulu."}), 401
        if session.get("role") != "administrator":
            return jsonify({"error": "Akses ditolak. Khusus Administrator."}), 403
        return fn(*args, **kwargs)
    return wrapper


@app.route("/api/health", methods=["GET"])
def health():
    return jsonify({
        "service": "Lacak Fasum Backend API",
        "status": "healthy",
        "storage": "JSON/dict (No Database)",
        "timestamp": now_iso(),
    }), 200


# ---------------- AUTH ----------------
@app.route("/api/auth/register", methods=["POST"])
def register():
    body = request.get_json(silent=True) or {}
    nama = (body.get("nama") or "").strip()
    email = (body.get("email") or "").strip().lower()
    password = body.get("password") or ""

    if not nama or not email or len(password) < 6:
        return jsonify({"error": "Nama, email, dan password minimal 6 karakter wajib diisi."}), 400

    store = load_store()
    if any(u["email"] == email for u in store["users"]):
        return jsonify({"error": "Email sudah terdaftar."}), 409

    user = {
        "id": next_id(store, "users"),
        "nama": nama,
        "email": email,
        "password_hash": hash_password(password),
        "role": "masyarakat",
        "created_at": now_iso(),
    }
    store["users"].append(user)
    save_store(store)
    return jsonify({"message": "Registrasi berhasil.", "user": sanitize_user(user)}), 201


@app.route("/api/auth/login", methods=["POST"])
def login():
    body = request.get_json(silent=True) or {}
    email = (body.get("email") or "").strip().lower()
    password = body.get("password") or ""

    store = load_store()
    user = next((u for u in store["users"] if u["email"] == email), None)
    if not user or not verify_password(password, user["password_hash"]):
        return jsonify({"error": "Email atau kata sandi salah."}), 401

    session["user_id"] = user["id"]
    session["role"] = user["role"]
    session["nama"] = user["nama"]
    return jsonify({"message": "Login berhasil.", "user": sanitize_user(user)}), 200


@app.route("/api/auth/logout", methods=["POST"])
def logout():
    session.clear()
    return jsonify({"message": "Logout berhasil."}), 200


@app.route("/api/auth/me", methods=["GET"])
@login_required
def me():
    store = load_store()
    user = next((u for u in store["users"] if u["id"] == session["user_id"]), None)
    if not user:
        session.clear()
        return jsonify({"error": "Sesi tidak valid."}), 401
    return jsonify({"user": sanitize_user(user)}), 200


# ---------------- DASHBOARD ----------------
@app.route("/api/dashboard", methods=["GET"])
@login_required
def dashboard():
    store = load_store()
    role = session.get("role")
    uid = session.get("user_id")

    reports = store["reports"] if role == "administrator" else [
        r for r in store["reports"] if r["user_id"] == uid
    ]
    summary = {
        "total": len(reports),
        "menunggu": sum(1 for r in reports if r["status"] == "Menunggu"),
        "diproses": sum(1 for r in reports if r["status"] == "Diproses"),
        "selesai": sum(1 for r in reports if r["status"] == "Selesai"),
    }
    recent = [enrich_report(r, store) for r in sorted(reports, key=lambda x: x["created_at"], reverse=True)[:5]]
    return jsonify({"summary": summary, "recent_reports": recent}), 200


# ---------------- CATEGORIES (CRUD) ----------------
@app.route("/api/categories", methods=["GET"])
def list_categories():
    store = load_store()
    return jsonify({"categories": store["categories"]}), 200


@app.route("/api/categories", methods=["POST"])
@admin_required
def create_category():
    body = request.get_json(silent=True) or {}
    nama = (body.get("nama") or "").strip()
    deskripsi = (body.get("deskripsi") or "").strip()
    if not nama:
        return jsonify({"error": "Nama kategori wajib diisi."}), 400
    store = load_store()
    cat = {"id": next_id(store, "categories"), "nama": nama, "deskripsi": deskripsi}
    store["categories"].append(cat)
    save_store(store)
    return jsonify({"message": "Kategori ditambahkan.", "category": cat}), 201


@app.route("/api/categories/<int:cat_id>", methods=["PUT"])
@admin_required
def update_category(cat_id: int):
    body = request.get_json(silent=True) or {}
    store = load_store()
    cat = next((c for c in store["categories"] if c["id"] == cat_id), None)
    if not cat:
        return jsonify({"error": "Kategori tidak ditemukan."}), 404
    if body.get("nama"):
        cat["nama"] = body["nama"].strip()
    if "deskripsi" in body:
        cat["deskripsi"] = (body["deskripsi"] or "").strip()
    save_store(store)
    return jsonify({"message": "Kategori diperbarui.", "category": cat}), 200


@app.route("/api/categories/<int:cat_id>", methods=["DELETE"])
@admin_required
def delete_category(cat_id: int):
    store = load_store()
    before = len(store["categories"])
    store["categories"] = [c for c in store["categories"] if c["id"] != cat_id]
    if len(store["categories"]) == before:
        return jsonify({"error": "Kategori tidak ditemukan."}), 404
    save_store(store)
    return jsonify({"message": "Kategori dihapus."}), 200


# ---------------- REPORTS (CRUD + Multi-Entity) ----------------
@app.route("/api/reports", methods=["GET"])
@login_required
def list_reports():
    store = load_store()
    role = session.get("role")
    uid = session.get("user_id")
    q = (request.args.get("q") or "").strip().lower()
    status_filter = (request.args.get("status") or "").strip()

    reports = store["reports"] if role == "administrator" else [
        r for r in store["reports"] if r["user_id"] == uid
    ]
    enriched = [enrich_report(r, store) for r in reports]
    if q:
        enriched = [
            r for r in enriched
            if q in r["judul"].lower() or q in r["lokasi"].lower() or q in r["kategori_nama"].lower()
        ]
    if status_filter in VALID_STATUSES:
        enriched = [r for r in enriched if r["status"] == status_filter]
    enriched.sort(key=lambda x: x["created_at"], reverse=True)
    return jsonify({"reports": enriched}), 200


@app.route("/api/uploads/<filename>", methods=["GET"])
def serve_upload(filename: str):
    if not SAFE_FILENAME_RE.match(filename):
        return jsonify({"error": "Nama file tidak valid."}), 400
    return send_from_directory(UPLOAD_DIR, filename)


@app.route("/api/reports", methods=["POST"])
@login_required
def create_report():
    body = request.get_json(silent=True) or {}
    judul = (body.get("judul") or "").strip()
    deskripsi = (body.get("deskripsi") or "").strip()
    lokasi = (body.get("lokasi") or "").strip()
    category_id = body.get("category_id")
    foto_data = body.get("foto")

    if not judul or not deskripsi or not lokasi or not category_id:
        return jsonify({"error": "Judul, kategori, deskripsi, dan lokasi wajib diisi."}), 400

    store = load_store()
    if not any(c["id"] == int(category_id) for c in store["categories"]):
        return jsonify({"error": "Kategori kerusakan tidak ditemukan."}), 400

    foto_filename = None
    if foto_data:
        try:
            foto_filename = _save_image_data_url(foto_data)
        except ValueError as err:
            return jsonify({"error": str(err)}), 400

    ts = now_iso()
    report = {
        "id": next_id(store, "reports"),
        "user_id": session["user_id"],
        "category_id": int(category_id),
        "judul": judul,
        "deskripsi": deskripsi,
        "lokasi": lokasi,
        "status": "Menunggu",
        "foto": foto_filename,
        "created_at": ts,
        "updated_at": ts,
    }
    store["reports"].append(report)
    store["status_histories"].append({
        "id": next_id(store, "status_histories"),
        "report_id": report["id"],
        "status": "Menunggu",
        "catatan": "Laporan dibuat oleh pengguna.",
        "changed_by": session["user_id"],
        "created_at": ts,
    })
    save_store(store)
    return jsonify({"message": "Laporan berhasil dibuat.", "report": enrich_report(report, store)}), 201


@app.route("/api/reports/<int:report_id>", methods=["GET"])
@login_required
def get_report(report_id: int):
    store = load_store()
    report = next((r for r in store["reports"] if r["id"] == report_id), None)
    if not report:
        return jsonify({"error": "Laporan tidak ditemukan."}), 404
    if session.get("role") != "administrator" and report["user_id"] != session["user_id"]:
        return jsonify({"error": "Tidak memiliki izin melihat laporan ini."}), 403
    histories = [
        enrich_history(h, store)
        for h in store["status_histories"]
        if h["report_id"] == report_id
    ]
    return jsonify({"report": enrich_report(report, store), "histories": histories}), 200


@app.route("/api/reports/<int:report_id>", methods=["PUT"])
@login_required
def update_report(report_id: int):
    body = request.get_json(silent=True) or {}
    store = load_store()
    report = next((r for r in store["reports"] if r["id"] == report_id), None)
    if not report:
        return jsonify({"error": "Laporan tidak ditemukan."}), 404
    if session.get("role") != "administrator":
        if report["user_id"] != session["user_id"]:
            return jsonify({"error": "Tidak memiliki izin mengubah laporan ini."}), 403
        if report["status"] != "Menunggu":
            return jsonify({"error": "Laporan yang sudah Diproses/Selesai tidak dapat diubah."}), 400

    for field in ("judul", "deskripsi", "lokasi"):
        if body.get(field):
            report[field] = body[field].strip()
    if body.get("category_id"):
        cid = int(body["category_id"])
        if not any(c["id"] == cid for c in store["categories"]):
            return jsonify({"error": "Kategori tidak valid."}), 400
        report["category_id"] = cid
    report["updated_at"] = now_iso()
    save_store(store)
    return jsonify({"message": "Laporan diperbarui.", "report": enrich_report(report, store)}), 200


@app.route("/api/reports/<int:report_id>", methods=["DELETE"])
@login_required
def delete_report(report_id: int):
    store = load_store()
    report = next((r for r in store["reports"] if r["id"] == report_id), None)
    if not report:
        return jsonify({"error": "Laporan tidak ditemukan."}), 404
    if session.get("role") != "administrator":
        if report["user_id"] != session["user_id"]:
            return jsonify({"error": "Tidak memiliki izin menghapus laporan ini."}), 403
        if report["status"] != "Menunggu":
            return jsonify({"error": "Hanya laporan berstatus Menunggu yang dapat dihapus."}), 400

    _remove_image_file(report.get("foto"))
    store["reports"] = [r for r in store["reports"] if r["id"] != report_id]
    store["status_histories"] = [h for h in store["status_histories"] if h["report_id"] != report_id]
    save_store(store)
    return jsonify({"message": "Laporan berhasil dihapus."}), 200


@app.route("/api/reports/<int:report_id>/status", methods=["PATCH"])
@admin_required
def update_report_status(report_id: int):
    body = request.get_json(silent=True) or {}
    new_status = (body.get("status") or "").strip()
    catatan = (body.get("catatan") or "").strip() or f"Status diubah menjadi {new_status}."
    if new_status not in VALID_STATUSES:
        return jsonify({"error": f"Status harus salah satu dari: {', '.join(VALID_STATUSES)}."}), 400

    store = load_store()
    report = next((r for r in store["reports"] if r["id"] == report_id), None)
    if not report:
        return jsonify({"error": "Laporan tidak ditemukan."}), 404

    ts = now_iso()
    report["status"] = new_status
    report["updated_at"] = ts
    history = {
        "id": next_id(store, "status_histories"),
        "report_id": report_id,
        "status": new_status,
        "catatan": catatan,
        "changed_by": session["user_id"],
        "created_at": ts,
    }
    store["status_histories"].append(history)
    save_store(store)
    return jsonify({
        "message": "Status laporan diperbarui dan dicatat di riwayat.",
        "report": enrich_report(report, store),
        "history": enrich_history(history, store),
    }), 200


# ---------------- USERS (CRUD Admin) ----------------
@app.route("/api/users", methods=["GET"])
@admin_required
def list_users():
    store = load_store()
    return jsonify({"users": [sanitize_user(u) for u in store["users"]]}), 200


# ---------------- FRONTEND STATIC ----------------
@app.route("/", methods=["GET"])
def serve_index():
    return send_from_directory(FRONTEND_DIR, "index.html")


@app.route("/<path:filename>", methods=["GET"])
def serve_frontend(filename: str):
    if filename.startswith("api/"):
        return jsonify({"error": "Endpoint tidak ditemukan."}), 404
    file_path = os.path.join(FRONTEND_DIR, filename)
    if os.path.isfile(file_path):
        return send_from_directory(FRONTEND_DIR, filename)
    return jsonify({"error": "Halaman tidak ditemukan."}), 404


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=True)
