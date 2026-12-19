document.addEventListener("DOMContentLoaded", () => {
    const searchInput = document.getElementById("search-input");
    const departmentSelect = document.getElementById("department-filter");
    const agencySelect = document.getElementById("agency-filter");
    const clearFiltersBtn = document.getElementById("clear-filters-btn");
    const grid = document.getElementById("directory-grid");
    const emptyState = document.getElementById("empty-state");
    const resultsCounter = document.getElementById("results-counter");
    const resetBtn = document.getElementById("reset-filters-btn");

    const paginationBar = document.getElementById("pagination-bar");
    const paginationInfo = document.getElementById("pagination-info");
    const prevPageBtn = document.getElementById("prev-page-btn");
    const nextPageBtn = document.getElementById("next-page-btn");
    const pageNumbers = document.getElementById("page-numbers");

    const PER_PAGE = 12;
    let currentPage = 1;
    let requestGeneration = 0;
    let totalPages = 1;
    let debounceTimer = null;

    const FALLBACK_AVATAR_SVG =
        "data:image/svg+xml;utf8," +
        encodeURIComponent(
            `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120" fill="none">
                <rect width="120" height="120" fill="#eef2f6"/>
                <circle cx="60" cy="46" r="20" fill="#cbd5e1"/>
                <path d="M24 106c0-19.882 16.118-36 36-36s36 16.118 36 36" fill="#cbd5e1"/>
            </svg>`
        );

    function escapeHtml(value) {
        if (value === null || value === undefined) return "";
        return String(value)
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#39;");
    }

    function sanitizePhoneHref(raw) {
        return raw ? String(raw).replace(/[^\d+]/g, "") : "";
    }

    function updateClearButtonState() {
        if (!clearFiltersBtn) return;
        const hasActiveFilter = Boolean(
            searchInput.value.trim() || departmentSelect.value || agencySelect.value
        );
        clearFiltersBtn.classList.toggle("mupeci-clear-btn--active", hasActiveFilter);
    }

    function resetAllFilters() {
        searchInput.value = "";
        departmentSelect.value = "";
        agencySelect.value = "";
        updateClearButtonState();
        refreshEmployees(1);
    }

    function renderValue(value) {
        if (!value || !String(value).trim()) {
            return `<span class="emp-field-value emp-field-empty">—</span>`;
        }
        const safe = escapeHtml(value);
        return `<span class="emp-field-value text-truncate" title="${safe}">${safe}</span>`;
    }

    function renderPhoneValue(phone) {
        if (!phone || !String(phone).trim()) {
            return `<span class="emp-field-value emp-field-empty">—</span>`;
        }
        const safe = escapeHtml(phone);
        const href = sanitizePhoneHref(phone);
        return `<a href="tel:${escapeHtml(href)}" class="emp-field-value emp-field-link text-truncate" title="${safe}">${safe}</a>`;
    }

    function renderSkeletons(count = 6) {
        grid.classList.remove("d-none");
        emptyState.classList.add("d-none");
        paginationBar.classList.add("d-none");
        grid.innerHTML = Array.from({ length: count })
            .map(
                () => `
                <div class="col-12 col-md-6 col-lg-4">
                    <div class="skeleton-card" aria-hidden="true"></div>
                </div>`
            )
            .join("");
    }

    function renderCard(emp) {
        const fullName = `${emp.first_name} ${emp.last_name}`;
        const photoUrl = emp.photo_url || FALLBACK_AVATAR_SVG;
        const profileUrl = `/profile/${encodeURIComponent(emp.id)}`;
        const safeEmail = escapeHtml(emp.email);

        return `
            <div class="col-12 col-md-6 col-lg-4">
                <article class="card h-100 border emp-card">
                    <div class="card-body p-4 d-flex flex-column justify-content-between">
                        <div>
                            <div class="d-flex align-items-center gap-3 mb-3 pb-1">
                                <a href="${profileUrl}" class="flex-shrink-0" tabindex="-1" aria-hidden="true">
                                    <img
                                        src="${escapeHtml(photoUrl)}"
                                        alt="Photo de ${escapeHtml(fullName)}"
                                        class="emp-avatar"
                                        loading="lazy"
                                        onerror="this.onerror=null; this.src='${FALLBACK_AVATAR_SVG}';"
                                    />
                                </a>
                                <div class="min-w-0 flex-grow-1">
                                    <h2 class="fs-6 fw-semibold mb-1 text-truncate">
                                        <a href="${profileUrl}" class="emp-name-link" title="${escapeHtml(fullName)}">
                                            ${escapeHtml(fullName)}
                                        </a>
                                    </h2>
                                    <p class="small text-secondary mb-0 text-truncate" title="${escapeHtml(emp.job_title)}">
                                        ${escapeHtml(emp.job_title)}
                                    </p>
                                </div>
                            </div>

                            <div class="emp-details">
                                <div class="row g-3">
                                    <div class="col-6">
                                        <span class="emp-field-label">Département</span>
                                        ${renderValue(emp.department)}
                                    </div>
                                    <div class="col-6">
                                        <span class="emp-field-label">Agence</span>
                                        ${renderValue(emp.agency)}
                                    </div>
                                    <div class="col-6">
                                        <span class="emp-field-label">Poste interne</span>
                                        ${renderValue(emp.extension)}
                                    </div>
                                    <div class="col-6">
                                        <span class="emp-field-label">Téléphone pro</span>
                                        ${renderPhoneValue(emp.phone)}
                                    </div>
                                    <div class="col-12">
                                        <span class="emp-field-label">E-mail</span>
                                        <a href="mailto:${safeEmail}" class="emp-field-value emp-field-link text-truncate" title="${safeEmail}">
                                            ${safeEmail}
                                        </a>
                                    </div>
                                </div>
                            </div>
                        </div>

                        <div class="mt-4 pt-3 border-top border-light-subtle d-flex justify-content-end">
                            <a href="${profileUrl}" class="fiche-link">
                                Consulter la fiche <i class="bi bi-arrow-right"></i>
                            </a>
                        </div>
                    </div>
                </article>
            </div>
        `;
    }

    function renderPagination(total, page, pages) {
        if (pages <= 1) {
            paginationBar.classList.add("d-none");
            return;
        }

        paginationBar.classList.remove("d-none");
        const startIdx = (page - 1) * PER_PAGE + 1;
        const endIdx = Math.min(page * PER_PAGE, total);
        paginationInfo.textContent = `Affichage ${startIdx}–${endIdx} sur ${total} collaborateurs`;

        prevPageBtn.disabled = page <= 1;
        nextPageBtn.disabled = page >= pages;

        const maxButtons = 5;
        let startPage = Math.max(1, page - Math.floor(maxButtons / 2));
        let endPage = Math.min(pages, startPage + maxButtons - 1);
        if (endPage - startPage + 1 < maxButtons) {
            startPage = Math.max(1, endPage - maxButtons + 1);
        }

        const buttons = [];
        for (let p = startPage; p <= endPage; p++) {
            const activeClass = p === page ? "btn-page--active" : "";
            buttons.push(
                `<button type="button" class="btn btn-sm btn-page ${activeClass}" data-page="${p}">${p}</button>`
            );
        }
        pageNumbers.innerHTML = buttons.join("");
    }

    async function loadFilters() {
        try {
            const data = await DirectoryAPI.getFilters();
            (data.departments || []).forEach((dept) => {
                const opt = document.createElement("option");
                opt.value = dept;
                opt.textContent = dept;
                departmentSelect.appendChild(opt);
            });
            (data.agencies || []).forEach((agency) => {
                const opt = document.createElement("option");
                opt.value = agency;
                opt.textContent = agency;
                agencySelect.appendChild(opt);
            });
        } catch (err) {
            console.error("Erreur chargement filtres :", err);
        }
    }

    async function refreshEmployees(targetPage = 1, scrollTop = false) {
        const generation = ++requestGeneration;
        try {
            const data = await DirectoryAPI.listEmployees({
                q: searchInput.value,
                department: departmentSelect.value,
                agency: agencySelect.value,
                page: targetPage,
                perPage: PER_PAGE,
            });

            if (generation !== requestGeneration) return;

            currentPage = targetPage;
            const list = data.employees || [];
            const total = data.total ?? list.length;
            totalPages = data.total_pages || 1;

            resultsCounter.textContent =
                total <= 1 ? `${total} collaborateur` : `${total} collaborateurs`;

            if (list.length === 0) {
                grid.innerHTML = "";
                grid.classList.add("d-none");
                paginationBar.classList.add("d-none");
                emptyState.classList.remove("d-none");
                return;
            }

            emptyState.classList.add("d-none");
            grid.classList.remove("d-none");
            grid.innerHTML = list.map(renderCard).join("");
            renderPagination(total, targetPage, totalPages);

            if (scrollTop) {
                window.scrollTo({ top: 0, behavior: "smooth" });
            }
        } catch (err) {
            if (generation !== requestGeneration) return;

            resultsCounter.textContent = "Erreur de chargement";
            paginationBar.classList.add("d-none");
            grid.innerHTML = `
                <div class="col-12">
                    <div class="alert alert-danger rounded-3">${escapeHtml(err.message)}</div>
                </div>`;
        }
    }

    searchInput.addEventListener("input", () => {
        updateClearButtonState();
        clearTimeout(debounceTimer);
        debounceTimer = setTimeout(() => refreshEmployees(1), 200);
    });

    departmentSelect.addEventListener("change", () => {
        updateClearButtonState();
        refreshEmployees(1);
    });

    agencySelect.addEventListener("change", () => {
        updateClearButtonState();
        refreshEmployees(1);
    });

    if (clearFiltersBtn) {
        clearFiltersBtn.addEventListener("click", resetAllFilters);
    }

    resetBtn.addEventListener("click", () => {
        resetAllFilters();
        searchInput.focus();
    });

    prevPageBtn.addEventListener("click", () => {
        if (currentPage > 1) refreshEmployees(currentPage - 1, true);
    });

    nextPageBtn.addEventListener("click", () => {
        if (currentPage < totalPages) refreshEmployees(currentPage + 1, true);
    });

    pageNumbers.addEventListener("click", (event) => {
        const btn = event.target.closest("button[data-page]");
        if (!btn) return;
        const page = Number(btn.dataset.page);
        if (page && page !== currentPage) {
            refreshEmployees(page, true);
        }
    });

    document.addEventListener("keydown", (event) => {
        if (
            event.key === "/" &&
            document.activeElement !== searchInput &&
            !["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName)
        ) {
            event.preventDefault();
            searchInput.focus();
        }
    });

    renderSkeletons();
    loadFilters();
    refreshEmployees(1);
});