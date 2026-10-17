/**
 * Payments Engine — Admin Dashboard Application Logic
 */

(function () {
  // Global State
  let token = localStorage.getItem("admin_token") || null;
  let currentAdmin = JSON.parse(localStorage.getItem("admin_user") || "null");
  let currentModule = ADMIN_CONFIG.modules[0];
  let currentPage = 1;
  let pageSize = ADMIN_CONFIG.defaultPageSize || 10;
  let activeFilters = {};
  let currentRecord = null;
  let pendingEmail = "";
  let currentRevealedKey = "";

  // DOM Elements - Auth View
  const authView = document.getElementById("auth-view");
  const dashboardView = document.getElementById("dashboard-view");
  const checkEmailForm = document.getElementById("check-email-form");
  const checkEmailInput = document.getElementById("admin-email-input");
  const checkEmailError = document.getElementById("check-email-error");

  const setupForm = document.getElementById("setup-form");
  const setupEmailDisplay = document.getElementById("setup-email-display");
  const setupNameInput = document.getElementById("setup-name-input");
  const setupPasswordInput = document.getElementById("setup-password-input");
  const setupError = document.getElementById("setup-error");
  const setupBackBtn = document.getElementById("setup-back-btn");

  const loginForm = document.getElementById("login-form");
  const loginEmailDisplay = document.getElementById("login-email-display");
  const loginPasswordInput = document.getElementById("login-password-input");
  const loginError = document.getElementById("login-error");
  const loginChangeEmailBtn = document.getElementById("login-change-email-btn");

  // DOM Elements - Header & Sidebar
  const logoutBtn = document.getElementById("logout-btn");
  const adminUserName = document.getElementById("admin-user-name");
  const adminUserEmail = document.getElementById("admin-user-email");
  const sidebarNav = document.getElementById("sidebar-nav");

  // DOM Elements - Module & Table
  const moduleTitle = document.getElementById("module-title");
  const moduleDescription = document.getElementById("module-description");
  const moduleActions = document.getElementById("module-actions");
  const filterForm = document.getElementById("filter-form");
  const filterFields = document.getElementById("filter-fields");
  const applyFiltersBtn = document.getElementById("apply-filters-btn");
  const resetFiltersBtn = document.getElementById("reset-filters-btn");

  const tableHeadRow = document.getElementById("table-head-row");
  const tableBody = document.getElementById("table-body");
  const emptyState = document.getElementById("empty-state");
  const paginationInfo = document.getElementById("pagination-info");
  const paginationPages = document.getElementById("pagination-pages");
  const prevPageBtn = document.getElementById("prev-page-btn");
  const nextPageBtn = document.getElementById("next-page-btn");

  // Detail Modal Elements
  const detailModal = document.getElementById("detail-modal");
  const modalTitle = document.getElementById("modal-title");
  const modalReadonlyFields = document.getElementById("modal-readonly-fields");
  const modalEditableFields = document.getElementById("modal-editable-fields");
  const modalSpecialActions = document.getElementById("modal-special-actions");
  const closeModalBtn = document.getElementById("close-modal-btn");
  const cancelModalBtn = document.getElementById("cancel-modal-btn");
  const saveModalBtn = document.getElementById("save-modal-btn");

  // Create Modal Elements
  const createModal = document.getElementById("create-modal");
  const createModalTitle = document.getElementById("create-modal-title");
  const createModalFields = document.getElementById("create-modal-fields");
  const createModalError = document.getElementById("create-modal-error");
  const createRecordForm = document.getElementById("create-record-form");
  const closeCreateModalBtn = document.getElementById("close-create-modal-btn");
  const cancelCreateModalBtn = document.getElementById("cancel-create-modal-btn");

  // Key Reveal Modal Elements
  const keyModal = document.getElementById("key-modal");
  const keyModalAppId = document.getElementById("key-modal-app-id");
  const keyModalValue = document.getElementById("key-modal-value");
  const keyModalUsageKey = document.getElementById("key-modal-usage-key");
  const copyKeyBtn = document.getElementById("copy-key-btn");
  const copyKeyText = document.getElementById("copy-key-text");
  const copyKeyIcon = document.getElementById("copy-key-icon");
  const closeKeyModalBtn = document.getElementById("close-key-modal-btn");
  const closeKeyModalXBtn = document.getElementById("close-key-modal-x-btn");

  // --- Initialization ---
  function init() {
    setupAuthListeners();
    setupDashboardListeners();
    setupKeyModalListeners();

    if (token) {
      verifyAndLoadDashboard();
    } else {
      showAuth();
    }
  }

  // --- Auth View Management ---
  function showAuth() {
    authView.classList.remove("hidden");
    dashboardView.classList.add("hidden");
    showStep("check");
  }

  function showDashboard() {
    authView.classList.add("hidden");
    dashboardView.classList.remove("hidden");
    if (currentAdmin) {
      adminUserName.textContent = currentAdmin.name || "Administrator";
      adminUserEmail.textContent = currentAdmin.email || "";
    }
    renderSidebar();
    loadModule(currentModule.id);
  }

  function showStep(step) {
    checkEmailForm.classList.add("hidden");
    setupForm.classList.add("hidden");
    loginForm.classList.add("hidden");
    checkEmailError.classList.add("hidden");
    setupError.classList.add("hidden");
    loginError.classList.add("hidden");

    if (step === "check") {
      checkEmailForm.classList.remove("hidden");
      checkEmailInput.focus();
    } else if (step === "setup") {
      setupForm.classList.remove("hidden");
      setupEmailDisplay.textContent = pendingEmail;
      setupNameInput.focus();
    } else if (step === "login") {
      loginForm.classList.remove("hidden");
      loginEmailDisplay.textContent = pendingEmail;
      loginPasswordInput.focus();
    }
  }

  function setupAuthListeners() {
    // 1. Check Email
    checkEmailForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const email = checkEmailInput.value.trim();
      if (!email) return;

      checkEmailError.classList.add("hidden");
      const submitBtn = document.getElementById("check-email-btn");
      submitBtn.disabled = true;

      try {
        const res = await fetch("/api/v1/admin/auth/check-email", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ email })
        });
        const data = await res.json();

        if (!data.allowed) {
          checkEmailError.textContent = data.message || "Email is not authorized for administrative access.";
          checkEmailError.classList.remove("hidden");
        } else {
          pendingEmail = email;
          if (data.exists) {
            showStep("login");
          } else {
            showStep("setup");
          }
        }
      } catch (err) {
        checkEmailError.textContent = "Network error: Unable to reach auth server.";
        checkEmailError.classList.remove("hidden");
      } finally {
        submitBtn.disabled = false;
      }
    });

    // 2. Setup Admin (First-time)
    setupForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const name = setupNameInput.value.trim();
      const password = setupPasswordInput.value;
      if (!name || !password) return;

      setupError.classList.add("hidden");
      const submitBtn = document.getElementById("setup-submit-btn");
      submitBtn.disabled = true;

      try {
        const res = await fetch("/api/v1/admin/auth/setup", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ email: pendingEmail, name, password })
        });
        const data = await res.json();
        if (!res.ok) {
          setupError.textContent = data.detail || "Setup failed. Please check inputs.";
          setupError.classList.remove("hidden");
        } else {
          saveSession(data.access_token, data.admin);
          showToast("Admin account created! Welcome.");
          showDashboard();
        }
      } catch (err) {
        setupError.textContent = "Network error while completing setup.";
        setupError.classList.remove("hidden");
      } finally {
        submitBtn.disabled = false;
      }
    });

    setupBackBtn.addEventListener("click", () => showStep("check"));
    loginChangeEmailBtn.addEventListener("click", () => showStep("check"));

    // 3. Login
    loginForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const password = loginPasswordInput.value;
      if (!password) return;

      loginError.classList.add("hidden");
      const submitBtn = document.getElementById("login-submit-btn");
      submitBtn.disabled = true;

      try {
        const res = await fetch("/api/v1/admin/auth/login", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ email: pendingEmail, password })
        });
        const data = await res.json();
        if (!res.ok) {
          loginError.textContent = data.detail || "Incorrect password.";
          loginError.classList.remove("hidden");
        } else {
          saveSession(data.access_token, data.admin);
          showToast("Signed in successfully.");
          showDashboard();
        }
      } catch (err) {
        loginError.textContent = "Network error while signing in.";
        loginError.classList.remove("hidden");
      } finally {
        submitBtn.disabled = false;
      }
    });

    // 4. Logout
    logoutBtn.addEventListener("click", () => {
      clearSession();
      showToast("Signed out.");
      showAuth();
    });
  }

  function saveSession(jwtToken, adminData) {
    token = jwtToken;
    currentAdmin = adminData;
    localStorage.setItem("admin_token", jwtToken);
    localStorage.setItem("admin_user", JSON.stringify(adminData));
  }

  function clearSession() {
    token = null;
    currentAdmin = null;
    localStorage.removeItem("admin_token");
    localStorage.removeItem("admin_user");
  }

  async function verifyAndLoadDashboard() {
    try {
      const res = await fetch("/api/v1/admin/auth/me", {
        headers: { "Authorization": `Bearer ${token}` }
      });
      if (res.ok) {
        currentAdmin = await res.json();
        localStorage.setItem("admin_user", JSON.stringify(currentAdmin));
        showDashboard();
      } else {
        clearSession();
        showAuth();
      }
    } catch {
      showDashboard(); // offline tolerance
    }
  }

  // --- Sidebar Navigation ---
  function renderSidebar() {
    sidebarNav.innerHTML = "";
    ADMIN_CONFIG.modules.forEach((mod) => {
      const isActive = mod.id === currentModule.id;
      const btn = document.createElement("button");
      btn.className = `w-full text-left px-3.5 py-2.5 rounded-xl text-xs flex items-center justify-between transition ${
        isActive
          ? "bg-brand-50 text-brand-800 font-semibold border border-brand-200/80 shadow-xs"
          : "text-slate-600 hover:text-slate-900 hover:bg-slate-50 font-medium"
      }`;
      btn.innerHTML = `
        <span class="truncate">${mod.name}</span>
        ${isActive ? '<span class="w-1.5 h-1.5 rounded-full bg-brand-600"></span>' : ''}
      `;
      btn.addEventListener("click", () => {
        if (currentModule.id !== mod.id) {
          loadModule(mod.id);
        }
      });
      sidebarNav.appendChild(btn);
    });
  }

  function loadModule(moduleId) {
    currentModule = ADMIN_CONFIG.modules.find((m) => m.id === moduleId) || ADMIN_CONFIG.modules[0];
    currentPage = 1;
    activeFilters = {};
    renderSidebar();
    renderModuleHeader();
    renderFilters();
    fetchTableData();
  }

  function renderModuleHeader() {
    moduleTitle.textContent = currentModule.name;
    moduleDescription.textContent = currentModule.description || "";
    moduleActions.innerHTML = "";

    if (currentModule.allowCreate) {
      const createBtn = document.createElement("button");
      createBtn.className = "bg-brand-600 hover:bg-brand-700 text-white font-medium py-2 px-3.5 rounded-xl text-xs transition shadow-xs flex items-center gap-1.5";
      createBtn.innerHTML = `
        <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 4v16m8-8H4"/></svg>
        <span>New ${currentModule.name.replace(/s$/, "")}</span>
      `;
      createBtn.addEventListener("click", openCreateModal);
      moduleActions.appendChild(createBtn);
    }
  }

  // --- Dynamic Filters (Requests ONLY sent on clicking Apply Filters or pressing Enter) ---
  function renderFilters() {
    filterFields.innerHTML = "";
    if (!currentModule.filters || currentModule.filters.length === 0) {
      filterFields.innerHTML = '<span class="text-xs text-slate-400">No filters available for this module</span>';
      applyFiltersBtn.classList.add("hidden");
      resetFiltersBtn.classList.add("hidden");
      return;
    }

    applyFiltersBtn.classList.remove("hidden");
    resetFiltersBtn.classList.remove("hidden");

    currentModule.filters.forEach((filter) => {
      const wrapper = document.createElement("div");
      wrapper.className = "flex items-center gap-1.5";

      if (filter.type === "text") {
        const input = document.createElement("input");
        input.type = "text";
        input.name = `filter_${filter.field}`;
        input.placeholder = filter.placeholder || `Filter ${filter.label}...`;
        input.value = activeFilters[filter.field] || "";
        input.className = "px-3 py-1.5 rounded-lg border border-slate-200 text-xs focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500 w-44 sm:w-48";
        // NOTE: No typing listener! Request is only sent on clicking Apply Filters.
        wrapper.appendChild(input);
      } else if (filter.type === "select") {
        const select = document.createElement("select");
        select.name = `filter_${filter.field}`;
        select.className = "px-2.5 py-1.5 rounded-lg border border-slate-200 text-xs focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500 bg-white";
        
        filter.options.forEach((opt) => {
          const optEl = document.createElement("option");
          optEl.value = typeof opt === "object" ? opt.value : opt;
          optEl.textContent = typeof opt === "object" ? opt.label : opt;
          if (activeFilters[filter.field] === optEl.value) {
            optEl.selected = true;
          }
          select.appendChild(optEl);
        });
        // NOTE: No change listener! Request is only sent on clicking Apply Filters.
        wrapper.appendChild(select);
      }

      filterFields.appendChild(wrapper);
    });
  }

  // --- Data Fetching & Table Rendering ---
  async function fetchTableData() {
    tableBody.innerHTML = `<tr><td colspan="${currentModule.columns.length}" class="py-12 text-center text-slate-400">Loading data...</td></tr>`;
    emptyState.classList.add("hidden");

    // Build URL with query params
    const params = new URLSearchParams();
    params.set("page", currentPage);
    params.set("page_size", pageSize);
    Object.entries(activeFilters).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== "") {
        params.set(k, v);
      }
    });

    const url = `${currentModule.endpoint}?${params.toString()}`;

    try {
      const res = await fetch(url, {
        headers: { "Authorization": `Bearer ${token}` }
      });

      if (res.status === 401) {
        clearSession();
        showAuth();
        return;
      }

      const data = await res.json();
      let records = [];
      let totalRecords = 0;
      let totalPages = 1;

      if (data.items && data.pagination) {
        records = data.items;
        totalRecords = data.pagination.total_records;
        totalPages = data.pagination.total_pages;
      } else if (Array.isArray(data)) {
        records = data;
        totalRecords = data.length;
        totalPages = 1;
      }

      renderTable(records);
      renderPagination(totalRecords, totalPages);
    } catch (err) {
      tableBody.innerHTML = `<tr><td colspan="${currentModule.columns.length}" class="py-12 text-center text-rose-500 font-medium">Failed to load data.</td></tr>`;
    }
  }

  function renderTable(records) {
    // Render Head
    tableHeadRow.innerHTML = "";
    currentModule.columns.forEach((col) => {
      const th = document.createElement("th");
      th.className = "px-6 py-3.5";
      th.textContent = col.label;
      tableHeadRow.appendChild(th);
    });

    // Render Body
    tableBody.innerHTML = "";
    if (!records || records.length === 0) {
      emptyState.classList.remove("hidden");
      return;
    }
    emptyState.classList.add("hidden");

    records.forEach((row) => {
      const tr = document.createElement("tr");
      tr.className = "hover:bg-brand-50/40 cursor-pointer transition border-b border-slate-100/60";

      currentModule.columns.forEach((col) => {
        const td = document.createElement("td");
        td.className = "px-6 py-3.5";
        td.innerHTML = formatCellValue(row[col.field], col.type, row);
        tr.appendChild(td);
      });

      tr.addEventListener("click", () => openDetailModal(row));
      tableBody.appendChild(tr);
    });
  }

  function formatCellValue(val, type, row) {
    if (val === null || val === undefined) return '<span class="text-slate-300">—</span>';

    if (type === "badge") {
      return `<span class="inline-flex items-center px-2 py-0.5 rounded-md text-[11px] font-medium bg-slate-100 text-slate-700 font-mono">${escapeHtml(String(val))}</span>`;
    }
    if (type === "status_pill") {
      const str = String(val).toUpperCase();
      let colorClass = "bg-slate-100 text-slate-700";
      if (str === "SUCCESS" || str === "ACTIVE") colorClass = "bg-brand-100 text-brand-800 font-semibold";
      if (str === "FAILED" || str === "REVOKED") colorClass = "bg-rose-100 text-rose-800 font-semibold";
      if (str === "PENDING") colorClass = "bg-amber-100 text-amber-800 font-semibold";
      if (str === "EXPIRED") colorClass = "bg-slate-200 text-slate-600 font-medium";
      return `<span class="inline-flex items-center px-2 py-0.5 rounded-full text-[10px] tracking-wide ${colorClass}">${str}</span>`;
    }
    if (type === "boolean_status") {
      return val
        ? `<span class="inline-flex items-center gap-1 text-[11px] font-medium text-brand-700"><span class="w-1.5 h-1.5 rounded-full bg-brand-500"></span>Active</span>`
        : `<span class="inline-flex items-center gap-1 text-[11px] font-medium text-slate-400"><span class="w-1.5 h-1.5 rounded-full bg-slate-300"></span>Inactive</span>`;
    }
    if (type === "currency") {
      const cur = row.currency || "INR";
      return `<span class="font-semibold text-slate-900">${cur === "INR" ? "₹" : "$"}${Number(val).toLocaleString(undefined, { minimumFractionDigits: 2 })}</span>`;
    }
    if (type === "datetime") {
      const d = new Date(val);
      return isNaN(d.getTime()) ? String(val) : `<span title="${val}">${d.toLocaleDateString()} ${d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</span>`;
    }
    if (type === "json" || (typeof val === "object" && val !== null)) {
      if (val === null || val === undefined) return '<span class="text-slate-300">{}</span>';
      const isObj = typeof val === "object";
      const count = isObj ? Object.keys(val).length : 0;
      if (count === 0) return '<span class="text-slate-300">{}</span>';
      const preview = isObj ? JSON.stringify(val) : String(val);
      return `<span class="inline-flex items-center px-1.5 py-0.5 rounded text-[11px] font-mono bg-slate-100 text-slate-700 truncate max-w-[200px]" title="${escapeHtml(preview)}">${escapeHtml(preview)}</span>`;
    }

    return `<span class="truncate max-w-xs block">${escapeHtml(String(val))}</span>`;
  }

  function renderPagination(totalRecords, totalPages) {
    const fromRecord = totalRecords === 0 ? 0 : (currentPage - 1) * pageSize + 1;
    const toRecord = Math.min(currentPage * pageSize, totalRecords);
    paginationInfo.textContent = `Showing ${fromRecord} to ${toRecord} of ${totalRecords} records`;

    prevPageBtn.disabled = currentPage <= 1;
    nextPageBtn.disabled = currentPage >= totalPages;

    paginationPages.innerHTML = "";
    for (let p = 1; p <= totalPages; p++) {
      if (totalPages > 7 && Math.abs(p - currentPage) > 2 && p !== 1 && p !== totalPages) {
        if (p === 2 || p === totalPages - 1) {
          const dots = document.createElement("span");
          dots.className = "px-1.5 text-slate-400";
          dots.textContent = "…";
          paginationPages.appendChild(dots);
        }
        continue;
      }

      const pBtn = document.createElement("button");
      pBtn.className = `w-7 h-7 rounded-lg text-xs font-medium transition ${
        p === currentPage
          ? "bg-brand-600 text-white font-semibold shadow-xs"
          : "hover:bg-slate-100 text-slate-600"
      }`;
      pBtn.textContent = p;
      pBtn.addEventListener("click", () => {
        currentPage = p;
        fetchTableData();
      });
      paginationPages.appendChild(pBtn);
    }
  }

  function setupDashboardListeners() {
    // 1. Explicit Filter Form Submission (Apply Filters button or pressing Enter)
    filterForm.addEventListener("submit", (e) => {
      e.preventDefault();
      activeFilters = {};
      if (currentModule.filters) {
        currentModule.filters.forEach((filter) => {
          const el = filterForm.querySelector(`[name="filter_${filter.field}"]`);
          if (el && el.value.trim() !== "") {
            activeFilters[filter.field] = el.value.trim();
          }
        });
      }
      currentPage = 1;
      fetchTableData();
      showToast("Filters applied.");
    });

    // 2. Reset Filters Button
    resetFiltersBtn.addEventListener("click", () => {
      activeFilters = {};
      filterForm.reset();
      currentPage = 1;
      fetchTableData();
      showToast("Filters reset.");
    });

    // 3. Pagination Controls
    prevPageBtn.addEventListener("click", () => {
      if (currentPage > 1) {
        currentPage--;
        fetchTableData();
      }
    });

    nextPageBtn.addEventListener("click", () => {
      currentPage++;
      fetchTableData();
    });

    // 4. Detail Modal Actions
    closeModalBtn.addEventListener("click", closeDetailModal);
    cancelModalBtn.addEventListener("click", closeDetailModal);
    saveModalBtn.addEventListener("click", saveRecordEdits);

    // 5. Create Modal Actions
    closeCreateModalBtn.addEventListener("click", closeCreateModal);
    cancelCreateModalBtn.addEventListener("click", closeCreateModal);
    createRecordForm.addEventListener("submit", submitCreateRecord);
  }

  // --- Detail / Edit Modal ---
  function openDetailModal(record) {
    currentRecord = record;
    modalTitle.textContent = `${currentModule.name.replace(/s$/, "")} #${record[currentModule.primaryKey] || ""}`;

    // 1. Populate Readonly Summary
    modalReadonlyFields.innerHTML = "";
    Object.entries(record).forEach(([k, v]) => {
      const div = document.createElement("div");
      if (typeof v === "object" && v !== null && Object.keys(v).length > 0) {
        div.className = "flex flex-col col-span-2";
        div.innerHTML = `
          <span class="text-[10px] uppercase font-bold text-slate-400 tracking-wider">${k}</span>
          <pre class="text-[11px] font-mono bg-slate-50 p-2.5 rounded-xl border border-slate-200 mt-1 max-h-36 overflow-auto whitespace-pre-wrap">${escapeHtml(JSON.stringify(v, null, 2))}</pre>
        `;
      } else {
        div.className = "flex flex-col";
        div.innerHTML = `
          <span class="text-[10px] uppercase font-bold text-slate-400 tracking-wider">${k}</span>
          <span class="text-xs font-medium text-slate-800 break-words mt-0.5">${typeof v === "object" ? "{}" : escapeHtml(String(v !== null ? v : "—"))}</span>
        `;
      }
      modalReadonlyFields.appendChild(div);
    });

    // 2. Populate Editable Fields
    modalEditableFields.innerHTML = "";
    if (currentModule.editableFields && currentModule.editableFields.length > 0) {
      currentModule.editableFields.forEach((field) => {
        const formGroup = document.createElement("div");
        formGroup.className = "space-y-1";

        const label = document.createElement("label");
        label.className = "block text-xs font-semibold text-slate-700";
        label.textContent = field.label;
        formGroup.appendChild(label);

        if (field.type === "text" || field.type === "number") {
          const input = document.createElement("input");
          input.type = field.type;
          input.name = field.field;
          input.value = record[field.field] !== undefined ? record[field.field] : "";
          input.className = "w-full px-3 py-2 rounded-xl border border-slate-200 text-xs focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500";
          formGroup.appendChild(input);
        } else if (field.type === "checkbox") {
          const checkLabel = document.createElement("label");
          checkLabel.className = "flex items-center gap-2 cursor-pointer";
          const check = document.createElement("input");
          check.type = "checkbox";
          check.name = field.field;
          check.checked = Boolean(record[field.field]);
          check.className = "rounded text-brand-600 focus:ring-brand-500 h-4 w-4";
          checkLabel.appendChild(check);
          const span = document.createElement("span");
          span.className = "text-xs text-slate-600";
          span.textContent = "Enabled / Active";
          checkLabel.appendChild(span);
          formGroup.appendChild(checkLabel);
        } else if (field.type === "select") {
          const select = document.createElement("select");
          select.name = field.field;
          select.className = "w-full px-3 py-2 rounded-xl border border-slate-200 text-xs focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500 bg-white";
          field.options.forEach((opt) => {
            const optEl = document.createElement("option");
            optEl.value = typeof opt === "object" ? opt.value : opt;
            optEl.textContent = typeof opt === "object" ? opt.label : opt;
            if (String(record[field.field]) === String(optEl.value)) {
              optEl.selected = true;
            }
            select.appendChild(optEl);
          });
          formGroup.appendChild(select);
        } else if (field.type === "datetime") {
          const input = document.createElement("input");
          input.type = "datetime-local";
          input.name = field.field;
          if (record[field.field]) {
            const dateObj = new Date(record[field.field]);
            if (!isNaN(dateObj)) {
              input.value = dateObj.toISOString().slice(0, 16);
            }
          }
          input.className = "w-full px-3 py-2 rounded-xl border border-slate-200 text-xs focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500";
          formGroup.appendChild(input);
        } else if (field.type === "textarea") {
          const textarea = document.createElement("textarea");
          textarea.name = field.field;
          textarea.rows = 4;
          textarea.className = "w-full px-3 py-2 rounded-xl border border-slate-200 text-xs font-mono focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500";
          const raw = record[field.field];
          textarea.value = typeof raw === "object" ? JSON.stringify(raw, null, 2) : (raw || "");
          formGroup.appendChild(textarea);
        }

        modalEditableFields.appendChild(formGroup);
      });
      saveModalBtn.classList.remove("hidden");
    } else {
      modalEditableFields.innerHTML = '<p class="text-xs text-slate-400 italic">This module record is read-only.</p>';
      saveModalBtn.classList.add("hidden");
    }

    // 3. Special Actions (Rotate Key for App)
    modalSpecialActions.innerHTML = "";
    if (currentModule.hasKeyRotation && record.id) {
      modalSpecialActions.classList.remove("hidden");
      const rotBox = document.createElement("div");
      rotBox.className = "bg-amber-50/80 border border-amber-200/80 rounded-xl p-3.5 flex items-center justify-between";
      rotBox.innerHTML = `
        <div>
          <div class="text-xs font-bold text-amber-900">Rotate API Key</div>
          <div class="text-[11px] text-amber-700">Invalidates existing key immediately & generates a new one.</div>
        </div>
      `;
      const rotBtn = document.createElement("button");
      rotBtn.className = "px-3 py-1.5 bg-amber-600 hover:bg-amber-700 text-white rounded-lg text-xs font-semibold shadow-xs transition";
      rotBtn.textContent = "Rotate Key";
      rotBtn.addEventListener("click", () => handleRotateKey(record.id));
      rotBox.appendChild(rotBtn);
      modalSpecialActions.appendChild(rotBox);
    } else {
      modalSpecialActions.classList.add("hidden");
    }

    detailModal.classList.remove("hidden");
  }

  function closeDetailModal() {
    detailModal.classList.add("hidden");
    currentRecord = null;
  }

  async function saveRecordEdits() {
    if (!currentRecord) return;
    const form = document.getElementById("modal-edit-form");
    const formData = new FormData(form);
    const payload = {};

    for (const field of currentModule.editableFields) {
      if (field.type === "checkbox") {
        payload[field.field] = form.querySelector(`[name="${field.field}"]`).checked;
      } else if (field.type === "number") {
        const val = formData.get(field.field);
        payload[field.field] = val ? parseFloat(val) : 0;
      } else if (field.type === "textarea" && (field.field === "metadata" || field.field === "credentials")) {
        const raw = formData.get(field.field);
        if (raw && raw.trim()) {
          try {
            payload[field.field] = JSON.parse(raw.trim());
          } catch (err) {
            showToast(`Invalid JSON in ${field.label}: ${err.message}`, "error");
            return;
          }
        } else {
          payload[field.field] = {};
        }
      } else {
        payload[field.field] = formData.get(field.field);
      }
    }

    const keyVal = currentRecord[currentModule.primaryKey];
    const prefix = currentModule.updateEndpointPrefix || currentModule.endpoint;
    const updateUrl = `${prefix}/${keyVal}`;

    saveModalBtn.disabled = true;
    try {
      const res = await fetch(updateUrl, {
        method: "PUT",
        headers: {
          "Content-Type": "application/json",
          "Authorization": `Bearer ${token}`
        },
        body: JSON.stringify(payload)
      });

      if (!res.ok) {
        const err = await res.json();
        showToast(err.detail || "Failed to update record", "error");
      } else {
        showToast("Record updated successfully!");
        closeDetailModal();
        fetchTableData();
      }
    } catch {
      showToast("Network error while updating record.", "error");
    } finally {
      saveModalBtn.disabled = false;
    }
  }

  async function handleRotateKey(appId) {
    if (!confirm(`Are you sure you want to rotate the API key for app '${appId}'?`)) return;

    try {
      const res = await fetch(`/api/v1/admin/apps/${appId}/rotate-key`, {
        method: "POST",
        headers: { "Authorization": `Bearer ${token}` }
      });
      const data = await res.json();
      if (!res.ok) {
        showToast(data.detail || "Failed to rotate key.", "error");
      } else {
        closeDetailModal();
        showKeyModal(appId, data.api_key);
        fetchTableData();
      }
    } catch {
      showToast("Network error during key rotation.", "error");
    }
  }

  // --- Create Modal & Batch Gateway Configurator ---
  const GATEWAY_TEMPLATES = {
    RAZORPAY: {
      json: JSON.stringify({
        key_id: "rzp_test_SampleKey123",
        key_secret: "SampleSecret456",
        webhook_secret: "whsec_Sample789"
      }, null, 2),
      help: "Required: key_id, key_secret | Optional: webhook_secret"
    },
    STRIPE: {
      json: JSON.stringify({
        api_key: "sk_test_SampleStripeKey123",
        webhook_secret: "whsec_SampleStripe456"
      }, null, 2),
      help: "Required: api_key | Optional: webhook_secret"
    },
    PAYPAL: {
      json: JSON.stringify({
        client_id: "paypal_client_123",
        client_secret: "paypal_secret_456",
        is_sandbox: true
      }, null, 2),
      help: "Required: client_id, client_secret | Optional: is_sandbox, webhook_id"
    }
  };

  function openCreateModal() {
    createModalError.classList.add("hidden");
    createModalFields.innerHTML = "";

    const modalCard = document.getElementById("create-modal-card");
    const modalSubtitle = document.getElementById("create-modal-subtitle");

    if (currentModule.isBatchGatewayCreate) {
      if (modalCard) {
        modalCard.classList.remove("max-w-lg");
        modalCard.classList.add("max-w-2xl");
      }
      createModalTitle.textContent = "Configure Gateway Credentials (Batch)";
      if (modalSubtitle) {
        modalSubtitle.textContent = "Configure one or multiple payment gateways for an app in a single atomic transaction.";
      }
      renderBatchGatewayForm();
    } else {
      if (modalCard) {
        modalCard.classList.remove("max-w-2xl");
        modalCard.classList.add("max-w-lg");
      }
      createModalTitle.textContent = `New ${currentModule.name.replace(/s$/, "")}`;
      if (modalSubtitle) {
        modalSubtitle.textContent = "Enter details to create a new item";
      }
      renderGenericCreateForm();
    }

    createModal.classList.remove("hidden");
  }

  function renderGenericCreateForm() {
    if (!currentModule.createFields) return;
    currentModule.createFields.forEach((field) => {
      const div = document.createElement("div");
      div.className = "space-y-1.5";
      
      let inputHtml = "";
      if (field.type === "select") {
        const opts = (field.options || []).map(o => `<option value="${o.value}">${o.label}</option>`).join("");
        inputHtml = `<select name="${field.field}" class="w-full px-3 py-2 rounded-xl border border-slate-200 text-xs focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500 bg-white">${opts}</select>`;
      } else if (field.type === "textarea") {
        inputHtml = `<textarea name="${field.field}" rows="4" placeholder="${field.placeholder || ''}" class="w-full px-3 py-2 rounded-xl border border-slate-200 text-xs font-mono focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500">${field.defaultValue || ''}</textarea>`;
      } else if (field.type === "checkbox") {
        inputHtml = `
          <label class="inline-flex items-center gap-2 cursor-pointer mt-1">
            <input type="checkbox" name="${field.field}" ${field.defaultValue !== false ? 'checked' : ''} class="w-4 h-4 rounded text-brand-600 focus:ring-brand-500 border-slate-300">
            <span class="text-xs text-slate-600">Active</span>
          </label>
        `;
      } else {
        inputHtml = `<input type="${field.type || 'text'}" name="${field.field}" ${field.required ? 'required' : ''}
               placeholder="${field.placeholder || ''}"
               class="w-full px-3 py-2 rounded-xl border border-slate-200 text-xs focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500" />`;
      }

      div.innerHTML = `
        <label class="block text-xs font-semibold text-slate-700">${field.label}</label>
        ${inputHtml}
      `;
      createModalFields.appendChild(div);
    });
  }

  function renderBatchGatewayForm() {
    createModalFields.innerHTML = `
      <div class="space-y-4">
        <!-- Target App ID -->
        <div class="space-y-1.5">
          <label class="block text-xs font-semibold text-slate-700">
            Target App ID (slug) <span class="text-rose-500">*</span>
          </label>
          <input type="text" id="batch-app-id" name="app_id" required placeholder="e.g. project_alpha"
                 class="w-full px-3.5 py-2 rounded-xl border border-slate-200 text-xs focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500" />
          <p class="text-[11px] text-slate-400">All configured gateways below will be saved atomically for this app tenant.</p>
        </div>

        <!-- Section Title & Counter -->
        <div class="pt-2 border-t border-slate-100 flex items-center justify-between">
          <div class="text-xs font-bold text-slate-800 uppercase tracking-wider">Gateways List</div>
          <span id="batch-gateway-count-badge" class="px-2.5 py-0.5 rounded-full text-[10px] font-semibold bg-brand-50 text-brand-700 border border-brand-200/80">
            1 Gateway
          </span>
        </div>

        <!-- Container for Gateway Cards -->
        <div id="batch-gateways-container" class="space-y-3"></div>

        <!-- Add Gateway Row Button -->
        <button type="button" id="add-gateway-row-btn"
                class="w-full py-2.5 px-3 rounded-xl border-2 border-dashed border-slate-200 hover:border-brand-500 hover:bg-brand-50/50 text-slate-600 hover:text-brand-700 text-xs font-semibold flex items-center justify-center gap-2 transition">
          <svg class="w-4 h-4 text-brand-600" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 4v16m8-8H4"/></svg>
          <span>+ Add Another Gateway</span>
        </button>
      </div>
    `;

    const container = document.getElementById("batch-gateways-container");
    const addBtn = document.getElementById("add-gateway-row-btn");

    // Add initial default card
    addGatewayCard(container, "RAZORPAY");

    addBtn.addEventListener("click", () => {
      const existing = Array.from(container.querySelectorAll(".batch-gw-select")).map(s => s.value);
      const all = ["RAZORPAY", "STRIPE", "PAYPAL"];
      const nextGw = all.find(g => !existing.includes(g)) || "RAZORPAY";
      addGatewayCard(container, nextGw);
    });
  }

  function addGatewayCard(container, defaultGateway) {
    const cardIndex = container.children.length + 1;
    const card = document.createElement("div");
    card.className = "batch-gateway-card bg-slate-50/80 border border-slate-200 rounded-xl p-3.5 space-y-3 relative transition hover:border-slate-300";

    const tmpl = GATEWAY_TEMPLATES[defaultGateway] || GATEWAY_TEMPLATES.RAZORPAY;

    card.innerHTML = `
      <div class="flex items-center justify-between pb-2 border-b border-slate-200/60">
        <div class="flex items-center gap-2">
          <span class="w-5 h-5 rounded-full bg-brand-100 text-brand-700 text-[10px] font-bold flex items-center justify-center">#</span>
          <span class="batch-card-num text-xs font-bold text-slate-800">Gateway #${cardIndex}</span>
        </div>
        <button type="button" class="remove-gateway-card-btn text-slate-400 hover:text-rose-600 p-1 rounded-lg hover:bg-rose-50 transition" title="Remove gateway">
          <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16"/></svg>
        </button>
      </div>

      <div class="grid grid-cols-1 sm:grid-cols-2 gap-3 items-center">
        <div class="space-y-1">
          <label class="block text-[11px] font-semibold text-slate-600 uppercase tracking-wider">Gateway Provider</label>
          <select class="batch-gw-select w-full px-3 py-2 rounded-xl border border-slate-200 text-xs font-semibold focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500 bg-white">
            <option value="RAZORPAY" ${defaultGateway === "RAZORPAY" ? "selected" : ""}>Razorpay</option>
            <option value="STRIPE" ${defaultGateway === "STRIPE" ? "selected" : ""}>Stripe</option>
            <option value="PAYPAL" ${defaultGateway === "PAYPAL" ? "selected" : ""}>PayPal</option>
          </select>
        </div>

        <div class="space-y-1 sm:pt-4">
          <label class="inline-flex items-center gap-2 cursor-pointer">
            <input type="checkbox" checked class="batch-gw-active w-4 h-4 rounded text-brand-600 focus:ring-brand-500 border-slate-300">
            <span class="text-xs font-semibold text-slate-700">Enable Active Gateway</span>
          </label>
        </div>
      </div>

      <div class="space-y-1">
        <div class="flex items-center justify-between">
          <label class="block text-[11px] font-semibold text-slate-600 uppercase tracking-wider">Encrypted Credentials (JSON)</label>
          <span class="batch-gw-help text-[10px] text-brand-700 font-medium">${tmpl.help}</span>
        </div>
        <textarea rows="4" class="batch-gw-creds w-full px-3 py-2 rounded-xl border border-slate-200 text-xs font-mono focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500 bg-white" placeholder="JSON credentials">${tmpl.json}</textarea>
      </div>
    `;

    container.appendChild(card);

    const select = card.querySelector(".batch-gw-select");
    const textarea = card.querySelector(".batch-gw-creds");
    const helpSpan = card.querySelector(".batch-gw-help");
    const removeBtn = card.querySelector(".remove-gateway-card-btn");

    select.addEventListener("change", (e) => {
      const selectedTmpl = GATEWAY_TEMPLATES[e.target.value];
      if (selectedTmpl) {
        textarea.value = selectedTmpl.json;
        helpSpan.textContent = selectedTmpl.help;
      }
    });

    removeBtn.addEventListener("click", () => {
      if (container.children.length <= 1) {
        showToast("At least one gateway must be configured.", "error");
        return;
      }
      card.remove();
      updateBatchCardNumbers(container);
    });

    updateBatchCardNumbers(container);
  }

  function updateBatchCardNumbers(container) {
    const cards = container.querySelectorAll(".batch-gateway-card");
    cards.forEach((c, i) => {
      const numSpan = c.querySelector(".batch-card-num");
      if (numSpan) numSpan.textContent = `Gateway #${i + 1}`;
      const remBtn = c.querySelector(".remove-gateway-card-btn");
      if (remBtn) {
        remBtn.style.display = cards.length > 1 ? "block" : "none";
      }
    });
    const badge = document.getElementById("batch-gateway-count-badge");
    if (badge) {
      badge.textContent = `${cards.length} Gateway${cards.length > 1 ? 's' : ''}`;
    }
  }

  function closeCreateModal() {
    createModal.classList.add("hidden");
    createRecordForm.reset();
  }

  async function submitCreateRecord(e) {
    e.preventDefault();
    createModalError.classList.add("hidden");
    const submitBtn = document.getElementById("submit-create-btn");

    let payload;

    if (currentModule.isBatchGatewayCreate) {
      const appIdInput = document.getElementById("batch-app-id");
      const appId = appIdInput ? appIdInput.value.trim() : "";
      if (!appId) {
        createModalError.textContent = "Target App ID is required.";
        createModalError.classList.remove("hidden");
        return;
      }

      const cards = document.querySelectorAll(".batch-gateway-card");
      if (cards.length === 0) {
        createModalError.textContent = "At least one gateway must be configured.";
        createModalError.classList.remove("hidden");
        return;
      }

      const items = [];
      const seenGateways = new Set();

      for (let i = 0; i < cards.length; i++) {
        const card = cards[i];
        const gw = card.querySelector(".batch-gw-select").value;
        const credsRaw = card.querySelector(".batch-gw-creds").value.trim();
        const isActive = card.querySelector(".batch-gw-active").checked;

        if (seenGateways.has(gw)) {
          createModalError.textContent = `Duplicate gateway '${gw}' detected. Each gateway provider can only be configured once per request.`;
          createModalError.classList.remove("hidden");
          return;
        }
        seenGateways.add(gw);

        let credsObj = {};
        if (credsRaw) {
          try {
            credsObj = JSON.parse(credsRaw);
          } catch (jsonErr) {
            createModalError.textContent = `Gateway #${i + 1} (${gw}): Invalid JSON in credentials - ${jsonErr.message}`;
            createModalError.classList.remove("hidden");
            return;
          }
        }

        items.push({
          app_id: appId,
          gateway: gw,
          credentials: credsObj,
          is_active: isActive
        });
      }

      payload = items;
    } else {
      const formData = new FormData(createRecordForm);
      payload = {};
      try {
        currentModule.createFields.forEach((field) => {
          const rawVal = formData.get(field.field);
          if (field.type === "number") {
            payload[field.field] = rawVal ? parseFloat(rawVal) : 0;
          } else if (field.type === "checkbox") {
            const chk = createRecordForm.querySelector(`[name="${field.field}"]`);
            payload[field.field] = chk ? chk.checked : Boolean(rawVal);
          } else if (field.type === "textarea") {
            if (field.field === "credentials" || field.field === "metadata") {
              if (rawVal && rawVal.trim()) {
                try {
                  payload[field.field] = JSON.parse(rawVal.trim());
                } catch (err) {
                  throw new Error(`Invalid JSON in ${field.label}: ${err.message}`);
                }
              } else {
                payload[field.field] = {};
              }
            } else {
              payload[field.field] = rawVal;
            }
          } else {
            payload[field.field] = rawVal;
          }
        });
      } catch (validationErr) {
        createModalError.textContent = validationErr.message;
        createModalError.classList.remove("hidden");
        return;
      }
    }

    submitBtn.disabled = true;

    try {
      const targetUrl = currentModule.createEndpoint || currentModule.endpoint;
      const res = await fetch(targetUrl, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "Authorization": `Bearer ${token}`
        },
        body: JSON.stringify(payload)
      });
      const data = await res.json();

      if (!res.ok) {
        let errorMsg = "Creation failed.";
        if (typeof data.detail === "string") {
          errorMsg = data.detail;
        } else if (Array.isArray(data.detail)) {
          errorMsg = data.detail.map(d => d.msg || JSON.stringify(d)).join("; ");
        }
        createModalError.textContent = errorMsg;
        createModalError.classList.remove("hidden");
      } else {
        closeCreateModal();
        if (data.api_key) {
          showKeyModal(data.id, data.api_key);
        } else {
          const count = Array.isArray(data) ? data.length : 1;
          showToast(`Successfully configured ${count} gateway(s)!`);
        }
        fetchTableData();
      }
    } catch {
      createModalError.textContent = "Network error during creation.";
      createModalError.classList.remove("hidden");
    } finally {
      submitBtn.disabled = false;
    }
  }

  // --- API Key Modal Card with Copy Button ---
  function showKeyModal(appId, rawKey) {
    currentRevealedKey = rawKey;
    keyModalAppId.textContent = appId;
    keyModalValue.textContent = rawKey;
    keyModalUsageKey.textContent = rawKey;

    // Reset copy button visual state
    resetCopyButtonState();

    keyModal.classList.remove("hidden");
  }

  function closeKeyModal() {
    keyModal.classList.add("hidden");
    currentRevealedKey = "";
  }

  function resetCopyButtonState() {
    copyKeyBtn.className = "flex-shrink-0 inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white font-medium text-xs shadow-xs transition active:scale-95";
    copyKeyText.textContent = "Copy Key";
    copyKeyIcon.innerHTML = `
      <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M8 5H6a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2v-1M8 5a2 2 0 002 2h2a2 2 0 002-2M8 5a2 2 0 012-2h2a2 2 0 012 2m0 0h2a2 2 0 012 2v3m2 4H10m0 0l3-3m-3 3l3 3"/>
    `;
  }

  function setupKeyModalListeners() {
    closeKeyModalBtn.addEventListener("click", closeKeyModal);
    closeKeyModalXBtn.addEventListener("click", closeKeyModal);

    copyKeyBtn.addEventListener("click", async () => {
      if (!currentRevealedKey) return;

      try {
        if (navigator.clipboard && navigator.clipboard.writeText) {
          await navigator.clipboard.writeText(currentRevealedKey);
        } else {
          // Fallback using textarea
          const ta = document.createElement("textarea");
          ta.value = currentRevealedKey;
          ta.style.position = "fixed";
          ta.style.opacity = "0";
          document.body.appendChild(ta);
          ta.focus();
          ta.select();
          document.execCommand("copy");
          document.body.removeChild(ta);
        }

        // Active copied visual state
        copyKeyBtn.className = "flex-shrink-0 inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-700 text-white font-semibold text-xs shadow-xs transition";
        copyKeyText.textContent = "Copied!";
        copyKeyIcon.innerHTML = `
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2.5" d="M5 13l4 4L19 7"/>
        `;
        showToast("API Key copied to clipboard!");

        setTimeout(() => {
          resetCopyButtonState();
        }, 2500);
      } catch (err) {
        showToast("Failed to copy automatically. Please copy manually.", "error");
      }
    });
  }

  // --- Toast Notifications ---
  function showToast(message, type = "success") {
    const container = document.getElementById("toast-container");
    const toast = document.createElement("div");
    const isError = type === "error";

    toast.className = `px-4 py-3 rounded-xl border text-xs font-semibold shadow-lg transition-all duration-300 transform translate-y-2 opacity-0 flex items-center gap-2 ${
      isError
        ? "bg-rose-50 text-rose-800 border-rose-200"
        : "bg-brand-50 text-brand-800 border-brand-200"
    }`;

    toast.innerHTML = `
      <svg class="w-4 h-4 ${isError ? 'text-rose-500' : 'text-brand-600'}" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        ${isError 
          ? '<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z"/>'
          : '<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 13l4 4L19 7"/>'}
      </svg>
      <span>${escapeHtml(message)}</span>
    `;

    container.appendChild(toast);
    requestAnimationFrame(() => {
      toast.classList.remove("translate-y-2", "opacity-0");
    });

    setTimeout(() => {
      toast.classList.add("opacity-0", "translate-y-2");
      setTimeout(() => toast.remove(), 300);
    }, 3500);
  }

  function escapeHtml(str) {
    return str
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#039;");
  }

  // Run on page load
  document.addEventListener("DOMContentLoaded", init);
})();
