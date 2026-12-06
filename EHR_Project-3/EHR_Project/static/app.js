const $ = id => document.getElementById(id);
let cached = [];

async function api(url, opt = {}) {
    let r = await fetch(url, {
        headers: { "Content-Type": "application/json" },
        ...opt
    });

    let d = {};
    try {
        d = await r.json();
    } catch {}

    if (!r.ok) throw Error(d.detail || "Request failed");
    return d;
}

function esc(x) {
    return String(x ?? "").replace(/[&<>"']/g, c => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#39;"
    }[c]));
}

function msg(s) {
    let t = $("toast");
    if (!t) {
        alert(s);
        return;
    }
    t.textContent = s;
    t.style.display = "block";
    setTimeout(() => t.style.display = "none", 2500);
}

// PAGE NAVIGATION
async function page(n) {
    const target = $(n);

    if (!target) {
        msg("Page not found: " + n);
        return;
    }

    document.querySelectorAll(".section").forEach(x => {
        x.classList.add("hidden");
    });

    target.classList.remove("hidden");

    document.querySelectorAll(".nav").forEach(x => {
        x.classList.toggle("active", x.dataset.page === n);
    });

    const headings = {
        dashboard: "EHR Dashboard",
        patients: "Patients",
        appointments: "Appointments",
        records: "Medical Records",
        settings: "Settings"
    };

    if ($("heading")) {
        $("heading").textContent = headings[n] || n;
    }

    if ($("headadd")) {
        $("headadd").style.display =
            ["dashboard", "patients"].includes(n) ? "block" : "none";
    }

    const loaders = {
        dashboard: loadDashboard,
        patients: loadPatients,
        appointments: loadAppointments,
        records: loadRecords
    };

    if (loaders[n]) {
        try {
            await loaders[n]();
        } catch (e) {
            msg(e.message);
        }
    }
}

// MENU CLICK EVENTS
document.querySelectorAll(".nav").forEach(b => {
    b.addEventListener("click", e => {
        e.preventDefault();
        page(b.dataset.page);
    });
});

function closeModal() {
    $("modal")?.classList.add("hidden");
}

function field(label, name, type = "text", required = false) {
    return `<label>${label}<input name="${name}" type="${type}" ${required ? "required" : ""}></label>`;
}

function select(label, name, opts) {
    return `<label>${label}<select name="${name}">${opts.map(x => `<option>${x}</option>`).join("")}</select></label>`;
}

function form(title, html, save) {
    $("mtitle").textContent = title;

    $("form").innerHTML = `
        <div class="formgrid">${html}</div>
        <div class="actions">
            <button type="button" onclick="closeModal()">Cancel</button>
            <button class="primary">Save</button>
        </div>
    `;

    $("modal").classList.remove("hidden");

    $("form").onsubmit = async e => {
        e.preventDefault();

        let d = Object.fromEntries(new FormData(e.target));

        try {
            await save(d);
            closeModal();
            msg("Saved successfully");
            refresh();
        } catch (x) {
            msg(x.message);
        }
    };
}

function refresh() {
    let n = document.querySelector(".nav.active")?.dataset.page || "dashboard";
    page(n);
}

// ADD PATIENT
function patientForm() {
    form(
        "Add Patient",
        '<div class="form-grid">' +
        '<div class="form-field full">' +
        field("Full name", "name", "text", true) +
        '</div>' +
        '<div class="form-field">' +
        field("Age", "age", "number") +
        '</div>' +
        '<div class="form-field">' +
        select("Gender", "gender", ["", "Male", "Female", "Other"]) +
        '</div>' +
        '<div class="form-field">' +
        field("Phone", "phone") +
        '</div>' +
        '<div class="form-field">' +
        field("Email", "email", "email") +
        '</div>' +
        '<div class="form-field">' +
        field("Department", "department") +
        '</div>' +
        '<div class="form-field">' +
        select("Status", "status", ["Active", "Inactive"]) +
        '</div>' +
        '</div>',

        async d => {
            d.age = d.age ? Number(d.age) : null;

            await api("/api/patients", {
                method: "POST",
                body: JSON.stringify(d)
            });
        }
    );
}

// DASHBOARD
async function loadDashboard() {
    let d = await api("/api/dashboard");

    $("pc").textContent = d.patients;
    $("ac").textContent = d.appointments;
    $("rc").textContent = d.records;

    $("recent").innerHTML = d.recent.map(p => `
        <tr>
            <td>${esc(p.code)}</td>
            <td>${esc(p.name)}</td>
            <td>${esc(p.department)}</td>
            <td>${esc(p.status)}</td>
        </tr>
    `).join("");
}

// PATIENTS
async function loadPatients() {
    cached = await api(
        "/api/patients?search=" +
        encodeURIComponent($("search").value)
    );

    $("ptbody").innerHTML = cached.map(p => `
        <tr>
            <td>${esc(p.code)}</td>
            <td>${esc(p.name)}</td>
            <td>${esc(p.age)}</td>
            <td>${esc(p.gender)}</td>
            <td>${esc(p.phone)}</td>
            <td>${esc(p.department)}</td>
            <td>${esc(p.status)}</td>
            <td>
                <button onclick="editPatient(${p.id})">Edit</button>
                <button onclick="delPatient(${p.id})">Delete</button>
            </td>
        </tr>
    `).join("") || "<tr><td colspan=8>No patients found</td></tr>";
}

