document.addEventListener("DOMContentLoaded", () => {
    const loginView = document.getElementById("admin-login-view");
    const dashboardView = document.getElementById("admin-dashboard-view");
    const logoutBtn = document.getElementById("logout-btn");

    // Formulaire de connexion
    const loginForm = document.getElementById("admin-login-form");
    const passwordInput = document.getElementById("admin-password");
    const togglePasswordBtn = document.getElementById("toggle-password-btn");
    const loginError = document.getElementById("login-error");
    const loginSubmitBtn = document.getElementById("login-submit-btn");

    // Import Excel
    const excelForm = document.getElementById("excel-import-form");
    const excelFileInput = document.getElementById("excel-file-input");
    const excelImportBtn = document.getElementById("excel-import-btn");
    const excelFeedback = document.getElementById("excel-import-feedback");

    // Filtres & Table
    const searchInput = document.getElementById("admin-search-input");
    const deptFilter = document.getElementById("admin-dept-filter");
    const agencyFilter = document.getElementById("admin-agency-filter");
    const statusFilter = document.getElementById("admin-status-filter");
    const tbody = document.getElementById("admin-employees-tbody");
    const countBadge = document.getElementById("admin-count-badge");

    // Pagination
    const paginationBar = document.getElementById("admin-pagination-bar");
    const paginationInfo = document.getElementById("admin-pagination-info");
    const pageIndicator = document.getElementById("admin-page-indicator");
    const prevBtn = document.getElementById("admin-prev-btn");
    const nextBtn = document.getElementById("admin-next-btn");

    // Modale création / édition
    const openCreateBtn = document.getElementById("open-create-modal-btn");
    const modalEl = document.getElementById("employeeModal");
    const employeeModal = new bootstrap.Modal(modalEl);
    const modalTitle = document.getElementById("employeeModalLabel");
    const modalForm = document.getElementById("employee-modal-form");
    const modalError = document.getElementById("modal-error");
    const modalSaveBtn = document.getElementById("modal-save-btn");

    const fieldId = document.getElementById("modal-emp-id");
    const fieldFirstName = document.getElementById("modal-first-name");
    const fieldLastName = document.getElementById("modal-last-name");
    const fieldEmail = document.getElementById("modal-email");
    const fieldJobTitle = document.getElementById("modal-job-title");
    const fieldDepartment = document.getElementById("modal-department");
    const fieldAgency = document.getElementById("modal-agency");
    const fieldExtension = document.getElementById("modal-extension");
    const fieldPhone = document.getElementById("modal-phone");
    const fieldWhatsapp = document.getElementById("modal-whatsapp");
    const fieldPersonnalPhone = document.getElementById("modal-personnal-phone");
    const fieldIsActive = document.getElementById("modal-is-active");
    const activeWrapper = document.getElementById("modal-active-wrapper");

    const photoPreview = document.getElementById("modal-photo-preview");
    const photoInput = document.getElementById("modal-photo-input");
    const removePhotoCheckbox = document.getElementById("modal-remove-photo");
    const removePhotoWrapper = document.getElementById("remove-photo-wrapper");

    const deptDatalist = document.getElementById("departments-datalist");
    const agencyDatalist = document.getElementById("agencies-datalist");

    const FALLBACK_AVATAR_SVG =
        "data:image/svg+xml;utf8," +
        encodeURIComponent(
            `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120" fill="none">
                <rect width="120" height="120" fill="#eef2f6"/>
                <circle cx="60" cy="46" r="20" fill="#cbd5e1"/>
                <path d="M24 106c0-19.882 16.118-36 36-36s36 16.118 36 36" fill="#cbd5e1"/>
            </svg>`
        );

    const PAGE_SIZE = 15;
    let allEmployees = [];
    let filteredEmployees = [];
    let currentPage = 1;

    function escapeHtml(value) {
        if (value === null || value === undefined) return "";
        return String(value)
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#39;");
    }

    function showLoginView() {
        dashboardView.classList.add("d-none");
        logoutBtn.classList.add("d-none");
        loginView.classList.remove("d-none");
        passwordInput.value = "";
        loginError.classList.add("d-none");
        setTimeout(() => passwordInput.focus(), 50);
    }

    async function showDashboardView() {
        loginView.classList.add("d-none");
        dashboardView.classList.remove("d-none");
        logoutBtn.classList.remove("d-none");
        await loadAdminEmployees();
    }

    // -----------------------------------------------------------------------
    // Authentification Admin
    // -----------------------------------------------------------------------
    togglePasswordBtn.addEventListener("click", () => {
        const isPwd = passwordInput.type === "password";
        passwordInput.type = isPwd ? "text" : "password";
        togglePasswordBtn.innerHTML = isPwd
            ? `<i class="bi bi-eye-slash"></i>`
            : `<i class="bi bi-eye"></i>`;
    });

    loginForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        loginError.classList.add("d-none");
        const password = passwordInput.value;

        if (!password) {
            loginError.textContent = "Veuillez saisir le mot de passe administrateur.";
            loginError.classList.remove("d-none");
            return;
        }

        loginSubmitBtn.disabled = true;
        loginSubmitBtn.textContent = "Vérification…";

        try {
            await DirectoryAPI.request("/api/admin/login", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ password }),
            });
            await showDashboardView();
        } catch (err) {
            loginError.textContent = err.message;
            loginError.classList.remove("d-none");
        } finally {
            loginSubmitBtn.disabled = false;
            loginSubmitBtn.textContent = "Accéder à l'espace admin";
        }
    });

    logoutBtn.addEventListener("click", async () => {
        try {
            await DirectoryAPI.request("/api/admin/logout", { method: "POST" });
        } finally {
            showLoginView();
        }
    });

    // -----------------------------------------------------------------------
    // Import Excel de masse
    // -----------------------------------------------------------------------
    excelForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        const file = excelFileInput.files[0];
        if (!file) return;

        excelImportBtn.disabled = true;
        excelImportBtn.innerHTML = `<span class="spinner-border spinner-border-sm me-2"></span>Importation…`;
        excelFeedback.classList.add("d-none");

        const formData = new FormData();
        formData.append("file", file);

        try {
            const res = await DirectoryAPI.request("/api/admin/import", {
                method: "POST",
                body: formData,
            });

            const errorsHtml =
                res.errors && res.errors.length > 0
                    ? `<ul class="mb-0 mt-2 ps-3 small">${res.errors
                        .map((err) => `<li>${escapeHtml(err)}</li>`)
                        .join("")}</ul>`
                    : "";

            excelFeedback.className = "alert alert-success py-3 px-3 small rounded-3 mt-3 mb-0";
            excelFeedback.innerHTML = `
                <div class="fw-semibold">${escapeHtml(res.message)}</div>
                ${errorsHtml}
            `;
            excelForm.reset();
            await loadAdminEmployees();
        } catch (err) {
            excelFeedback.className = "alert alert-danger py-3 px-3 small rounded-3 mt-3 mb-0";
            excelFeedback.textContent = err.message;
        } finally {
            excelImportBtn.disabled = false;
            excelImportBtn.innerHTML = `<i class="bi bi-upload me-2"></i>Importer`;
        }
    });

    // -----------------------------------------------------------------------
    // Chargement, Filtrage & Pagination du Tableau
    // -----------------------------------------------------------------------
    function populateSelectOptions() {
        const currentDept = deptFilter.value;
        const currentAgency = agencyFilter.value;

        const depts = [...new Set(allEmployees.map((e) => e.department).filter(Boolean))].sort();
        const agencies = [...new Set(allEmployees.map((e) => e.agency).filter(Boolean))].sort();

        deptFilter.innerHTML = `<option value="">Tous les départements</option>` +
            depts.map((d) => `<option value="${escapeHtml(d)}">${escapeHtml(d)}</option>`).join("");
        deptFilter.value = depts.includes(currentDept) ? currentDept : "";

        agencyFilter.innerHTML = `<option value="">Toutes les agences</option>` +
            agencies.map((a) => `<option value="${escapeHtml(a)}">${escapeHtml(a)}</option>`).join("");
        agencyFilter.value = agencies.includes(currentAgency) ? currentAgency : "";

        deptDatalist.innerHTML = depts.map((d) => `<option value="${escapeHtml(d)}"></option>`).join("");
        agencyDatalist.innerHTML = agencies.map((a) => `<option value="${escapeHtml(a)}"></option>`).join("");
    }

    async function loadAdminEmployees() {
        try {
            const data = await DirectoryAPI.request("/api/admin/employees");
            allEmployees = data.employees || [];
            populateSelectOptions();
            applyFilters(1);
        } catch (err) {
            if (err.message.includes("401") || err.message.toLowerCase().includes("administrateur")) {
                showLoginView();
                return;
            }
            tbody.innerHTML = `
                <tr>
                    <td colspan="6" class="text-center py-4 text-danger small">${escapeHtml(err.message)}</td>
                </tr>`;
        }
    }

    function applyFilters(targetPage = 1) {
        const q = searchInput.value.trim().toLowerCase();
        const dept = deptFilter.value;
        const agency = agencyFilter.value;
        const status = statusFilter.value;

        filteredEmployees = allEmployees.filter((emp) => {
            const isActive = Number(emp.is_active) === 1;
            if (status === "active" && !isActive) return false;
            if (status === "inactive" && isActive) return false;
            if (dept && emp.department !== dept) return false;
            if (agency && emp.agency !== agency) return false;

            if (q) {
                const haystack = [
                    emp.first_name,
                    emp.last_name,
                    emp.email,
                    emp.job_title,
                    emp.department,
                    emp.agency,
                    emp.phone,
                    emp.extension,
                    emp.whatsapp_number,
                ]
                    .filter(Boolean)
                    .join(" ")
                    .toLowerCase();
                if (!haystack.includes(q)) return false;
            }
            return true;
        });

        countBadge.textContent =
            filteredEmployees.length <= 1
                ? `${filteredEmployees.length} fiche`
                : `${filteredEmployees.length} fiches`;

        renderTable(targetPage);
    }

    function renderTable(page) {
        const total = filteredEmployees.length;
        const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));
        currentPage = Math.min(Math.max(1, page), totalPages);

        if (total === 0) {
            paginationBar.classList.add("d-none");
            tbody.innerHTML = `
                <tr>
                    <td colspan="6" class="text-center py-5 text-secondary small">
                        Aucun collaborateur ne correspond aux critères sélectionnés.
                    </td>
                </tr>`;
            return;
        }

        const start = (currentPage - 1) * PAGE_SIZE;
        const pageItems = filteredEmployees.slice(start, start + PAGE_SIZE);

        tbody.innerHTML = pageItems
            .map((emp) => {
                const fullName = `${emp.first_name} ${emp.last_name}`;
                const photoUrl = emp.photo_url || FALLBACK_AVATAR_SVG;
                const isActive = Number(emp.is_active) === 1;

                const phones = [
                    emp.phone ? `<div>${escapeHtml(emp.phone)}</div>` : "",
                    emp.whatsapp_number
                        ? `<div class="text-muted small">WA : ${escapeHtml(emp.whatsapp_number)}</div>`
                        : "",
                ]
                    .filter(Boolean)
                    .join("") || `<span class="text-muted">—</span>`;

                return `
                    <tr>
                        <td class="ps-4">
                            <div class="d-flex align-items-center gap-3">
                                <img
                                    src="${escapeHtml(photoUrl)}"
                                    alt="${escapeHtml(fullName)}"
                                    class="admin-row-avatar flex-shrink-0"
                                    onerror="this.onerror=null; this.src='${FALLBACK_AVATAR_SVG}';"
                                />
                                <div class="min-w-0">
                                    <div class="fw-semibold text-dark text-truncate">${escapeHtml(fullName)}</div>
                                    <div class="small text-secondary text-truncate">${escapeHtml(emp.email)}</div>
                                </div>
                            </div>
                        </td>
                        <td>
                            <div class="text-dark">${escapeHtml(emp.job_title)}</div>
                            <div class="small text-secondary">${escapeHtml(emp.department)}</div>
                        </td>
                        <td>
                            <div class="text-dark">${emp.agency ? escapeHtml(emp.agency) : "—"}</div>
                            <div class="small text-secondary">${emp.extension ? `Poste ${escapeHtml(emp.extension)}` : ""}</div>
                        </td>
                        <td>${phones}</td>
                        <td>
                            <span class="status-indicator">
                                <span class="status-dot ${isActive ? "" : "status-dot--inactive"}"></span>
                                ${isActive ? "Actif" : "Archivé"}
                            </span>
                        </td>
                        <td class="text-end pe-4 text-nowrap">
                            <button
                                type="button"
                                class="btn btn-sm btn-outline-secondary rounded-3 px-3 me-1 js-edit-btn"
                                data-id="${emp.id}"
                            >
                                Modifier
                            </button>
                            ${
                    isActive
                        ? `<button
                                        type="button"
                                        class="btn btn-sm btn-link text-danger text-decoration-none px-2 js-archive-btn"
                                        data-id="${emp.id}"
                                        data-name="${escapeHtml(fullName)}"
                                        title="Archiver cette fiche"
                                       >
                                        Archiver
                                       </button>`
                        : ""
                }
                        </td>
                    </tr>
                `;
            })
            .join("");

        if (totalPages <= 1) {
            paginationBar.classList.add("d-none");
        } else {
            paginationBar.classList.remove("d-none");
            const end = Math.min(start + PAGE_SIZE, total);
            paginationInfo.textContent = `Affichage ${start + 1}–${end} sur ${total}`;
            pageIndicator.textContent = `Page ${currentPage} / ${totalPages}`;
            prevBtn.disabled = currentPage <= 1;
            nextBtn.disabled = currentPage >= totalPages;
        }
    }

    searchInput.addEventListener("input", () => applyFilters(1));
    deptFilter.addEventListener("change", () => applyFilters(1));
    agencyFilter.addEventListener("change", () => applyFilters(1));
    statusFilter.addEventListener("change", () => applyFilters(1));

    prevBtn.addEventListener("click", () => renderTable(currentPage - 1));
    nextBtn.addEventListener("click", () => renderTable(currentPage + 1));

    // -----------------------------------------------------------------------
    // Modale : Création & Édition
    // -----------------------------------------------------------------------
    function openCreateModal() {
        modalTitle.textContent = "Ajouter un collaborateur";
        modalError.classList.add("d-none");
        modalForm.reset();

        fieldId.value = "";
        fieldEmail.readOnly = false;
        fieldEmail.classList.remove("bg-light");
        photoPreview.src = FALLBACK_AVATAR_SVG;
        removePhotoCheckbox.checked = false;
        removePhotoWrapper.classList.add("d-none");
        activeWrapper.classList.add("d-none");

        employeeModal.show();
    }

    function openEditModal(emp) {
        modalTitle.textContent = `Modifier — ${emp.first_name} ${emp.last_name}`;
        modalError.classList.add("d-none");
        modalForm.reset();

        fieldId.value = emp.id;
        fieldFirstName.value = emp.first_name || "";
        fieldLastName.value = emp.last_name || "";
        fieldEmail.value = emp.email || "";
        fieldEmail.readOnly = true;
        fieldEmail.classList.add("bg-light");
        fieldJobTitle.value = emp.job_title || "";
        fieldDepartment.value = emp.department || "";
        fieldAgency.value = emp.agency || "";
        fieldExtension.value = emp.extension || "";
        fieldPhone.value = emp.phone || "";
        fieldWhatsapp.value = emp.whatsapp_number || "";
        fieldPersonnalPhone.value = emp.personnal_phone || "";
        fieldIsActive.checked = Number(emp.is_active) === 1;

        photoPreview.src = emp.photo_url || FALLBACK_AVATAR_SVG;
        photoPreview.onerror = () => {
            photoPreview.onerror = null;
            photoPreview.src = FALLBACK_AVATAR_SVG;
        };

        removePhotoCheckbox.checked = false;
        removePhotoWrapper.classList.remove("d-none");
        activeWrapper.classList.remove("d-none");

        employeeModal.show();
    }

    openCreateBtn.addEventListener("click", openCreateModal);

    photoInput.addEventListener("change", () => {
        const file = photoInput.files[0];
        if (!file) return;
        removePhotoCheckbox.checked = false;
        const reader = new FileReader();
        reader.onload = (ev) => {
            photoPreview.src = ev.target.result;
        };
        reader.readAsDataURL(file);
    });

    removePhotoCheckbox.addEventListener("change", () => {
        if (removePhotoCheckbox.checked) {
            photoInput.value = "";
            photoPreview.src = FALLBACK_AVATAR_SVG;
        }
    });

    tbody.addEventListener("click", async (e) => {
        const editBtn = e.target.closest(".js-edit-btn");
        if (editBtn) {
            const id = Number(editBtn.dataset.id);
            const emp = allEmployees.find((item) => item.id === id);
            if (emp) openEditModal(emp);
            return;
        }

        const archiveBtn = e.target.closest(".js-archive-btn");
        if (archiveBtn) {
            const id = Number(archiveBtn.dataset.id);
            const name = archiveBtn.dataset.name;
            if (!window.confirm(`Archiver la fiche de ${name} ? Elle ne sera plus visible dans l'annuaire public.`)) {
                return;
            }
            try {
                await DirectoryAPI.request(`/api/employees/${id}`, { method: "DELETE" });
                await loadAdminEmployees();
            } catch (err) {
                alert(err.message);
            }
        }
    });

    modalForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        modalError.classList.add("d-none");

        const empId = fieldId.value.trim();
        const isEdit = Boolean(empId);

        const formData = new FormData();
        formData.append("first_name", fieldFirstName.value.trim());
        formData.append("last_name", fieldLastName.value.trim());
        if (!isEdit) {
            formData.append("email", fieldEmail.value.trim());
        }
        formData.append("job_title", fieldJobTitle.value.trim());
        formData.append("department", fieldDepartment.value.trim());
        formData.append("agency", fieldAgency.value.trim());
        formData.append("extension", fieldExtension.value.trim());
        formData.append("phone", fieldPhone.value.trim());
        formData.append("whatsapp_number", fieldWhatsapp.value.trim());
        formData.append("personnal_phone", fieldPersonnalPhone.value.trim());

        if (isEdit) {
            formData.append("is_active", fieldIsActive.checked ? "1" : "0");
            if (removePhotoCheckbox.checked) {
                formData.append("remove_photo", "true");
            }
        }

        if (photoInput.files[0]) {
            formData.append("photo", photoInput.files[0]);
        }

        modalSaveBtn.disabled = true;
        modalSaveBtn.textContent = "Enregistrement…";

        try {
            const url = isEdit ? `/api/employees/${encodeURIComponent(empId)}` : "/api/employees";
            const method = isEdit ? "PUT" : "POST";

            await DirectoryAPI.request(url, {
                method,
                body: formData,
            });

            employeeModal.hide();
            await loadAdminEmployees();
        } catch (err) {
            modalError.textContent = err.message;
            modalError.classList.remove("d-none");
        } finally {
            modalSaveBtn.disabled = false;
            modalSaveBtn.textContent = "Enregistrer";
        }
    });

    // -----------------------------------------------------------------------
    // Initialisation : vérification de la session admin
    // -----------------------------------------------------------------------
    (async () => {
        try {
            const status = await DirectoryAPI.request("/api/admin/status");
            if (status && status.is_admin) {
                await showDashboardView();
            } else {
                showLoginView();
            }
        } catch {
            showLoginView();
        }
    })();
});