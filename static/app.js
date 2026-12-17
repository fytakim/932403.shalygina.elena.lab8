const state = {
    page: 1,
    pages: 1,
    editingPhotoId: null,
    viewingPhoto: null,
    albums: [],
};

const statusMsg = document.getElementById("status-msg");
const photosGrid = document.getElementById("photos-grid");
const filterAlbum = document.getElementById("filter-album");
const filterTag = document.getElementById("filter-tag");
const sortOrder = document.getElementById("sort-order");
const pageInfo = document.getElementById("page-info");
const prevPageBtn = document.getElementById("prev-page");
const nextPageBtn = document.getElementById("next-page");
const albumsList = document.getElementById("albums-list");

const viewDialog = document.getElementById("view-dialog");
const photoDialog = document.getElementById("photo-dialog");
const photoForm = document.getElementById("photo-form");

function showStatus(text, isOk = false) {
    statusMsg.textContent = text;
    statusMsg.className = isOk ? "status ok" : "status";
}

async function apiRequest(url, options = {}) {
    const isFormData = options.body instanceof FormData;
    const headers = isFormData ? {} : { "Content-Type": "application/json" };
    const res = await fetch(url, {
        headers: { ...headers, ...(options.headers || {}) },
        ...options,
    });
    const data = await res.json();
    if (!res.ok) {
        throw new Error(data.detail || `Ошибка HTTP ${res.status}`);
    }
    return data;
}

function buildPreview(box, photo) {
    const baseClass = box.classList.contains("large") ? "preview-box large" : "preview-box";
    box.className = baseClass;
    box.innerHTML = "";

    const img = document.createElement("img");
    img.src = `/uploads/${encodeURIComponent(photo.filename)}`;
    img.alt = photo.caption || photo.filename;
    img.onerror = () => {
        box.className = `${baseClass} tone-${photo.id % 5}`;
        box.innerHTML = "";

        const fallback = document.createElement("div");
        fallback.className = "preview-fallback";

        const icon = document.createElement("span");
        icon.className = "preview-icon";
        icon.textContent = "🖼️";

        const name = document.createElement("span");
        name.textContent = photo.filename;

        fallback.append(icon, name);
        box.appendChild(fallback);
    };

    box.appendChild(img);
}

// --- Табы ---
document.querySelectorAll(".tab").forEach((btn) => {
    btn.addEventListener("click", () => {
        const target = btn.dataset.tab;
        document.querySelectorAll(".tab").forEach((t) => {
            const active = t === btn;
            t.classList.toggle("active", active);
            t.setAttribute("aria-selected", String(active));
        });
        document.getElementById("tab-photos").classList.toggle("hidden", target !== "photos");
        document.getElementById("tab-albums").classList.toggle("hidden", target !== "albums");
        showStatus("");
    });
});

// --- Альбомы ---
async function loadAlbums() {
    try {
        state.albums = await apiRequest("/api/albums");
        renderAlbumSelects();
        renderAlbumsList();
    } catch (err) {
        showStatus(err.message);
    }
}

function renderAlbumSelects() {
    const currentFilter = filterAlbum.value;
    const photoAlbumSelect = document.getElementById("photo-album");
    const currentFormAlbum = photoAlbumSelect.value;

    filterAlbum.innerHTML = "";
    const allOpt = document.createElement("option");
    allOpt.value = "";
    allOpt.textContent = "Все альбомы";
    filterAlbum.appendChild(allOpt);

    photoAlbumSelect.innerHTML = "";
    const noneOpt = document.createElement("option");
    noneOpt.value = "";
    noneOpt.textContent = "Без альбома";
    photoAlbumSelect.appendChild(noneOpt);

    for (const album of state.albums) {
        const opt1 = document.createElement("option");
        opt1.value = String(album.id);
        opt1.textContent = album.name;
        filterAlbum.appendChild(opt1);

        const opt2 = document.createElement("option");
        opt2.value = String(album.id);
        opt2.textContent = album.name;
        photoAlbumSelect.appendChild(opt2);
    }

    filterAlbum.value = currentFilter;
    photoAlbumSelect.value = currentFormAlbum;
}