function editPatient(id) {
    let p = cached.find(x => x.id === id);

    if (!p) return msg("Patient not found");

    form(
        "Edit Patient",
        field("Full name", "name", "text", true) +
        field("Age", "age", "number") +
        select("Gender", "gender", ["", "Male", "Female", "Other"]) +
        field("Phone", "phone") +
        field("Email", "email", "email") +
        field("Department", "department") +
        select("Status", "status", ["Active", "Inactive"]),

        async d => {
            d.age = d.age ? Number(d.age) : null;

            await api("/api/patients/" + id, {
                method: "PUT",
                body: JSON.stringify(d)
            });
        }
    );

    for (let [k, v] of Object.entries(p)) {
        let e = $("form").elements[k];
        if (e) e.value = v ?? "";
    }
}

async function delPatient(id) {
    if (confirm("Delete patient and linked appointments/records?")) {
        await api("/api/patients/" + id, {
            method: "DELETE"
        });
        refresh();
    }
}

// PATIENT OPTIONS
async function patientOpts() {
    let p = await api("/api/patients");

    return p.map(x => `
        <option value="${x.id}">
            ${esc(x.code)} - ${esc(x.name)}
        </option>
    `).join("");
}

// APPOINTMENT FORM
async function appointmentForm() {
    let opts = await patientOpts();

    if (!opts) {
        msg("Add a patient first");
        return;
    }

    form(
        "Add Appointment",

        '<div class="form-grid">' +
        '<div class="form-field">' +
        `<label>Patient<select name="patient_id" required>${opts}</select></label>` +
        '</div>' +
        '<div class="form-field">' +
        field("Doctor", "doctor", "text", true) +
        '</div>' +
        '<div class="form-field">' +
        field("Department", "department") +
        '</div>' +
        '<div class="form-field">' +
        field("Date", "date", "date", true) +
        '</div>' +
        '<div class="form-field">' +
        field("Time", "time", "time", true) +
        '</div>' +
        '<div class="form-field">' +
        field("Reason", "reason") +
        '</div>' +
        '<div class="form-field full">' +
        select("Status", "status", ["Scheduled", "Completed", "Cancelled"]) +
        '</div>' +
        '</div>',

        async d => {
            d.patient_id = Number(d.patient_id);

            await api("/api/appointments", {
                method: "POST",
                body: JSON.stringify(d)
            });
        }
    );
}

// APPOINTMENTS
async function loadAppointments() {
    let a = await api("/api/appointments");

    $("atbody").innerHTML = a.map(x => `
        <tr>
            <td>${esc(x.code)} ${esc(x.patient_name)}</td>
            <td>${esc(x.doctor)}</td>
            <td>${esc(x.department)}</td>
            <td>${esc(x.date)}</td>
            <td>${esc(x.time)}</td>
            <td>${esc(x.status)}</td>
            <td>
                <button onclick="statusAppt(${x.id})">Status</button>
                <button onclick="delAppt(${x.id})">Delete</button>
            </td>
        </tr>
    `).join("") || "<tr><td colspan=7>No appointments</td></tr>";
}

async function statusAppt(id) {
    let s = prompt("Status: Scheduled, Completed or Cancelled");

    if (s) {
        await api(
            `/api/appointments/${id}?status=${encodeURIComponent(s)}`,
            { method: "PATCH" }
        );
        refresh();
    }
}

async function delAppt(id) {
    if (confirm("Delete appointment?")) {
        await api("/api/appointments/" + id, {
            method: "DELETE"
        });
        refresh();
    }
}

// MEDICAL RECORD FORM
async function recordForm() {
    let opts = await patientOpts();

    if (!opts) {
        msg("Add a patient first");
        return;
    }

    form(
        "Add Medical Record",

        '<div class="form-grid">' +
        '<div class="form-field">' +
        `<label>Patient<select name="patient_id" required>${opts}</select></label>` +
        '</div>' +
        '<div class="form-field">' +
        field("Visit date", "visit_date", "date", true) +
        '</div>' +
        '<div class="form-field full">' +
        field("Diagnosis", "diagnosis", "text", true) +
        '</div>' +
        '<div class="form-field full">' +
        field("Treatment", "treatment") +
        '</div>' +
        '<div class="form-field full">' +
        field("Prescription", "prescription") +
        '</div>' +
        '<div class="form-field full">' +
        '<label>Notes<textarea name="notes"></textarea></label>' +
        '</div>' +
        '</div>',

        async d => {
            d.patient_id = Number(d.patient_id);

            await api("/api/records", {
                method: "POST",
                body: JSON.stringify(d)
            });
        }
    );
}

// MEDICAL RECORDS
async function loadRecords() {
    let a = await api("/api/records");

    $("rtbody").innerHTML = a.map(x => `
        <tr>
            <td>${esc(x.code)} ${esc(x.patient_name)}</td>
            <td>${esc(x.visit_date)}</td>
            <td>${esc(x.diagnosis)}</td>
            <td>${esc(x.treatment)}</td>
            <td>${esc(x.prescription)}</td>
            <td>
                <button onclick="delRecord(${x.id})">Delete</button>
            </td>
        </tr>
    `).join("") || "<tr><td colspan=6>No records</td></tr>";
}

async function delRecord(id) {
    if (confirm("Delete medical record?")) {
        await api("/api/records/" + id, {
            method: "DELETE"
        });
        refresh();
    }
}

// START APPLICATION
page("dashboard");