from pathlib import Path
import sqlite3
from datetime import datetime
from typing import Optional

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

# ==============================
# PROJECT CONFIGURATION
# ==============================

ROOT = Path(__file__).resolve().parent
DB = ROOT / "ehr.db"

TEMPLATE_DIR = ROOT / "templates"
STATIC_DIR = ROOT / "static"

TEMPLATE_DIR.mkdir(exist_ok=True)
STATIC_DIR.mkdir(exist_ok=True)

app = FastAPI(
    title="EHR Management System",
    version="1.0.0"
)

app.mount(
    "/static",
    StaticFiles(directory=str(STATIC_DIR)),
    name="static"
)

templates = Jinja2Templates(directory=str(TEMPLATE_DIR))


# ==============================
# DATABASE CONNECTION
# ==============================

def db():
    connection = sqlite3.connect(DB)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys=ON")
    return connection


# ==============================
# DATABASE INITIALIZATION
# ==============================

@app.on_event("startup")
def init_db():

    with db() as c:

        c.executescript("""
        CREATE TABLE IF NOT EXISTS patients (
            id INTEGER PRIMARY KEY,
            code TEXT UNIQUE,
            name TEXT NOT NULL,
            age INTEGER,
            gender TEXT,
            phone TEXT,
            email TEXT,
            department TEXT,
            status TEXT DEFAULT 'Active',
            created_at TEXT
        );

        CREATE TABLE IF NOT EXISTS appointments (
            id INTEGER PRIMARY KEY,
            patient_id INTEGER NOT NULL,
            doctor TEXT NOT NULL,
            department TEXT,
            date TEXT NOT NULL,
            time TEXT NOT NULL,
            reason TEXT,
            status TEXT DEFAULT 'Scheduled',
            FOREIGN KEY(patient_id)
            REFERENCES patients(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS records (
            id INTEGER PRIMARY KEY,
            patient_id INTEGER NOT NULL,
            visit_date TEXT NOT NULL,
            diagnosis TEXT NOT NULL,
            treatment TEXT,
            prescription TEXT,
            notes TEXT,
            FOREIGN KEY(patient_id)
            REFERENCES patients(id) ON DELETE CASCADE
        );
        """)

        count = c.execute(
            "SELECT COUNT(*) FROM patients"
        ).fetchone()[0]

        if count == 0:

            now = datetime.now().isoformat(timespec="minutes")

            c.executemany("""
                INSERT INTO patients
                (code, name, age, gender, department, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, [
                ("P001", "Arun Kumar", 35, "Male",
                 "Cardiology", "Active", now),

                ("P002", "Priya", 29, "Female",
                 "Neurology", "Active", now),

                ("P003", "Rahul", 42, "Male",
                 "General Medicine", "Active", now)
            ])


# ==============================
# HTML PAGE ROUTING
# ==============================

def show_page(request: Request, filenames):

    for filename in filenames:

        if (TEMPLATE_DIR / filename).exists():

            return templates.TemplateResponse(
                request=request,
                name=filename,
                context={"request": request}
            )

    return HTMLResponse(
        content=(
            "<h2>Page template not found</h2>"
            "<p>Please check your templates folder.</p>"
            f"<p>Expected one of: {', '.join(filenames)}</p>"
        ),
        status_code=404
    )


@app.get("/", response_class=HTMLResponse)
def home(request: Request):

    return show_page(request, ["dashboard.html"])


@app.get("/dashboard", response_class=HTMLResponse)
def dashboard_page(request: Request):

    return show_page(request, ["dashboard.html"])


@app.get("/patients", response_class=HTMLResponse)
def patients_page(request: Request):

    return show_page(request, [
        "patients.html",
        "patient.html",
        "patient_management.html"
    ])


@app.get("/patient-management", response_class=HTMLResponse)
def patient_management_page(request: Request):

    return show_page(request, [
        "patients.html",
        "patient.html",
        "patient_management.html"
    ])


@app.get("/appointments", response_class=HTMLResponse)
def appointments_page(request: Request):

    return show_page(request, [
        "appointments.html",
        "appointment.html"
    ])


@app.get("/settings", response_class=HTMLResponse)
def settings_page(request: Request):

    return show_page(request, ["settings.html"])


@app.get("/register", response_class=HTMLResponse)
def registration_page(request: Request):

    return show_page(request, [
        "registration.html",
        "patient_registration.html"
    ])


@app.get("/medical-records", response_class=HTMLResponse)
def medical_records_page(request: Request):

    return show_page(request, [
        "medical_records.html",
        "records.html"
    ])


# ==============================
# HELPER FUNCTION
# ==============================

def all_rows(sql, args=()):

    with db() as c:

        return [
            dict(row)
            for row in c.execute(sql, args).fetchall()
        ]


# ==============================
# PYDANTIC MODELS
# ==============================

class Patient(BaseModel):

    name: str = Field(min_length=1, max_length=100)
    age: Optional[int] = Field(None, ge=0, le=130)
    gender: Optional[str] = ""
    phone: Optional[str] = ""
    email: Optional[str] = ""
    department: Optional[str] = ""
    status: str = "Active"


class Appointment(BaseModel):

    patient_id: int
    doctor: str
    department: Optional[str] = ""
    date: str
    time: str
    reason: Optional[str] = ""
    status: str = "Scheduled"


class MedicalRecord(BaseModel):

    patient_id: int
    visit_date: str
    diagnosis: str
    treatment: Optional[str] = ""
    prescription: Optional[str] = ""
    notes: Optional[str] = ""


# ==============================
# DASHBOARD API
# ==============================

@app.get("/api/dashboard")
def dashboard():

    with db() as c:

        patients = c.execute(
            "SELECT COUNT(*) FROM patients"
        ).fetchone()[0]

        appointments = c.execute(
            "SELECT COUNT(*) FROM appointments"
        ).fetchone()[0]

        records = c.execute(
            "SELECT COUNT(*) FROM records"
        ).fetchone()[0]

    recent = all_rows(
        "SELECT * FROM patients ORDER BY id DESC LIMIT 5"
    )

    return {
        "patients": patients,
        "appointments": appointments,
        "records": records,
        "recent": recent
    }


# ==============================
# PATIENT MANAGEMENT API
# ==============================

@app.get("/api/patients")
def get_patients(search: str = ""):

    q = f"%{search}%"

    return all_rows("""
        SELECT * FROM patients
        WHERE name LIKE ?
        OR code LIKE ?
        OR phone LIKE ?
        ORDER BY id DESC
    """, (q, q, q))


@app.post("/api/patients")
def add_patient(p: Patient):

    with db() as c:

        n = c.execute(
            "SELECT COALESCE(MAX(id), 0) + 1 FROM patients"
        ).fetchone()[0]

        code = f"P{n:03d}"

        cur = c.execute("""
            INSERT INTO patients
            (code, name, age, gender, phone, email,
             department, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            code,
            p.name,
            p.age,
            p.gender,
            p.phone,
            p.email,
            p.department,
            p.status,
            datetime.now().isoformat(timespec="minutes")
        ))

        return {
            "message": "Patient added successfully",
            "id": cur.lastrowid,
            "code": code
        }


