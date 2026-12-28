document.addEventListener("DOMContentLoaded", () => {
    const loadingCard = document.getElementById("profile-loading");
    const notFoundCard = document.getElementById("profile-not-found");
    const errorText = document.getElementById("profile-error-text");
    const successAlert = document.getElementById("profile-alert-success");
    const profileCard = document.getElementById("profile-card");

    // En-tête fiche
    const viewPhoto = document.getElementById("view-photo");
    const viewFullName = document.getElementById("view-full-name");
    const viewJobTitle = document.getElementById("view-job-title");
    const viewOrgLine = document.getElementById("view-org-line");
    const editTriggerWrap = document.getElementById("edit-trigger-wrap");
    const startEditBtn = document.getElementById("start-edit-btn");

    // Sections de mode
    const viewSection = document.getElementById("profile-view-section");
    const otpSection = document.getElementById("profile-otp-section");
    const editForm = document.getElementById("profile-edit-form");

    // Champs lecture seule
    const viewDepartment = document.getElementById("view-department");
    const viewAgency = document.getElementById("view-agency");
    const viewExtension = document.getElementById("view-extension");
    const viewPhone = document.getElementById("view-phone");
    const viewWhatsapp = document.getElementById("view-whatsapp");
    const viewPersonnalPhone = document.getElementById("view-personnal-phone");
    const viewEmail = document.getElementById("view-email");

    // Éléments OTP
    const otpTargetEmail = document.getElementById("otp-target-email");
    const otpSendingIndicator = document.getElementById("otp-sending-indicator");
    const otpFeedback = document.getElementById("otp-feedback");
    const otpVerifyForm = document.getElementById("otp-verify-form");
    const otpCodeInput = document.getElementById("otp-code-input");
    const verifyOtpBtn = document.getElementById("verify-otp-btn");
    const resendOtpBtn = document.getElementById("resend-otp-btn");
    const cancelOtpBtn = document.getElementById("cancel-otp-btn");

    // Éléments formulaire d'édition
    const editError = document.getElementById("edit-error");
    const editPhotoPreview = document.getElementById("edit-photo-preview");
    const editPhotoInput = document.getElementById("edit-photo-input");
    const editRemovePhoto = document.getElementById("edit-remove-photo");

    const editFirstName = document.getElementById("edit-first-name");
    const editLastName = document.getElementById("edit-last-name");
    const editJobTitle = document.getElementById("edit-job-title");
    const editEmailReadonly = document.getElementById("edit-email-readonly");
    const editDepartment = document.getElementById("edit-department");
    const editAgency = document.getElementById("edit-agency");
    const editExtension = document.getElementById("edit-extension");
    const editPhone = document.getElementById("edit-phone");
    const editWhatsapp = document.getElementById("edit-whatsapp");
    const editPersonnalPhone = document.getElementById("edit-personnal-phone");

    const cancelEditBtn = document.getElementById("cancel-edit-btn");
    const saveProfileBtn = document.getElementById("save-profile-btn");
    const deptDatalist = document.getElementById("profile-departments-list");
    const agencyDatalist = document.getElementById("profile-agencies-list");

    const FALLBACK_AVATAR_SVG =
        "data:image/svg+xml;utf8," +
        encodeURIComponent(
            `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120" fill="none">
                <rect width="120" height="120" fill="#eef2f6"/>
                <circle cx="60" cy="46" r="20" fill="#cbd5e1"/>
                <path d="M24 106c0-19.882 16.118-36 36-36s36 16.118 36 36" fill="#cbd5e1"/>
            </svg>`
        );

    let currentEmployee = null;
    let editToken = null;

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

    function sanitizeWhatsAppDigits(raw) {
        return raw ? String(raw).replace(/\D/g, "") : "";
    }

    function resolveEmployeeId() {
        const match = window.location.pathname.match(/\/profile\/(\d+)/);
        if (match) return match[1];
        const params = new URLSearchParams(window.location.search);
        return params.get("id");
    }

    function renderPlainValue(container, value) {
        if (!value || !String(value).trim()) {
            container.innerHTML = `<span class="emp-field-empty">—</span>`;
            return;
        }
        container.textContent = value;
    }

    function renderPhoneLink(container, phone) {
        if (!phone || !String(phone).trim()) {
            container.innerHTML = `<span class="emp-field-empty">—</span>`;
            return;
        }
        const safe = escapeHtml(phone);
        const href = escapeHtml(sanitizePhoneHref(phone));
        container.innerHTML = `<a href="tel:${href}" class="emp-field-link">${safe}</a>`;
    }

    function renderWhatsAppLink(container, waNumber) {
        if (!waNumber || !String(waNumber).trim()) {
            container.innerHTML = `<span class="emp-field-empty">—</span>`;
            return;
        }
        const safe = escapeHtml(waNumber);
        const digits = escapeHtml(sanitizeWhatsAppDigits(waNumber));
        container.innerHTML = `
            <a href="https://wa.me/${digits}" target="_blank" rel="noopener noreferrer" class="emp-field-link">
                ${safe} <span class="small text-muted ms-1">(ouvrir)</span>
            </a>`;
    }

    function switchMode(mode) {
        // mode: "view" | "otp" | "edit"
        viewSection.classList.toggle("d-none", mode !== "view");
        otpSection.classList.toggle("d-none", mode !== "otp");
        editForm.classList.toggle("d-none", mode !== "edit");
        editTriggerWrap.classList.toggle("d-none", mode !== "view");
    }

    function renderEmployeeProfile(emp) {
        currentEmployee = emp;
        const fullName = `${emp.first_name} ${emp.last_name}`;
        document.title = `MUPECI — ${fullName}`;

        viewPhoto.src = emp.photo_url || FALLBACK_AVATAR_SVG;
        viewPhoto.alt = `Portrait de ${fullName}`;
        viewPhoto.onerror = () => {
            viewPhoto.onerror = null;
            viewPhoto.src = FALLBACK_AVATAR_SVG;
        };

        viewFullName.textContent = fullName;
        viewJobTitle.textContent = emp.job_title || "";

        const orgParts = [emp.department, emp.agency].filter(Boolean);
        viewOrgLine.textContent = orgParts.join(" · ");

        renderPlainValue(viewDepartment, emp.department);
        renderPlainValue(viewAgency, emp.agency);
        renderPlainValue(viewExtension, emp.extension);
        renderPhoneLink(viewPhone, emp.phone);
        renderWhatsAppLink(viewWhatsapp, emp.whatsapp_number);
        renderPhoneLink(viewPersonnalPhone, emp.personnal_phone);

        const safeEmail = escapeHtml(emp.email);
        viewEmail.innerHTML = `<a href="mailto:${safeEmail}" class="emp-field-link">${safeEmail}</a>`;
    }

    function openEditForm() {
        if (!currentEmployee) return;
        editError.classList.add("d-none");
        editForm.reset();

        editFirstName.value = currentEmployee.first_name || "";
        editLastName.value = currentEmployee.last_name || "";
        editJobTitle.value = currentEmployee.job_title || "";
        editEmailReadonly.value = currentEmployee.email || "";
        editDepartment.value = currentEmployee.department || "";
        editAgency.value = currentEmployee.agency || "";
        editExtension.value = currentEmployee.extension || "";
        editPhone.value = currentEmployee.phone || "";
        editWhatsapp.value = currentEmployee.whatsapp_number || "";
        editPersonnalPhone.value = currentEmployee.personnal_phone || "";

        editPhotoPreview.src = currentEmployee.photo_url || FALLBACK_AVATAR_SVG;
        editPhotoPreview.onerror = () => {
            editPhotoPreview.onerror = null;
            editPhotoPreview.src = FALLBACK_AVATAR_SVG;
        };
        editRemovePhoto.checked = false;

        switchMode("edit");
    }

    // -----------------------------------------------------------------------
    // Parcours OTP (envoi immédiat vers l'email pro au clic sur "Modifier ma fiche")
    // -----------------------------------------------------------------------
    function setOtpFeedback(message, type = "info") {
        otpFeedback.className = `alert alert-${type} py-2 px-3 small rounded-3 mb-3`;
        otpFeedback.textContent = message;
        otpFeedback.classList.remove("d-none");
    }

    async function sendOtpToProfessionalEmail() {
        if (!currentEmployee) return;

        otpTargetEmail.textContent = currentEmployee.email;
        otpFeedback.classList.add("d-none");
        otpSendingIndicator.classList.remove("d-none");
        resendOtpBtn.disabled = true;
        verifyOtpBtn.disabled = true;

        try {
            const res = await DirectoryAPI.request(
                `/api/employees/${encodeURIComponent(currentEmployee.id)}/otp/request`,
                { method: "POST" }
            );
            otpCodeInput.value = "";
            setOtpFeedback(
                res.message || `Un code à 6 chiffres a été envoyé à ${currentEmployee.email}.`,
                "success"
            );
            otpCodeInput.focus();
        } catch (err) {
            setOtpFeedback(err.message, "danger");
        } finally {
            otpSendingIndicator.classList.add("d-none");
            resendOtpBtn.disabled = false;
            verifyOtpBtn.disabled = false;
        }
    }

    startEditBtn.addEventListener("click", async () => {
        successAlert.classList.add("d-none");

        // Si un jeton OTP valide existe déjà pour cette session, ouvre directement l'édition
        if (editToken) {
            openEditForm();
            return;
        }

        // Sinon, affiche l'écran OTP et envoie immédiatement le code par e-mail pro
        switchMode("otp");
        await sendOtpToProfessionalEmail();
    });

    cancelOtpBtn.addEventListener("click", () => {
        switchMode("view");
    });

    resendOtpBtn.addEventListener("click", sendOtpToProfessionalEmail);

    // Filtre la saisie pour n'accepter que des chiffres
    otpCodeInput.addEventListener("input", () => {
        otpCodeInput.value = otpCodeInput.value.replace(/\D/g, "").slice(0, 6);
    });

    otpVerifyForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        otpFeedback.classList.add("d-none");
        const code = otpCodeInput.value.trim();

        if (!/^\d{6}$/.test(code)) {
            setOtpFeedback("Veuillez saisir le code numérique à 6 chiffres reçu par e-mail.", "danger");
            otpCodeInput.focus();
            return;
        }

        verifyOtpBtn.disabled = true;
        verifyOtpBtn.textContent = "Vérification…";

        try {
            const res = await DirectoryAPI.request(
                `/api/employees/${encodeURIComponent(currentEmployee.id)}/otp/verify`,
                {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ otp: code }),
                }
            );
            editToken = res.edit_token;
            openEditForm();
        } catch (err) {
            setOtpFeedback(err.message, "danger");
            otpCodeInput.select();
        } finally {
            verifyOtpBtn.disabled = false;
            verifyOtpBtn.textContent = "Valider et modifier ma fiche";
        }
    });

    // -----------------------------------------------------------------------
    // Édition du profil & Photo
    // -----------------------------------------------------------------------
    editPhotoInput.addEventListener("change", () => {
        const file = editPhotoInput.files[0];
        if (!file) return;
        editRemovePhoto.checked = false;
        const reader = new FileReader();
        reader.onload = (ev) => {
            editPhotoPreview.src = ev.target.result;
        };
        reader.readAsDataURL(file);
    });

    editRemovePhoto.addEventListener("change", () => {
        if (editRemovePhoto.checked) {
            editPhotoInput.value = "";
            editPhotoPreview.src = FALLBACK_AVATAR_SVG;
        }
    });

    cancelEditBtn.addEventListener("click", () => {
        switchMode("view");
    });

    editForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        editError.classList.add("d-none");

        const formData = new FormData();
        formData.append("first_name", editFirstName.value.trim());
        formData.append("last_name", editLastName.value.trim());
        formData.append("job_title", editJobTitle.value.trim());
        formData.append("department", editDepartment.value.trim());
        formData.append("agency", editAgency.value.trim());
        formData.append("extension", editExtension.value.trim());
        formData.append("phone", editPhone.value.trim());
        formData.append("whatsapp_number", editWhatsapp.value.trim());
        formData.append("personnal_phone", editPersonnalPhone.value.trim());

        if (editRemovePhoto.checked) {
            formData.append("remove_photo", "true");
        }
        if (editPhotoInput.files[0]) {
            formData.append("photo", editPhotoInput.files[0]);
        }

        const headers = {};
        if (editToken) {
            headers["X-Edit-Token"] = editToken;
        }

        saveProfileBtn.disabled = true;
        saveProfileBtn.textContent = "Enregistrement…";

        try {
            const res = await DirectoryAPI.request(
                `/api/employees/${encodeURIComponent(currentEmployee.id)}`,
                {
                    method: "PUT",
                    headers,
                    body: formData,
                }
            );

            renderEmployeeProfile(res.employee);
            switchMode("view");

            successAlert.textContent = res.message || "Votre fiche a bien été mise à jour.";
            successAlert.classList.remove("d-none");
            window.scrollTo({ top: 0, behavior: "smooth" });
        } catch (err) {
            editError.textContent = err.message;
            editError.classList.remove("d-none");
            if (err.message.toLowerCase().includes("expiré") || err.message.toLowerCase().includes("jeton")) {
                editToken = null;
            }
        } finally {
            saveProfileBtn.disabled = false;
            saveProfileBtn.textContent = "Enregistrer les modifications";
        }
    });

    // -----------------------------------------------------------------------
    // Initialisation
    // -----------------------------------------------------------------------
    async function loadSuggestions() {
        try {
            const filters = await DirectoryAPI.getFilters();
            deptDatalist.innerHTML = (filters.departments || [])
                .map((d) => `<option value="${escapeHtml(d)}"></option>`)
                .join("");
            agencyDatalist.innerHTML = (filters.agencies || [])
                .map((a) => `<option value="${escapeHtml(a)}"></option>`)
                .join("");
        } catch {
            // Suggestions facultatives
        }
    }

    (async () => {
        const employeeId = resolveEmployeeId();
        if (!employeeId) {
            loadingCard.classList.add("d-none");
            notFoundCard.classList.remove("d-none");
            return;
        }

        try {
            const empRes = await DirectoryAPI.getEmployee(employeeId);
            renderEmployeeProfile(empRes.employee);

            loadingCard.classList.add("d-none");
            profileCard.classList.remove("d-none");
            switchMode("view");
            loadSuggestions();
        } catch (err) {
            loadingCard.classList.add("d-none");
            errorText.textContent = err.message;
            notFoundCard.classList.remove("d-none");
        }
    })();
});