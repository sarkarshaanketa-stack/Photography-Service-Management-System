const STORAGE_KEY = "cyberlens_psms_v1";
const SESSION_KEY = "cyberlens_psms_session_v1";
const BOOKING_STATUSES = ["Pending", "Confirmed", "Completed", "Cancelled"];

function isoOffsetDate(days) {
  const d = new Date();
  d.setDate(d.getDate() + days);
  return d.toISOString().slice(0, 10);
}

function todayIso() {
  return new Date().toISOString().slice(0, 10);
}

function defaultSeedData() {
  return {
    nextIds: { user: 7, client: 4, package: 5, photographer: 4, booking: 5 },
    users: [
      { id: 1, username: "admin", password: "admin123", role: "Admin", linkedId: null },
      { id: 2, username: "client1", password: "client123", role: "Client", linkedId: 1 },
      { id: 3, username: "client2", password: "client123", role: "Client", linkedId: 2 },
      { id: 4, username: "photo1", password: "photo123", role: "Photographer", linkedId: 1 },
      { id: 5, username: "photo2", password: "photo123", role: "Photographer", linkedId: 2 },
      { id: 6, username: "photo3", password: "photo123", role: "Photographer", linkedId: 3 },
    ],
    clients: [
      { id: 1, name: "Aria Vance", phone: "+91-98300-11223", email: "aria.vance@neokorp.io", address: "Sector V, Salt Lake, Kolkata" },
      { id: 2, name: "Rohan Sen", phone: "+91-98300-44556", email: "rohan.sen@chromamail.com", address: "Park Street, Kolkata" },
      { id: 3, name: "Meera Roy", phone: "+91-98300-77889", email: "meera.roy@synthwave.in", address: "New Town Action Area II" },
    ],
    packages: [
      { id: 1, name: "Neon Portrait Session", description: "2-hour cyberpunk studio or street portrait session with RGB lighting.", price: 350, duration_hours: 2 },
      { id: 2, name: "Cyber Wedding Full-Day", description: "Full-day 8-hour wedding coverage across ceremony and reception.", price: 2200, duration_hours: 8 },
      { id: 3, name: "Editorial Fashion Shoot", description: "4-hour magazine & lookbook session with two lighting setups.", price: 950, duration_hours: 4 },
      { id: 4, name: "Corporate Event Coverage", description: "3-hour keynote, branding, and candid event photography.", price: 700, duration_hours: 3 },
    ],
    photographers: [
      { id: 1, name: "Jax Reyes", phone: "+91-99000-10001", specialty: "Neon Portrait & Fashion" },
      { id: 2, name: "Nyx Calder", phone: "+91-99000-10002", specialty: "Weddings & Events" },
      { id: 3, name: "Zane Kurosawa", phone: "+91-99000-10003", specialty: "Commercial & Editorial" },
    ],
    bookings: [
      { id: 1, clientId: 1, packageId: 3, photographerId: 1, shootDate: isoOffsetDate(1), startTime: "17:00", location: "CyberLens Studio Bay A", status: "Confirmed", totalAmount: 950, paidAmount: 450 },
      { id: 2, clientId: 2, packageId: 1, photographerId: 1, shootDate: isoOffsetDate(3), startTime: "19:00", location: "Neon Rooftop, Sector V", status: "Pending", totalAmount: 350, paidAmount: 0 },
      { id: 3, clientId: 3, packageId: 2, photographerId: 2, shootDate: isoOffsetDate(5), startTime: "10:00", location: "Glass Pavilion Banquet", status: "Confirmed", totalAmount: 2200, paidAmount: 1100 },
      { id: 4, clientId: 1, packageId: 4, photographerId: 3, shootDate: isoOffsetDate(-4), startTime: "14:00", location: "Tech Park Auditorium", status: "Completed", totalAmount: 700, paidAmount: 700 },
    ],
  };
}

function loadStore() {
  const raw = localStorage.getItem(STORAGE_KEY);
  if (!raw) {
    const seed = defaultSeedData();
    localStorage.setItem(STORAGE_KEY, JSON.stringify(seed));
    return seed;
  }
  return JSON.parse(raw);
}

function saveStore(store) {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(store));
}

function resetDemoStore() {
  const seed = defaultSeedData();
  saveStore(seed);
  return seed;
}