function renderAlbumsList() {
    albumsList.innerHTML = "";
    if (state.albums.length === 0) {
        const empty = document.createElement("li");
        empty.className = "meta";
        empty.textContent = "Альбомов пока нет.";
        albumsList.appendChild(empty);
        return;
    }

    for (const album of state.albums) {
        const li = document.createElement("li");
        li.className = "album-item";

        const nameSpan = document.createElement("span");
        nameSpan.textContent = album.name;

        const actions = document.createElement("div");
        actions.className = "album-actions";

        const renameBtn = document.createElement("button");
        renameBtn.type = "button";
        renameBtn.textContent = "Переименовать";
        renameBtn.addEventListener("click", () => renameAlbum(album));

        const delBtn = document.createElement("button");
        delBtn.type = "button";
        delBtn.className = "danger";
        delBtn.textContent = "Удалить";
        delBtn.addEventListener("click", () => deleteAlbum(album.id));

        actions.append(renameBtn, delBtn);
        li.append(nameSpan, actions);
        albumsList.appendChild(li);
    }
}

document.getElementById("album-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const input = document.getElementById("new-album-name");
    try {
        await apiRequest("/api/albums", {
            method: "POST",
            body: JSON.stringify({ name: input.value }),
        });
        input.value = "";
        showStatus("Альбом создан", true);
        await loadAlbums();
    } catch (err) {
        showStatus(err.message);
    }
});

async function renameAlbum(album) {
    const newName = prompt("Новое название альбома:", album.name);
    if (newName === null) return;
    try {
        await apiRequest(`/api/albums/${album.id}`, {
            method: "PATCH",
            body: JSON.stringify({ name: newName }),
        });
        showStatus("Альбом переименован", true);
        await loadAlbums();
        await loadPhotos();
    } catch (err) {
        showStatus(err.message);
    }
}

async function deleteAlbum(albumId) {
    if (!confirm("Удалить альбом? Фотографии останутся без альбома.")) return;
    try {
        await apiRequest(`/api/albums/${albumId}`, { method: "DELETE" });
        showStatus("Альбом удалён", true);
        await loadAlbums();
        await loadPhotos();
    } catch (err) {
        showStatus(err.message);
    }
}

// --- Фотографии ---
async function loadPhotos() {
    const params = new URLSearchParams({
        sort: sortOrder.value,
        page: String(state.page),
        limit: "6",
    });
    if (filterAlbum.value) params.set("album_id", filterAlbum.value);
    if (filterTag.value.trim()) params.set("tag", filterTag.value.trim());

    try {
        const data = await apiRequest(`/api/photos?${params.toString()}`);
        state.pages = data.pages;
        renderPhotos(data.items);
        pageInfo.textContent = `Стр. ${data.page} из ${data.pages} (всего: ${data.total})`;
        prevPageBtn.disabled = data.page <= 1;
        nextPageBtn.disabled = data.page >= data.pages;
    } catch (err) {
        showStatus(err.message);
    }
}

function renderPhotos(items) {
    photosGrid.innerHTML = "";
    if (items.length === 0) {
        const p = document.createElement("p");
        p.className = "meta";
        p.textContent = "Фотографии не найдены.";
        photosGrid.appendChild(p);
        return;
    }

    for (const photo of items) {
        const card = document.createElement("article");
        card.className = "card";
        card.tabIndex = 0;
        card.addEventListener("click", () => openViewDialog(photo));
        card.addEventListener("keydown", (e) => {
            if (e.key === "Enter") openViewDialog(photo);
        });

        const preview = document.createElement("div");
        preview.className = "preview-box";
        buildPreview(preview, photo);

        const body = document.createElement("div");
        body.className = "card-body";

        const title = document.createElement("p");
        title.className = "card-title";
        title.textContent = photo.caption || photo.filename;

        const meta = document.createElement("p");
        meta.className = "meta";
        meta.textContent = photo.album_name || "Без альбома";

        body.append(title, meta);

        if (photo.tags) {
            const tagsRow = document.createElement("div");
            tagsRow.className = "tags-row";
            for (const rawTag of photo.tags.split(",")) {
                const clean = rawTag.trim();
                if (!clean) continue;
                const badge = document.createElement("span");
                badge.className = "tag-badge";
                badge.textContent = `#${clean}`;
                badge.title = "Фильтровать по тегу";
                badge.addEventListener("click", (e) => {
                    e.stopPropagation();
                    filterTag.value = clean;
                    state.page = 1;
                    loadPhotos();
                });
                tagsRow.appendChild(badge);
            }
            body.appendChild(tagsRow);
        }

        card.append(preview, body);
        photosGrid.appendChild(card);
    }
}

