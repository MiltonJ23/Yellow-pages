const DirectoryAPI = (() => {
    async function request(url, options = {}) {
        const response = await fetch(url, {
            credentials: "same-origin",
            ...options,
        });

        const contentType = response.headers.get("content-type") || "";
        const payload = contentType.includes("application/json")
            ? await response.json()
            : null;

        if (!response.ok) {
            const message = (payload && payload.error) || `Erreur HTTP ${response.status}`;
            throw new Error(message);
        }

        return payload;
    }

    function getFilters() {
        return request("/api/filters");
    }

    function listEmployees({ q = "", department = "", agency = "", page = 1, perPage = 12 } = {}) {
        const params = new URLSearchParams();
        if (q.trim()) params.set("q", q.trim());
        if (department) params.set("department", department);
        if (agency) params.set("agency", agency);
        params.set("page", String(page));
        params.set("per_page", String(perPage));

        return request(`/api/employees?${params.toString()}`);
    }

    function getEmployee(id) {
        return request(`/api/employees/${encodeURIComponent(id)}`);
    }

    return {
        request,
        getFilters,
        listEmployees,
        getEmployee,
    };
})();