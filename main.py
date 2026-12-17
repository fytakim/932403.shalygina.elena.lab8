import sqlite3
from pathlib import Path
from flask import Flask, jsonify, request, send_from_directory
from werkzeug.utils import secure_filename

import db

UPLOAD_DIR = Path("uploads")
ALLOWED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg"}

app = Flask(__name__, static_folder="static", static_url_path="")


def error_response(message: str, status: int):
    return jsonify({"detail": message}), status


def save_uploaded_file(file_storage) -> str:
    raw_name = secure_filename(file_storage.filename or "")
    if not raw_name:
        raise ValueError("Некорректное имя файла")

    ext = Path(raw_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ValueError("Разрешены только изображения: png, jpg, jpeg, gif, webp, svg")

    UPLOAD_DIR.mkdir(exist_ok=True)
    stem = Path(raw_name).stem
    target = UPLOAD_DIR / raw_name
    counter = 1
    while target.exists():
        target = UPLOAD_DIR / f"{stem}_{counter}{ext}"
        counter += 1

    file_storage.save(target)
    return target.name


def parse_album_id(raw_value):
    if raw_value in (None, "", "null"):
        return None
    try:
        return int(raw_value)
    except (TypeError, ValueError):
        raise ValueError("album_id должен быть числом")


@app.get("/")
def index():
    return app.send_static_file("index.html")


@app.get("/uploads/<path:filename>")
def uploaded_file(filename: str):
    return send_from_directory(UPLOAD_DIR, filename)


# --- Альбомы ---

@app.get("/api/albums")
def list_albums():
    return jsonify(db.get_albums())


@app.post("/api/albums")
def add_album():
    data = request.get_json(silent=True) or {}
    name = str(data.get("name", "")).strip()
    if not name:
        return error_response("Название альбома не может быть пустым", 400)
    try:
        return jsonify(db.create_album(name)), 201
    except sqlite3.IntegrityError:
        return error_response("Альбом с таким названием уже существует", 409)


@app.patch("/api/albums/<int:album_id>")
def edit_album(album_id: int):
    data = request.get_json(silent=True) or {}
    name = str(data.get("name", "")).strip()
    if not name:
        return error_response("Название альбома не может быть пустым", 400)
    try:
        updated = db.update_album(album_id, name)
    except sqlite3.IntegrityError:
        return error_response("Альбом с таким названием уже существует", 409)
    if not updated:
        return error_response("Альбом не найден", 404)
    return jsonify(updated)


@app.delete("/api/albums/<int:album_id>")
def remove_album(album_id: int):
    if not db.delete_album(album_id):
        return error_response("Альбом не найден", 404)
    return jsonify({"deleted": True, "id": album_id})


# --- Фотографии ---

@app.get("/api/photos")
def list_photos():
    album_id_raw = request.args.get("album_id")
    try:
        album_id = parse_album_id(album_id_raw)
    except ValueError as err:
        return error_response(str(err), 400)

    tag = (request.args.get("tag") or "").strip() or None
    sort = request.args.get("sort", "newest")
    if sort not in ("newest", "oldest"):
        return error_response("sort должен быть newest или oldest", 400)

    try:
        page = max(1, int(request.args.get("page", 1)))
        limit = min(50, max(1, int(request.args.get("limit", 6))))
    except ValueError:
        return error_response("page и limit должны быть числами", 400)

    return jsonify(
        db.get_photos(album_id=album_id, tag=tag, sort=sort, page=page, limit=limit)
    )


@app.post("/api/photos")
def add_photo():
    is_multipart = request.content_type and "multipart/form-data" in request.content_type
    data = request.form if is_multipart else (request.get_json(silent=True) or {})
    uploaded = request.files.get("file") if is_multipart else None

    try:
        album_id = parse_album_id(data.get("album_id"))
        if uploaded and uploaded.filename:
            filename = save_uploaded_file(uploaded)
        else:
            filename = str(data.get("filename", "")).strip()
            if not filename:
                return error_response("Выберите файл или укажите filename", 400)
    except ValueError as err:
        return error_response(str(err), 400)

    try:
        photo = db.create_photo(
            filename=filename,
            caption=str(data.get("caption", "")).strip(),
            tags=str(data.get("tags", "")).strip(),
            album_id=album_id,
        )
        return jsonify(photo), 201
    except sqlite3.IntegrityError:
        return error_response("Указанный альбом не существует", 400)


@app.patch("/api/photos/<int:photo_id>")
def edit_photo(photo_id: int):
    is_multipart = request.content_type and "multipart/form-data" in request.content_type
    data = request.form if is_multipart else (request.get_json(silent=True) or {})
    uploaded = request.files.get("file") if is_multipart else None

    try:
        filename = None
        if uploaded and uploaded.filename:
            filename = save_uploaded_file(uploaded)
        elif "filename" in data:
            filename = str(data["filename"]).strip()
            if not filename:
                return error_response("Имя файла (filename) не может быть пустым", 400)

        album_id_provided = "album_id" in data
        album_id = parse_album_id(data.get("album_id")) if album_id_provided else None
    except ValueError as err:
        return error_response(str(err), 400)

    caption = str(data["caption"]).strip() if "caption" in data else None
    tags = str(data["tags"]).strip() if "tags" in data else None

    try:
        updated = db.update_photo(
            photo_id=photo_id,
            filename=filename,
            caption=caption,
            tags=tags,
            album_id=album_id,
            album_id_provided=album_id_provided,
        )
    except sqlite3.IntegrityError:
        return error_response("Указанный альбом не существует", 400)

    if not updated:
        return error_response("Фотография не найдена", 404)
    return jsonify(updated)


@app.delete("/api/photos/<int:photo_id>")
def remove_photo(photo_id: int):
    if not db.delete_photo(photo_id):
        return error_response("Фотография не найдена", 404)
    return jsonify({"deleted": True, "id": photo_id})


UPLOAD_DIR.mkdir(exist_ok=True)
db.init_db()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8000, debug=True)