// Фильтры и пагинация
filterAlbum.addEventListener("change", () => {
    state.page = 1;
    loadPhotos();
});
sortOrder.addEventListener("change", () => {
    state.page = 1;
    loadPhotos();
});
filterTag.addEventListener("input", () => {
    state.page = 1;
    loadPhotos();
});
prevPageBtn.addEventListener("click", () => {
    if (state.page > 1) {
        state.page -= 1;
        loadPhotos();
    }
});
nextPageBtn.addEventListener("click", () => {
    if (state.page < state.pages) {
        state.page += 1;
        loadPhotos();
    }
});

// --- Модалка просмотра ---
function openViewDialog(photo) {
    state.viewingPhoto = photo;
    document.getElementById("view-title").textContent = photo.filename;
    const previewBox = document.getElementById("view-preview");
    previewBox.className = "preview-box large";
    buildPreview(previewBox, photo);
    document.getElementById("view-caption").textContent = photo.caption || "Без подписи";
    const albumText = photo.album_name || "Без альбома";
    const tagsText = photo.tags || "нет";
    document.getElementById("view-meta").textContent =
        `Альбом: ${albumText} · Теги: ${tagsText} · ${photo.created_at}`;
    viewDialog.showModal();
}

document.getElementById("close-view-btn").addEventListener("click", () => viewDialog.close());

document.getElementById("edit-from-view-btn").addEventListener("click", () => {
    const photo = state.viewingPhoto;
    viewDialog.close();
    if (photo) openPhotoForm(photo);
});

document.getElementById("delete-from-view-btn").addEventListener("click", async () => {
    const photo = state.viewingPhoto;
    if (!photo || !confirm("Удалить эту фотографию?")) return;
    try {
        await apiRequest(`/api/photos/${photo.id}`, { method: "DELETE" });
        viewDialog.close();
        showStatus("Фотография удалена", true);
        await loadPhotos();
    } catch (err) {
        showStatus(err.message);
    }
});

// --- Модалка добавления/редактирования ---
function openPhotoForm(photo = null) {
    state.editingPhotoId = photo ? photo.id : null;
    document.getElementById("photo-dialog-title").textContent =
        photo ? "Редактировать фото" : "Добавить фото";
    document.getElementById("photo-file").value = "";
    document.getElementById("photo-filename").value = photo ? photo.filename : "";
    document.getElementById("photo-album").value = photo && photo.album_id ? String(photo.album_id) : "";
    document.getElementById("photo-caption").value = photo ? photo.caption : "";
    document.getElementById("photo-tags").value = photo ? photo.tags : "";
    photoDialog.showModal();
}

document.getElementById("add-photo-btn").addEventListener("click", () => openPhotoForm());
document.getElementById("close-form-btn").addEventListener("click", () => photoDialog.close());
document.getElementById("cancel-form-btn").addEventListener("click", () => photoDialog.close());

photoForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const formData = new FormData();
    const fileInput = document.getElementById("photo-file");
    if (fileInput.files[0]) {
        formData.append("file", fileInput.files[0]);
    }
    formData.append("filename", document.getElementById("photo-filename").value);
    formData.append("album_id", document.getElementById("photo-album").value);
    formData.append("caption", document.getElementById("photo-caption").value);
    formData.append("tags", document.getElementById("photo-tags").value);

    try {
        if (state.editingPhotoId) {
            await apiRequest(`/api/photos/${state.editingPhotoId}`, {
                method: "PATCH",
                body: formData,
            });
            showStatus("Фотография обновлена", true);
        } else {
            await apiRequest("/api/photos", {
                method: "POST",
                body: formData,
            });
            state.page = 1;
            showStatus("Фотография добавлена", true);
        }
        photoDialog.close();
        await loadPhotos();
    } catch (err) {
        showStatus(err.message);
    }
});

// Старт
(async function init() {
    await loadAlbums();
    await loadPhotos();
})();