function esc(v) {
  return String(v ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function money(v) {
  return `$${Number(v || 0).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

function parseTimeMinutes(hhmm) {
  const m = /^(\d{2}):(\d{2})$/.exec(String(hhmm || "").trim());
  if (!m) throw new Error("Time must be in HH:MM (24-hour) format.");
  const hh = Number(m[1]), mm = Number(m[2]);
  if (hh < 0 || hh > 23 || mm < 0 || mm > 59) throw new Error("Invalid time value.");
  return hh * 60 + mm;
}

function validateIsoDate(yyyyMmDd) {
  const s = String(yyyyMmDd || "").trim();
  if (!/^\d{4}-\d{2}-\d{2}$/.test(s)) throw new Error("Date must be in YYYY-MM-DD format.");
  const d = new Date(`${s}T00:00:00`);
  if (Number.isNaN(d.getTime()) || d.toISOString().slice(0, 10) !== s) throw new Error("Invalid calendar date.");
  return s;
}

function checkOverlap(store, photographerId, shootDate, startMin, durationHours, excludeBookingId = null) {
  const durMin = Math.max(1, Math.round(Number(durationHours) * 60));
  const endMin = startMin + durMin;
  if (endMin > 24 * 60) throw new Error("Session cannot span past midnight.");

  for (const b of store.bookings) {
    if (b.id === excludeBookingId || b.status === "Cancelled") continue;
    if (Number(b.photographerId) !== Number(photographerId) || b.shootDate !== shootDate) continue;
    const pkg = store.packages.find((p) => p.id === b.packageId);
    const bStart = parseTimeMinutes(b.startTime);
    const bEnd = bStart + Math.max(1, Math.round((pkg ? pkg.duration_hours : 1) * 60));
    if (startMin < bEnd && bStart < endMin) {
      const client = store.clients.find((c) => c.id === b.clientId);
      throw new Error(`Photographer conflict on ${shootDate}: booked with ${client ? client.name : "a client"} at ${b.startTime}.`);
    }
  }
}

let currentSession = JSON.parse(localStorage.getItem(SESSION_KEY) || "null");
let currentTab = "";

function setSession(sess) {
  currentSession = sess;
  if (sess) localStorage.setItem(SESSION_KEY, JSON.stringify(sess));
  else localStorage.removeItem(SESSION_KEY);
}

function renderApp() {
  const authEl = document.getElementById("authSection");
  const portalEl = document.getElementById("portalSection");
  const logoutBtn = document.getElementById("logoutBtn");
  const banner = document.getElementById("sessionBanner");

  if (!currentSession) {
    authEl.classList.remove("hidden");
    portalEl.classList.add("hidden");
    logoutBtn.classList.add("hidden");
    banner.textContent = "OFFLINE LOCALSTORAGE PROTOTYPE // ROLE-BASED ACCESS";
    return;
  }

  authEl.classList.add("hidden");
  portalEl.classList.remove("hidden");
  logoutBtn.classList.remove("hidden");
  banner.textContent = `ROLE: ${currentSession.role.toUpperCase()} // USER: ${currentSession.displayName} (${currentSession.username})`;

  const roleTabs = {
    Admin: [
      { id: "admin_dash", label: "01 // DASHBOARD" },
      { id: "admin_bookings", label: "02 // BOOKINGS" },
      { id: "admin_clients", label: "03 // CLIENTS" },
      { id: "admin_packages", label: "04 // PACKAGES" },
      { id: "admin_photographers", label: "05 // PHOTOGRAPHERS" },
    ],
    Client: [
      { id: "client_home", label: "01 // HOME & PACKAGES" },
      { id: "client_book", label: "02 // BOOK A SESSION" },
      { id: "client_bookings", label: "03 // MY BOOKINGS" },
    ],
    Photographer: [
      { id: "photo_home", label: "01 // MY OVERVIEW" },
      { id: "photo_schedule", label: "02 // MY SCHEDULE" },
    ],
  }[currentSession.role];

  if (!roleTabs.some((t) => t.id === currentTab)) currentTab = roleTabs[0].id;

  document.getElementById("roleNav").innerHTML = roleTabs
    .map((t) => `<button class="tab-btn ${t.id === currentTab ? "active" : ""}" data-tab="${t.id}">${t.label}</button>`)
    .join("");

  document.querySelectorAll("#roleNav .tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      currentTab = btn.dataset.tab;
      renderApp();
    });
  });

  renderTab(currentTab);
}

function enrichBookings(store) {
  return store.bookings.map((b) => {
    const c = store.clients.find((x) => x.id === b.clientId) || {};
    const p = store.packages.find((x) => x.id === b.packageId) || {};
    const ph = store.photographers.find((x) => x.id === b.photographerId) || {};
    return {
      ...b,
      clientName: c.name || "Unknown",
      clientPhone: c.phone || "",
      packageName: p.name || "Unknown",
      durationHours: p.duration_hours || 0,
      photographerName: ph.name || "Unknown",
      balance: Math.max(0, Number(b.totalAmount) - Number(b.paidAmount)),
    };
  });
}