@app.put("/api/patients/{pid}")
def edit_patient(pid: int, p: Patient):

    with db() as c:

        cur = c.execute("""
            UPDATE patients
            SET name=?, age=?, gender=?, phone=?,
                email=?, department=?, status=?
            WHERE id=?
        """, (
            p.name,
            p.age,
            p.gender,
            p.phone,
            p.email,
            p.department,
            p.status,
            pid
        ))

        if not cur.rowcount:
            raise HTTPException(404, "Patient not found")

    return {"message": "Patient updated successfully"}


@app.delete("/api/patients/{pid}")
def delete_patient(pid: int):

    with db() as c:

        cur = c.execute(
            "DELETE FROM patients WHERE id=?",
            (pid,)
        )

        if not cur.rowcount:
            raise HTTPException(404, "Patient not found")

    return {"message": "Patient deleted successfully"}


# ==============================
# APPOINTMENT MANAGEMENT API
# ==============================

@app.get("/api/appointments")
def get_appointments():

    return all_rows("""
        SELECT a.*, p.code, p.name AS patient_name
        FROM appointments a
        JOIN patients p ON p.id = a.patient_id
        ORDER BY a.date DESC, a.time DESC
    """)


@app.post("/api/appointments")
def add_appointment(a: Appointment):

    with db() as c:

        patient = c.execute(
            "SELECT id FROM patients WHERE id=?",
            (a.patient_id,)
        ).fetchone()

        if not patient:
            raise HTTPException(404, "Patient not found")

        cur = c.execute("""
            INSERT INTO appointments
            (patient_id, doctor, department, date,
             time, reason, status)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            a.patient_id,
            a.doctor,
            a.department,
            a.date,
            a.time,
            a.reason,
            a.status
        ))

        return {
            "message": "Appointment added successfully",
            "id": cur.lastrowid
        }


@app.patch("/api/appointments/{aid}")
def appointment_status(aid: int, status: str):

    if status not in (
        "Scheduled",
        "Completed",
        "Cancelled"
    ):
        raise HTTPException(400, "Invalid status")

    with db() as c:

        cur = c.execute(
            "UPDATE appointments SET status=? WHERE id=?",
            (status, aid)
        )

        if not cur.rowcount:
            raise HTTPException(404, "Appointment not found")

    return {"message": "Appointment updated successfully"}


@app.delete("/api/appointments/{aid}")
def delete_appointment(aid: int):

    with db() as c:

        cur = c.execute(
            "DELETE FROM appointments WHERE id=?",
            (aid,)
        )

        if not cur.rowcount:
            raise HTTPException(404, "Appointment not found")

    return {"message": "Appointment deleted successfully"}


# ==============================
# MEDICAL RECORDS API
# ==============================

@app.get("/api/records")
def get_records():

    return all_rows("""
        SELECT r.*, p.code, p.name AS patient_name
        FROM records r
        JOIN patients p ON p.id = r.patient_id
        ORDER BY r.visit_date DESC
    """)


@app.post("/api/records")
def add_record(r: MedicalRecord):

    with db() as c:

        patient = c.execute(
            "SELECT id FROM patients WHERE id=?",
            (r.patient_id,)
        ).fetchone()

        if not patient:
            raise HTTPException(404, "Patient not found")

        cur = c.execute("""
            INSERT INTO records
            (patient_id, visit_date, diagnosis,
             treatment, prescription, notes)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            r.patient_id,
            r.visit_date,
            r.diagnosis,
            r.treatment,
            r.prescription,
            r.notes
        ))

        return {
            "message": "Medical record added successfully",
            "id": cur.lastrowid
        }


@app.delete("/api/records/{rid}")
def delete_record(rid: int):

    with db() as c:

        cur = c.execute(
            "DELETE FROM records WHERE id=?",
            (rid,)
        )

        if not cur.rowcount:
            raise HTTPException(404, "Record not found")

    return {"message": "Medical record deleted successfully"}


# ==============================
# HEALTH CHECK
# ==============================

@app.get("/api/health")
def health():

    return {
        "status": "ok",
        "application": "EHR Management System"
    }


# ==============================
# RUN APPLICATION
# ==============================

if __name__ == "__main__":

    import uvicorn

    uvicorn.run(
        "main:app",
        host="127.0.0.1",
        port=8000,
        reload=True
    )