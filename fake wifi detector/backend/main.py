from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import os
from dotenv import load_dotenv
from fastapi.responses import PlainTextResponse

from services.wifi_scanner import get_current_wifi_info
from services.detector import assess_risk
from db import models, session
from sqlalchemy import select, desc


load_dotenv()

app = FastAPI(title="Fake Wi-Fi Detector", version="0.1.0")

allow_origins = [
    "http://127.0.0.1:5500",
    "http://localhost:5500",
    "http://127.0.0.1:8000",
    "http://localhost:8000",
    "file://"  # Allow local file access
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allow_origins or ["*"],
    allow_origin_regex=r".*",  # allow file:// and any localhost origin
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class StatusResponse(BaseModel):
    ssid: str | None
    bssid: str | None
    signal: int | None
    authentication: str | None
    channel: int | None
    is_connected: bool
    risk_score: int
    findings: list[str]


class LogRequest(BaseModel):
    ssid: str | None
    bssid: str | None
    risk_score: int
    findings: list[str]


class ScanEventOut(BaseModel):
    id: int
    ssid: str | None
    bssid: str | None
    risk_score: int
    findings: str | None
    created_at: str


@app.on_event("startup")
def on_startup() -> None:
    models.create_tables()


@app.get("/api/status", response_model=StatusResponse)
def get_status() -> StatusResponse:
    try:
        wifi = get_current_wifi_info()
        print("WiFi info:", wifi)  # Debug logging
        
        score, findings = assess_risk(wifi)
        print("Risk assessment:", {"score": score, "findings": findings})  # Debug logging
        
        return StatusResponse(
            ssid=wifi.get("ssid"),
            bssid=wifi.get("bssid"),
            signal=wifi.get("signal"),
            authentication=wifi.get("authentication"),
            channel=wifi.get("channel"),
            is_connected=wifi.get("is_connected", False),
            risk_score=score,
            findings=findings,
        )
    except Exception as e:
        print(f"Error in get_status: {str(e)}")  # Debug logging
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/log")
def log_event(payload: LogRequest) -> dict:
    try:
        with session.get_session() as db:
            entry = models.ScanEvent(
                ssid=payload.ssid,
                bssid=payload.bssid,
                risk_score=payload.risk_score,
                findings=", ".join(payload.findings),
            )
            db.add(entry)
            db.commit()
        return {"status": "ok"}
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=str(exc))


@app.get("/api/logs", response_model=list[ScanEventOut])
def list_logs(limit: int = 20) -> list[ScanEventOut]:
    try:
        with session.get_session() as db:
            stmt = select(models.ScanEvent).order_by(desc(models.ScanEvent.created_at)).limit(limit)
            rows = list(db.execute(stmt).scalars())
            results: list[ScanEventOut] = []
            for r in rows:
                created = r.created_at.isoformat() if hasattr(r.created_at, "isoformat") and r.created_at else str(r.created_at)
                results.append(
                    ScanEventOut(
                        id=r.id,
                        ssid=r.ssid,
                        bssid=r.bssid,
                        risk_score=r.risk_score,
                        findings=r.findings,
                        created_at=created,
                    )
                )
            return results
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=str(exc))


@app.get("/api/logs.csv", response_class=PlainTextResponse)
def export_logs_csv(limit: int = 100) -> PlainTextResponse:
    try:
        with session.get_session() as db:
            stmt = select(models.ScanEvent).order_by(desc(models.ScanEvent.created_at)).limit(limit)
            rows = list(db.execute(stmt).scalars())
            lines = ["id,ssid,bssid,risk_score,findings,created_at"]
            def esc(val: str | None) -> str:
                if val is None:
                    return ""
                s = str(val).replace('"', '""')
                if "," in s or "\n" in s or '"' in s:
                    return f'"{s}"'
                return s
            for r in rows:
                created = r.created_at.isoformat() if hasattr(r.created_at, "isoformat") and r.created_at else str(r.created_at)
                lines.append(
                    f"{r.id},{esc(r.ssid)},{esc(r.bssid)},{r.risk_score},{esc(r.findings)},{esc(created)}"
                )
            csv_text = "\n".join(lines) + "\n"
            headers = {"Content-Disposition": "attachment; filename=scan_logs.csv"}
            return PlainTextResponse(content=csv_text, headers=headers, media_type="text/csv; charset=utf-8")
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=str(exc))


@app.get("/")
def root() -> dict:
    return {"message": "Fake Wi-Fi Detector backend is running"}