function exportCsv(bookings) {
  if (!bookings.length) {
    alert("No bookings available to export.");
    return;
  }
  const cols = ["ID", "Client", "Phone", "Package", "Photographer", "Date", "Time", "Location", "Status", "Total", "Paid", "Balance"];
  const lines = [cols.join(",")];
  for (const b of bookings) {
    const row = [
      b.id,
      b.clientName,
      b.clientPhone,
      b.packageName,
      b.photographerName,
      b.shootDate,
      b.startTime,
      b.location,
      b.status,
      Number(b.totalAmount).toFixed(2),
      Number(b.paidAmount).toFixed(2),
      Number(b.balance).toFixed(2),
    ].map((val) => `"${String(val).replace(/"/g, '""')}"`);
    lines.push(row.join(","));
  }
  const blob = new Blob([lines.join("\n")], { type: "text/csv;charset=utf-8;" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = `psms_bookings_${todayIso()}.csv`;
  a.click();
}

function renderTab(tabId) {
  const store = loadStore();
  const root = document.getElementById("portalContent");
  const bookings = enrichBookings(store);

  if (tabId === "admin_dash") {
    const today = todayIso();
    const upcoming = bookings
      .filter((b) => (b.status === "Pending" || b.status === "Confirmed") && b.shootDate >= today)
      .sort((a, b) => `${a.shootDate} ${a.startTime}`.localeCompare(`${b.shootDate} ${b.startTime}`));
    const collected = bookings.filter((b) => b.status !== "Cancelled").reduce((s, b) => s + Number(b.paidAmount), 0);
    const outstanding = bookings.filter((b) => b.status !== "Cancelled").reduce((s, b) => s + b.balance, 0);

    root.innerHTML = `
      <div class="kpi-grid">
        <div class="kpi-card"><div class="kpi-label">Clients</div><div class="kpi-value">${store.clients.length}</div><div class="kpi-sub">Registered profiles</div></div>
        <div class="kpi-card purple"><div class="kpi-label">Bookings</div><div class="kpi-value">${store.bookings.length}</div><div class="kpi-sub">Total records</div></div>
        <div class="kpi-card magenta"><div class="kpi-label">Upcoming Shoots</div><div class="kpi-value">${upcoming.length}</div><div class="kpi-sub">Pending &amp; Confirmed</div></div>
        <div class="kpi-card green"><div class="kpi-label">Revenue Collected</div><div class="kpi-value">${money(collected)}</div><div class="kpi-sub">Recorded payments</div></div>
        <div class="kpi-card yellow"><div class="kpi-label">Outstanding Balance</div><div class="kpi-value">${money(outstanding)}</div><div class="kpi-sub">Remaining due</div></div>
      </div>
      <div class="panel">
        <div class="panel-header">
          <h2 class="panel-title">Upcoming Pending &amp; Confirmed Shoots</h2>
          <div class="toolbar">
            <button id="exportCsvBtn" class="btn btn-magenta">EXPORT BOOKINGS CSV</button>
            <button id="resetDemoBtn" class="btn btn-outline">RESET TO DEMO DATA</button>
          </div>
        </div>
        <div class="table-wrap">
          <table>
            <thead><tr><th>ID</th><th>Date</th><th>Time</th><th>Client</th><th>Package</th><th>Photographer</th><th>Location</th><th>Status</th><th>Balance</th></tr></thead>
            <tbody>
              ${upcoming.map((b) => `<tr><td>${b.id}</td><td>${esc(b.shootDate)}</td><td>${esc(b.startTime)}</td><td>${esc(b.clientName)}</td><td>${esc(b.packageName)}</td><td>${esc(b.photographerName)}</td><td>${esc(b.location)}</td><td><span class="badge badge-${b.status}">${b.status}</span></td><td>${money(b.balance)}</td></tr>`).join("") || `<tr><td colspan="9">No upcoming shoots scheduled.</td></tr>`}
            </tbody>
          </table>
        </div>
      </div>`;
    document.getElementById("exportCsvBtn").addEventListener("click", () => exportCsv(bookings));
    document.getElementById("resetDemoBtn").addEventListener("click", () => {
      if (confirm("Reset browser localStorage to the default demo dataset?")) {
        resetDemoStore();
        renderTab("admin_dash");
      }
    });
    return;
  }

  if (tabId === "admin_bookings") {
    root.innerHTML = `
      <div class="panel">
        <div class="panel-header">
          <h2 class="panel-title" id="bFormTitle">Create Booking</h2>
        </div>
        <form id="adminBookingForm" class="form-grid">
          <input type="hidden" id="abEditId" />
          <div class="field"><label>Client</label><select id="abClient">${store.clients.map((c) => `<option value="${c.id}">${esc(c.name)}</option>`).join("")}</select></div>
          <div class="field"><label>Package (auto-calculates total)</label><select id="abPackage">${store.packages.map((p) => `<option value="${p.id}">${esc(p.name)} (${money(p.price)}, ${p.duration_hours}h)</option>`).join("")}</select></div>
          <div class="field"><label>Photographer</label><select id="abPhotog">${store.photographers.map((ph) => `<option value="${ph.id}">${esc(ph.name)}</option>`).join("")}</select></div>
          <div class="field"><label>Date (YYYY-MM-DD)</label><input type="date" id="abDate" value="${todayIso()}" required /></div>
          <div class="field"><label>Start Time (HH:MM)</label><input id="abTime" value="16:00" required /></div>
          <div class="field"><label>Location</label><input id="abLocation" required /></div>
          <div class="field"><label>Status</label><select id="abStatus">${BOOKING_STATUSES.map((s) => `<option value="${s}">${s}</option>`).join("")}</select></div>
          <div class="field"><label>Paid Amount ($)</label><input type="number" step="0.01" min="0" id="abPaid" value="0" /></div>
          <div class="field" style="justify-content:flex-end;">
            <div class="toolbar">
              <button type="submit" class="btn btn-magenta">SAVE BOOKING</button>
              <button type="button" id="abCancelEdit" class="btn btn-outline hidden">CANCEL</button>
            </div>
          </div>
        </form>
        <p id="abError" class="error-msg"></p>
      </div>
      <div class="panel">
        <div class="panel-header">
          <h2 class="panel-title">All Bookings</h2>
          <div class="toolbar">
            <input id="abSearch" placeholder="Search..." style="width:180px;" />
            <select id="abFilter" style="width:150px;"><option value="All">All Statuses</option>${BOOKING_STATUSES.map((s) => `<option value="${s}">${s}</option>`).join("")}</select>
          </div>
        </div>
        <div class="table-wrap">
          <table>
            <thead><tr><th>ID</th><th>Client</th><th>Package</th><th>Photographer</th><th>Date / Time</th><th>Location</th><th>Total / Paid / Bal</th><th>Status</th><th>Actions</th></tr></thead>
            <tbody id="abBody"></tbody>
          </table>
        </div>
      </div>`;

    const drawTable = () => {
      const q = document.getElementById("abSearch").value.toLowerCase();
      const st = document.getElementById("abFilter").value;
      const filtered = enrichBookings(loadStore()).filter((b) => {
        if (st !== "All" && b.status !== st) return false;
        if (!q) return true;
        return `${b.clientName} ${b.packageName} ${b.photographerName} ${b.location} ${b.shootDate}`.toLowerCase().includes(q);
      });
      document.getElementById("abBody").innerHTML = filtered.map((b) => `
        <tr>
          <td>${b.id}</td>
          <td>${esc(b.clientName)}</td>
          <td>${esc(b.packageName)}</td>
          <td>${esc(b.photographerName)}</td>
          <td>${esc(b.shootDate)} ${esc(b.startTime)}</td>
          <td>${esc(b.location)}</td>
          <td>${money(b.totalAmount)} / ${money(b.paidAmount)} / <strong style="color:var(--yellow);">${money(b.balance)}</strong></td>
          <td><span class="badge badge-${b.status}">${b.status}</span></td>
          <td class="toolbar">
            <button class="btn btn-outline btn-sm edit-b" data-id="${b.id}">EDIT</button>
            <button class="btn btn-danger btn-sm del-b" data-id="${b.id}">DEL</button>
          </td>
        </tr>`).join("") || `<tr><td colspan="9">No bookings found.</td></tr>`;

      document.querySelectorAll(".edit-b").forEach((btn) => btn.addEventListener("click", () => {
        const s = loadStore();
        const b = s.bookings.find((x) => x.id === Number(btn.dataset.id));
        if (!b) return;
        document.getElementById("abEditId").value = b.id;
        document.getElementById("abClient").value = b.clientId;
        document.getElementById("abPackage").value = b.packageId;
        document.getElementById("abPhotog").value = b.photographerId;
        document.getElementById("abDate").value = b.shootDate;
        document.getElementById("abTime").value = b.startTime;
        document.getElementById("abLocation").value = b.location;
        document.getElementById("abStatus").value = b.status;
        document.getElementById("abPaid").value = b.paidAmount;
        document.getElementById("bFormTitle").textContent = `Edit Booking #${b.id}`;
        document.getElementById("abCancelEdit").classList.remove("hidden");
      }));

      document.querySelectorAll(".del-b").forEach((btn) => btn.addEventListener("click", () => {
        if (!confirm("Delete this booking?")) return;
        const s = loadStore();
        s.bookings = s.bookings.filter((x) => x.id !== Number(btn.dataset.id));
        saveStore(s);
        drawTable();
      }));
    };

    document.getElementById("abCancelEdit").addEventListener("click", () => renderTab("admin_bookings"));
    document.getElementById("abSearch").addEventListener("input", drawTable);
    document.getElementById("abFilter").addEventListener("change", drawTable);
    document.getElementById("adminBookingForm").addEventListener("submit", (e) => {
      e.preventDefault();
      const errEl = document.getElementById("abError");
      errEl.textContent = "";
      try {
        const s = loadStore();
        const editId = document.getElementById("abEditId").value ? Number(document.getElementById("abEditId").value) : null;
        const clientId = Number(document.getElementById("abClient").value);
        const packageId = Number(document.getElementById("abPackage").value);
        const photographerId = Number(document.getElementById("abPhotog").value);
        const shootDate = validateIsoDate(document.getElementById("abDate").value);
        const startMin = parseTimeMinutes(document.getElementById("abTime").value);
        const startTime = document.getElementById("abTime").value.trim();
        const location = document.getElementById("abLocation").value.trim();
        const status = document.getElementById("abStatus").value;
        const paidAmount = Number(document.getElementById("abPaid").value || 0);
        if (!location) throw new Error("Location is required.");
        const pkg = s.packages.find((p) => p.id === packageId);
        if (!pkg) throw new Error("Selected package not found.");
        const totalAmount = Number(pkg.price);
        if (paidAmount < 0 || paidAmount > totalAmount) throw new Error(`Paid amount must be between $0.00 and ${money(totalAmount)}.`);
        if (status !== "Cancelled") checkOverlap(s, photographerId, shootDate, startMin, pkg.duration_hours, editId);

        if (editId) {
          const idx = s.bookings.findIndex((b) => b.id === editId);
          s.bookings[idx] = { id: editId, clientId, packageId, photographerId, shootDate, startTime, location, status, totalAmount, paidAmount };
        } else {
          const id = s.nextIds.booking++;
          s.bookings.push({ id, clientId, packageId, photographerId, shootDate, startTime, location, status, totalAmount, paidAmount });
        }
        saveStore(s);
        renderTab("admin_bookings");
      } catch (err) {
        errEl.textContent = `Error: ${err.message}`;
      }
    });
    drawTable();
    return;
  }

  if (tabId === "admin_clients") {
    root.innerHTML = `
      <div class="panel">
        <div class="panel-header"><h2 class="panel-title" id="cFormTitle">Add Client</h2></div>
        <form id="clientForm" class="form-grid">
          <input type="hidden" id="cEditId" />
          <div class="field"><label>Name *</label><input id="cName" required /></div>
          <div class="field"><label>Phone</label><input id="cPhone" /></div>
          <div class="field"><label>Email *</label><input id="cEmail" type="email" required /></div>
          <div class="field"><label>Address</label><input id="cAddress" /></div>
          <div class="field" style="justify-content:flex-end;"><button type="submit" class="btn btn-magenta">SAVE CLIENT</button></div>
        </form>
        <p id="cError" class="error-msg"></p>
      </div>
      <div class="panel">
        <div class="panel-header"><h2 class="panel-title">Clients</h2><input id="cSearch" placeholder="Search clients..." style="width:220px;" /></div>
        <div class="table-wrap"><table><thead><tr><th>ID</th><th>Name</th><th>Phone</th><th>Email</th><th>Address</th><th>Actions</th></tr></thead><tbody id="cBody"></tbody></table></div>
      </div>`;

    const draw = () => {
      const s = loadStore();
      const q = document.getElementById("cSearch").value.toLowerCase();
      const rows = s.clients.filter((c) => !q || `${c.name} ${c.email} ${c.phone} ${c.address}`.toLowerCase().includes(q));
      document.getElementById("cBody").innerHTML = rows.map((c) => `
        <tr>
          <td>${c.id}</td><td>${esc(c.name)}</td><td>${esc(c.phone)}</td><td>${esc(c.email)}</td><td>${esc(c.address)}</td>
          <td class="toolbar">
            <button class="btn btn-outline btn-sm edit-c" data-id="${c.id}">EDIT</button>
            <button class="btn btn-danger btn-sm del-c" data-id="${c.id}">DEL</button>
          </td>
        </tr>`).join("");
      document.querySelectorAll(".edit-c").forEach((b) => b.addEventListener("click", () => {
        const c = loadStore().clients.find((x) => x.id === Number(b.dataset.id));
        if (!c) return;
        document.getElementById("cEditId").value = c.id;
        document.getElementById("cName").value = c.name;
        document.getElementById("cPhone").value = c.phone;
        document.getElementById("cEmail").value = c.email;
        document.getElementById("cAddress").value = c.address;
        document.getElementById("cFormTitle").textContent = `Edit Client #${c.id}`;
      }));
      document.querySelectorAll(".del-c").forEach((b) => b.addEventListener("click", () => {
        const id = Number(b.dataset.id);
        const s2 = loadStore();
        if (s2.bookings.some((bk) => bk.clientId === id)) {
          document.getElementById("cError").textContent = "Error: Cannot delete client used by existing bookings.";
          return;
        }
        s2.clients = s2.clients.filter((x) => x.id !== id);
        s2.users = s2.users.filter((u) => !(u.role === "Client" && u.linkedId === id));
        saveStore(s2);
        draw();
      }));
    };
    document.getElementById("cSearch").addEventListener("input", draw);
    document.getElementById("clientForm").addEventListener("submit", (e) => {
      e.preventDefault();
      const errEl = document.getElementById("cError");
      errEl.textContent = "";
      try {
        const name = document.getElementById("cName").value.trim();
        const phone = document.getElementById("cPhone").value.trim();
        const email = document.getElementById("cEmail").value.trim();
        const address = document.getElementById("cAddress").value.trim();
        if (!name) throw new Error("Client name is required.");
        if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) throw new Error("Invalid email format.");
        const s = loadStore();
        const editId = document.getElementById("cEditId").value ? Number(document.getElementById("cEditId").value) : null;
        if (editId) {
          const idx = s.clients.findIndex((x) => x.id === editId);
          s.clients[idx] = { id: editId, name, phone, email, address };
        } else {
          s.clients.push({ id: s.nextIds.client++, name, phone, email, address });
        }
        saveStore(s);
        renderTab("admin_clients");
      } catch (err) {
        errEl.textContent = `Error: ${err.message}`;
      }
    });
    draw();
    return;
  }

  if (tabId === "admin_packages") {
    root.innerHTML = `
      <div class="panel">
        <div class="panel-header"><h2 class="panel-title" id="pFormTitle">Add Package</h2></div>
        <form id="pkgForm" class="form-grid">
          <input type="hidden" id="pEditId" />
          <div class="field"><label>Name *</label><input id="pName" required /></div>
          <div class="field"><label>Price ($ >= 0) *</label><input id="pPrice" type="number" step="0.01" min="0" required /></div>
          <div class="field"><label>Duration (Hours > 0) *</label><input id="pDur" type="number" step="0.5" min="0.5" value="2" required /></div>
          <div class="field"><label>Description</label><input id="pDesc" /></div>
          <div class="field" style="justify-content:flex-end;"><button type="submit" class="btn btn-magenta">SAVE PACKAGE</button></div>
        </form>
        <p id="pError" class="error-msg"></p>
      </div>
      <div class="panel">
        <div class="panel-header"><h2 class="panel-title">Packages</h2><input id="pSearch" placeholder="Search packages..." style="width:220px;" /></div>
        <div class="table-wrap"><table><thead><tr><th>ID</th><th>Name</th><th>Price</th><th>Duration</th><th>Description</th><th>Actions</th></tr></thead><tbody id="pBody"></tbody></table></div>
      </div>`;
    const draw = () => {
      const s = loadStore();
      const q = document.getElementById("pSearch").value.toLowerCase();
      const rows = s.packages.filter((p) => !q || `${p.name} ${p.description}`.toLowerCase().includes(q));
      document.getElementById("pBody").innerHTML = rows.map((p) => `
        <tr>
          <td>${p.id}</td><td>${esc(p.name)}</td><td>${money(p.price)}</td><td>${p.duration_hours} hrs</td><td>${esc(p.description)}</td>
          <td class="toolbar">
            <button class="btn btn-outline btn-sm edit-p" data-id="${p.id}">EDIT</button>
            <button class="btn btn-danger btn-sm del-p" data-id="${p.id}">DEL</button>
          </td>
        </tr>`).join("");
      document.querySelectorAll(".edit-p").forEach((b) => b.addEventListener("click", () => {
        const p = loadStore().packages.find((x) => x.id === Number(b.dataset.id));
        if (!p) return;
        document.getElementById("pEditId").value = p.id;
        document.getElementById("pName").value = p.name;
        document.getElementById("pPrice").value = p.price;
        document.getElementById("pDur").value = p.duration_hours;
        document.getElementById("pDesc").value = p.description;
        document.getElementById("pFormTitle").textContent = `Edit Package #${p.id}`;
      }));
      document.querySelectorAll(".del-p").forEach((b) => b.addEventListener("click", () => {
        const id = Number(b.dataset.id);
        const s2 = loadStore();
        if (s2.bookings.some((bk) => bk.packageId === id)) {
          document.getElementById("pError").textContent = "Error: Cannot delete package used by existing bookings.";
          return;
        }
        s2.packages = s2.packages.filter((x) => x.id !== id);
        saveStore(s2);
        draw();
      }));
    };
    document.getElementById("pSearch").addEventListener("input", draw);
    document.getElementById("pkgForm").addEventListener("submit", (e) => {
      e.preventDefault();
      const errEl = document.getElementById("pError");
      errEl.textContent = "";
      try {
        const name = document.getElementById("pName").value.trim();
        const price = Number(document.getElementById("pPrice").value);
        const dur = Number(document.getElementById("pDur").value);
        const desc = document.getElementById("pDesc").value.trim();
        if (!name) throw new Error("Package name is required.");
        if (price < 0) throw new Error("Price must be 0 or greater.");
        if (dur <= 0) throw new Error("Duration must be greater than 0 hours.");
        const s = loadStore();
        const editId = document.getElementById("pEditId").value ? Number(document.getElementById("pEditId").value) : null;
        if (editId) {
          const idx = s.packages.findIndex((x) => x.id === editId);
          s.packages[idx] = { id: editId, name, description: desc, price, duration_hours: dur };
        } else {
          s.packages.push({ id: s.nextIds.package++, name, description: desc, price, duration_hours: dur });
        }
        saveStore(s);
        renderTab("admin_packages");
      } catch (err) {
        errEl.textContent = `Error: ${err.message}`;
      }
    });
    draw();
    return;
  }

  if (tabId === "admin_photographers") {
    root.innerHTML = `
      <div class="panel">
        <div class="panel-header"><h2 class="panel-title" id="phFormTitle">Add Photographer (Auto-creates Login)</h2></div>
        <form id="phForm" class="form-grid">
          <input type="hidden" id="phEditId" />
          <div class="field"><label>Name *</label><input id="phName" required /></div>
          <div class="field"><label>Phone</label><input id="phPhone" /></div>
          <div class="field"><label>Specialty *</label><input id="phSpec" required /></div>
          <div class="field"><label>Login Username (auto if blank)</label><input id="phUser" /></div>
          <div class="field"><label>Initial Password (default: photo123)</label><input id="phPass" value="photo123" /></div>
          <div class="field" style="justify-content:flex-end;"><button type="submit" class="btn btn-magenta">SAVE PHOTOGRAPHER</button></div>
        </form>
        <p id="phError" class="error-msg"></p>
      </div>
      <div class="panel">
        <div class="panel-header"><h2 class="panel-title">Photographers</h2><input id="phSearch" placeholder="Search photographers..." style="width:220px;" /></div>
        <div class="table-wrap"><table><thead><tr><th>ID</th><th>Name</th><th>Phone</th><th>Specialty</th><th>Username</th><th>Actions</th></tr></thead><tbody id="phBody"></tbody></table></div>
      </div>`;
    const draw = () => {
      const s = loadStore();
      const q = document.getElementById("phSearch").value.toLowerCase();
      const rows = s.photographers.filter((ph) => !q || `${ph.name} ${ph.specialty} ${ph.phone}`.toLowerCase().includes(q));
      document.getElementById("phBody").innerHTML = rows.map((ph) => {
        const u = s.users.find((usr) => usr.role === "Photographer" && usr.linkedId === ph.id);
        return `
        <tr>
          <td>${ph.id}</td><td>${esc(ph.name)}</td><td>${esc(ph.phone)}</td><td>${esc(ph.specialty)}</td><td><code>${esc(u ? u.username : "-")}</code></td>
          <td class="toolbar">
            <button class="btn btn-outline btn-sm edit-ph" data-id="${ph.id}">EDIT</button>
            <button class="btn btn-danger btn-sm del-ph" data-id="${ph.id}">DEL</button>
          </td>
        </tr>`;
      }).join("");
      document.querySelectorAll(".edit-ph").forEach((b) => b.addEventListener("click", () => {
        const ph = loadStore().photographers.find((x) => x.id === Number(b.dataset.id));
        if (!ph) return;
        document.getElementById("phEditId").value = ph.id;
        document.getElementById("phName").value = ph.name;
        document.getElementById("phPhone").value = ph.phone;
        document.getElementById("phSpec").value = ph.specialty;
        document.getElementById("phFormTitle").textContent = `Edit Photographer #${ph.id}`;
      }));
      document.querySelectorAll(".del-ph").forEach((b) => b.addEventListener("click", () => {
        const id = Number(b.dataset.id);
        const s2 = loadStore();
        if (s2.bookings.some((bk) => bk.photographerId === id)) {
          document.getElementById("phError").textContent = "Error: Cannot delete photographer assigned to existing bookings.";
          return;
        }
        s2.photographers = s2.photographers.filter((x) => x.id !== id);
        s2.users = s2.users.filter((u) => !(u.role === "Photographer" && u.linkedId === id));
        saveStore(s2);
        draw();
      }));
    };
    document.getElementById("phSearch").addEventListener("input", draw);
    document.getElementById("phForm").addEventListener("submit", (e) => {
      e.preventDefault();
      const errEl = document.getElementById("phError");
      errEl.textContent = "";
      try {
        const name = document.getElementById("phName").value.trim();
        const phone = document.getElementById("phPhone").value.trim();
        const spec = document.getElementById("phSpec").value.trim();
        if (!name || !spec) throw new Error("Name and specialty are required.");
        const s = loadStore();
        const editId = document.getElementById("phEditId").value ? Number(document.getElementById("phEditId").value) : null;
        if (editId) {
          const idx = s.photographers.findIndex((x) => x.id === editId);
          s.photographers[idx] = { id: editId, name, phone, specialty: spec };
        } else {
          const id = s.nextIds.photographer++;
          s.photographers.push({ id, name, phone, specialty: spec });
          let uname = document.getElementById("phUser").value.trim();
          const upass = document.getElementById("phPass").value.trim() || "photo123";
          if (!uname) uname = `photo${id}`;
          if (uname.length < 3) throw new Error("Username must be at least 3 characters.");
          if (s.users.some((u) => u.username === uname)) throw new Error(`Username '${uname}' already exists.`);
          s.users.push({ id: s.nextIds.user++, username: uname, password: upass, role: "Photographer", linkedId: id });
          alert(`Photographer added! Auto-created login: ${uname} / ${upass}`);
        }
        saveStore(s);
        renderTab("admin_photographers");
      } catch (err) {
        errEl.textContent = `Error: ${err.message}`;
      }
    });
    draw();
    return;
  }

  // ================= CLIENT PORTAL =================
  if (tabId === "client_home") {
    const mine = bookings.filter((b) => b.clientId === currentSession.linkedId);
    root.innerHTML = `
      <div class="kpi-grid">
        <div class="kpi-card"><div class="kpi-label">My Bookings</div><div class="kpi-value">${mine.length}</div></div>
        <div class="kpi-card yellow"><div class="kpi-label">Pending</div><div class="kpi-value">${mine.filter((b) => b.status === "Pending").length}</div></div>
        <div class="kpi-card magenta"><div class="kpi-label">Confirmed</div><div class="kpi-value">${mine.filter((b) => b.status === "Confirmed").length}</div></div>
        <div class="kpi-card green"><div class="kpi-label">Completed</div><div class="kpi-value">${mine.filter((b) => b.status === "Completed").length}</div></div>
      </div>
      <div class="panel">
        <div class="panel-header">
          <h2 class="panel-title">Studio Packages</h2>
          <button id="goBookBtn" class="btn btn-magenta">BOOK A SESSION</button>
        </div>
        <div class="cards-grid">
          ${store.packages.map((p) => `
            <div class="pkg-card">
              <h3>${esc(p.name)}</h3>
              <div class="pkg-price">${money(p.price)}</div>
              <p style="color:var(--magenta);font-size:0.82rem;margin-bottom:6px;">Duration: ${p.duration_hours} hrs</p>
              <p style="color:var(--text-dim);font-size:0.86rem;">${esc(p.description)}</p>
            </div>`).join("")}
        </div>
      </div>`;
    document.getElementById("goBookBtn").addEventListener("click", () => {
      currentTab = "client_book";
      renderApp();
    });
    return;
  }

  if (tabId === "client_book") {
    root.innerHTML = `
      <div class="panel">
        <div class="panel-header"><h2 class="panel-title">Request a Photography Session</h2></div>
        <form id="clientBookForm" class="form-grid">
          <div class="field"><label>Package</label><select id="cbPkg">${store.packages.map((p) => `<option value="${p.id}">${esc(p.name)} (${money(p.price)}, ${p.duration_hours}h)</option>`).join("")}</select></div>
          <div class="field"><label>Photographer</label><select id="cbPhotog">${store.photographers.map((ph) => `<option value="${ph.id}">${esc(ph.name)} (${esc(ph.specialty)})</option>`).join("")}</select></div>
          <div class="field"><label>Date (YYYY-MM-DD)</label><input type="date" id="cbDate" value="${todayIso()}" required /></div>
          <div class="field"><label>Time (HH:MM)</label><input id="cbTime" value="16:00" required /></div>
          <div class="field" style="grid-column:1 / -1;"><label>Location</label><input id="cbLoc" placeholder="Enter studio or venue address" required /></div>
          <div style="grid-column:1 / -1;"><button type="submit" class="btn btn-magenta">SUBMIT REQUEST</button></div>
        </form>
        <p id="cbError" class="error-msg"></p>
      </div>`;

    document.getElementById("clientBookForm").addEventListener("submit", (e) => {
      e.preventDefault();
      const errEl = document.getElementById("cbError");
      errEl.textContent = "";
      try {
        const s = loadStore();
        const packageId = Number(document.getElementById("cbPkg").value);
        const photographerId = Number(document.getElementById("cbPhotog").value);
        const shootDate = validateIsoDate(document.getElementById("cbDate").value);
        if (shootDate < todayIso()) throw new Error("Shoot date cannot be in the past.");
        const startTime = document.getElementById("cbTime").value.trim();
        const startMin = parseTimeMinutes(startTime);
        const location = document.getElementById("cbLoc").value.trim();
        if (!location) throw new Error("Location is required.");
        const pkg = s.packages.find((p) => p.id === packageId);
        checkOverlap(s, photographerId, shootDate, startMin, pkg.duration_hours);

        s.bookings.push({
          id: s.nextIds.booking++,
          clientId: currentSession.linkedId,
          packageId,
          photographerId,
          shootDate,
          startTime,
          location,
          status: "Pending",
          totalAmount: Number(pkg.price),
          paidAmount: 0,
        });
        saveStore(s);
        currentTab = "client_bookings";
        renderApp();
      } catch (err) {
        errEl.textContent = `Error: ${err.message}`;
      }
    });
    return;
  }

  if (tabId === "client_bookings") {
    const mine = bookings.filter((b) => b.clientId === currentSession.linkedId);
    root.innerHTML = `
      <div class="panel">
        <div class="panel-header"><h2 class="panel-title">My Bookings</h2></div>
        <div class="table-wrap">
          <table>
            <thead><tr><th>ID</th><th>Package</th><th>Photographer</th><th>Date</th><th>Time</th><th>Location</th><th>Total</th><th>Paid</th><th>Balance</th><th>Status</th><th>Action</th></tr></thead>
            <tbody>
              ${mine.map((b) => `
                <tr>
                  <td>${b.id}</td><td>${esc(b.packageName)}</td><td>${esc(b.photographerName)}</td><td>${esc(b.shootDate)}</td><td>${esc(b.startTime)}</td><td>${esc(b.location)}</td><td>${money(b.totalAmount)}</td><td>${money(b.paidAmount)}</td><td>${money(b.balance)}</td>
                  <td><span class="badge badge-${b.status}">${b.status}</span></td>
                  <td>${(b.status === "Pending" || b.status === "Confirmed") ? `<button class="btn btn-danger btn-sm cancel-mine" data-id="${b.id}">CANCEL</button>` : "-"}</td>
                </tr>`).join("") || `<tr><td colspan="11">You have no bookings yet.</td></tr>`}
            </tbody>
          </table>
        </div>
      </div>`;
    document.querySelectorAll(".cancel-mine").forEach((btn) => btn.addEventListener("click", () => {
      const s = loadStore();
      const bk = s.bookings.find((x) => x.id === Number(btn.dataset.id) && x.clientId === currentSession.linkedId);
      if (bk && (bk.status === "Pending" || bk.status === "Confirmed")) {
        bk.status = "Cancelled";
        saveStore(s);
        renderTab("client_bookings");
      }
    }));
    return;
  }

  // ================= PHOTOGRAPHER PORTAL =================
  if (tabId === "photo_home") {
    const mine = bookings.filter((b) => b.photographerId === currentSession.linkedId);
    root.innerHTML = `
      <div class="kpi-grid">
        <div class="kpi-card"><div class="kpi-label">Assigned Sessions</div><div class="kpi-value">${mine.length}</div></div>
        <div class="kpi-card yellow"><div class="kpi-label">Pending</div><div class="kpi-value">${mine.filter((b) => b.status === "Pending").length}</div></div>
        <div class="kpi-card magenta"><div class="kpi-label">Confirmed</div><div class="kpi-value">${mine.filter((b) => b.status === "Confirmed").length}</div></div>
        <div class="kpi-card green"><div class="kpi-label">Completed</div><div class="kpi-value">${mine.filter((b) => b.status === "Completed").length}</div></div>
      </div>
      <div class="panel">
        <h2 class="panel-title" style="margin-bottom:10px;">Operations Briefing</h2>
        <p style="color:var(--text-dim);margin-bottom:14px;">Accept or decline Pending client requests and mark Confirmed shoots as Completed in My Schedule.</p>
        <button id="goSchedBtn" class="btn btn-magenta">OPEN MY SCHEDULE</button>
      </div>`;
    document.getElementById("goSchedBtn").addEventListener("click", () => {
      currentTab = "photo_schedule";
      renderApp();
    });
    return;
  }

  if (tabId === "photo_schedule") {
    const mine = bookings.filter((b) => b.photographerId === currentSession.linkedId);
    root.innerHTML = `
      <div class="panel">
        <div class="panel-header"><h2 class="panel-title">My Assigned Schedule</h2></div>
        <div class="table-wrap">
          <table>
            <thead><tr><th>ID</th><th>Date</th><th>Time</th><th>Client</th><th>Client Phone</th><th>Package</th><th>Location</th><th>Status</th><th>Actions</th></tr></thead>
            <tbody>
              ${mine.map((b) => `
                <tr>
                  <td>${b.id}</td><td>${esc(b.shootDate)}</td><td>${esc(b.startTime)}</td><td>${esc(b.clientName)}</td><td>${esc(b.clientPhone)}</td><td>${esc(b.packageName)}</td><td>${esc(b.location)}</td>
                  <td><span class="badge badge-${b.status}">${b.status}</span></td>
                  <td class="toolbar">
                    ${b.status === "Pending" ? `<button class="btn btn-sm ph-act" data-act="accept" data-id="${b.id}">ACCEPT</button><button class="btn btn-danger btn-sm ph-act" data-act="decline" data-id="${b.id}">DECLINE</button>` : ""}
                    ${b.status === "Confirmed" ? `<button class="btn btn-magenta btn-sm ph-act" data-act="complete" data-id="${b.id}">MARK DONE</button>` : ""}
                  </td>
                </tr>`).join("") || `<tr><td colspan="9">No assigned sessions.</td></tr>`}
            </tbody>
          </table>
        </div>
      </div>`;
    document.querySelectorAll(".ph-act").forEach((btn) => btn.addEventListener("click", () => {
      const s = loadStore();
      const bk = s.bookings.find((x) => x.id === Number(btn.dataset.id) && x.photographerId === currentSession.linkedId);
      if (!bk) return;
      const act = btn.dataset.act;
      if (act === "accept" && bk.status === "Pending") bk.status = "Confirmed";
      else if (act === "decline" && bk.status === "Pending") bk.status = "Cancelled";
      else if (act === "complete" && bk.status === "Confirmed") bk.status = "Completed";
      saveStore(s);
      renderTab("photo_schedule");
    }));
  }
}

document.addEventListener("DOMContentLoaded", () => {
  const loginForm = document.getElementById("loginForm");
  const registerForm = document.getElementById("registerForm");
  const showLoginBtn = document.getElementById("showLoginTabBtn");
  const showRegBtn = document.getElementById("showRegisterTabBtn");

  showLoginBtn.addEventListener("click", () => {
    showLoginBtn.classList.add("active");
    showRegBtn.classList.remove("active");
    loginForm.classList.remove("hidden");
    registerForm.classList.add("hidden");
  });

  showRegBtn.addEventListener("click", () => {
    showRegBtn.classList.add("active");
    showLoginBtn.classList.remove("active");
    registerForm.classList.remove("hidden");
    loginForm.classList.add("hidden");
  });

  loginForm.addEventListener("submit", (e) => {
    e.preventDefault();
    const errEl = document.getElementById("loginError");
    errEl.textContent = "";
    const role = document.getElementById("loginRole").value;
    const username = document.getElementById("loginUser").value.trim();
    const password = document.getElementById("loginPass").value;
    const store = loadStore();
    const user = store.users.find((u) => u.role === role && u.username === username && u.password === password);
    if (!user) {
      errEl.textContent = "Error: Invalid login credentials for the selected role.";
      return;
    }
    let displayName = user.username;
    if (role === "Admin") displayName = "Studio Admin";
    else if (role === "Client") displayName = (store.clients.find((c) => c.id === user.linkedId) || {}).name || username;
    else if (role === "Photographer") displayName = (store.photographers.find((p) => p.id === user.linkedId) || {}).name || username;

    setSession({ id: user.id, username: user.username, role: user.role, linkedId: user.linkedId, displayName });
    renderApp();
  });

  registerForm.addEventListener("submit", (e) => {
    e.preventDefault();
    const errEl = document.getElementById("registerError");
    errEl.textContent = "";
    const name = document.getElementById("regName").value.trim();
    const email = document.getElementById("regEmail").value.trim();
    const phone = document.getElementById("regPhone").value.trim();
    const address = document.getElementById("regAddress").value.trim();
    const username = document.getElementById("regUser").value.trim();
    const password = document.getElementById("regPass").value;

    if (!name) { errEl.textContent = "Error: Full name is required."; return; }
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) { errEl.textContent = "Error: Invalid email format."; return; }
    if (username.length < 3) { errEl.textContent = "Error: Username must be at least 3 characters."; return; }
    if (password.length < 4) { errEl.textContent = "Error: Password must be at least 4 characters."; return; }

    const store = loadStore();
    if (store.users.some((u) => u.username === username)) {
      errEl.textContent = "Error: Username already exists.";
      return;
    }

    const clientId = store.nextIds.client++;
    store.clients.push({ id: clientId, name, phone, email, address });
    const userId = store.nextIds.user++;
    store.users.push({ id: userId, username, password, role: "Client", linkedId: clientId });
    saveStore(store);

    setSession({ id: userId, username, role: "Client", linkedId: clientId, displayName: name });
    renderApp();
  });

  document.getElementById("logoutBtn").addEventListener("click", () => {
    setSession(null);
    currentTab = "";
    renderApp();
  });

  renderApp();
});
