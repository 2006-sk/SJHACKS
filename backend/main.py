from __future__ import annotations

import hashlib
import os
import smtplib
from email.message import EmailMessage
from io import BytesIO
from pathlib import Path
from datetime import datetime
from urllib.parse import urlparse

import httpx
from dotenv import load_dotenv
from fastapi import Body, Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy.orm import Session

from .database import Base, engine, get_db
from .models import Certificate, DmcaNotice


def _require_env(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise RuntimeError(
            f"{name} is not set. Create `backend/.env` (or export it) and set {name}=... "
            f"(see `backend/.env.example`)."
        )
    return value


class CertificateResponse(BaseModel):
    id: int
    certificate_id: str
    filename: str
    file_hash: str
    file_size: int
    imgbb_url: str
    created_at: datetime
    owner_name: str
    owner_email: str
    block_number: str


class ScanRequest(BaseModel):
    certificate_id: str


class ScanMatch(BaseModel):
    title: str | None = None
    link: str | None = None
    source: str | None = None
    thumbnail: str | None = None


class ScanResponse(BaseModel):
    certificate_id: str
    matches: list[ScanMatch]
    total: int
    warning: str | None = None


class ReportRequest(BaseModel):
    certificate_id: str
    infringing_url: str


class ReportResponse(BaseModel):
    status: str
    sent_to: str
    certificate_id: int


_PLATFORM_ABUSE_CONTACTS: dict[str, str] = {
    "pinterest.com": "copyright@pinterest.com",
    "instagram.com": "https://help.instagram.com/contact/552695131608132",
    "facebook.com": "https://www.facebook.com/help/contact/634636770043106",
    "tumblr.com": "https://www.tumblr.com/abuse/dmca",
    "wordpress.com": "https://automattic.com/dmca-notice/",
    "squarespace.com": "https://support.squarespace.com/hc/en-us/articles/206538887",
    "wix.com": "https://support.wix.com/en/article/submitting-a-dmca-takedown-notice",
    "blogspot.com": "https://support.google.com/blogger/troubleshooter/2393401",
    "reddit.com": "copyright@reddit.com",
    "twitter.com": "copyright@twitter.com",
    "x.com": "copyright@x.com",
    "tiktok.com": "https://www.tiktok.com/legal/report/Copyright",
    "behance.net": "https://helpx.adobe.com/behance/kb/report-copyright-infringement.html",
    "deviantart.com": "https://www.deviantart.com/contact-us",
    "artstation.com": "https://help.artstation.com/hc/en-us/articles/360000303113",
}


def _normalize_domain(url: str) -> str:
    host = (urlparse(str(url)).hostname or "").lower().strip()
    if host.startswith("www."):
        host = host[4:]
    return host


def _domain_from_url(url: str) -> str:
    host = (urlparse(url).hostname or "").lower().strip()
    if host.startswith("www."):
        host = host[4:]
    return host


def create_app() -> FastAPI:
    # Load `backend/.env` regardless of current working directory.
    backend_dir = Path(__file__).resolve().parent
    load_dotenv(dotenv_path=backend_dir / ".env")

    # Validate required keys early with a clear error.
    serpapi_key = _require_env("SERPAPI_KEY")
    imgbb_key = _require_env("IMGBB_KEY")

    app = FastAPI(title="BackendSJhacks API")

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.on_event("startup")
    def _create_tables() -> None:
        Base.metadata.create_all(bind=engine)

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/upload", response_model=CertificateResponse)
    async def upload(
        file: UploadFile = File(...),
        owner_name: str = Form(...),
        owner_email: str = Form(...),
        db: Session = Depends(get_db),
    ) -> CertificateResponse:
        file_bytes = await file.read()
        if not file_bytes:
            raise HTTPException(status_code=400, detail="Empty file")

        file_hash = hashlib.sha256(file_bytes).hexdigest()
        file_size = len(file_bytes)

        url = f"https://api.imgbb.com/1/upload?key={imgbb_key}"
        try:
            upload_filename = (file.filename or "upload").strip() or "upload"
            upload_content_type = (file.content_type or "application/octet-stream").strip()
            async with httpx.AsyncClient(timeout=60) as client:
                resp = await client.post(
                    url,
                    files={"image": (upload_filename, file_bytes, upload_content_type)},
                )
            resp.raise_for_status()
            payload = resp.json()
            imgbb_url = (((payload or {}).get("data") or {}).get("url"))  # type: ignore[assignment]
            if not imgbb_url:
                raise HTTPException(status_code=502, detail="ImgBB response missing data.url")
        except httpx.HTTPError as e:
            raise HTTPException(status_code=502, detail="ImgBB upload failed") from e

        cert = Certificate(
            owner_name=owner_name.strip(),
            owner_email=owner_email.strip(),
            filename=(file.filename or "upload").strip(),
            file_hash=file_hash,
            file_size=file_size,
            imgbb_url=str(imgbb_url),
        )
        db.add(cert)
        db.commit()
        db.refresh(cert)

        return CertificateResponse(
            id=cert.id,
            certificate_id=cert.certificate_id,
            filename=cert.filename,
            file_hash=cert.file_hash,
            file_size=cert.file_size,
            imgbb_url=cert.imgbb_url,
            created_at=cert.created_at,
            owner_name=cert.owner_name,
            owner_email=cert.owner_email,
            block_number=cert.block_number,
        )

    @app.get("/certificate/{certificate_id}", response_model=CertificateResponse)
    def get_certificate(certificate_id: str, db: Session = Depends(get_db)) -> CertificateResponse:
        cert = db.query(Certificate).filter(Certificate.certificate_id == certificate_id).first()
        if cert is None:
            raise HTTPException(status_code=404, detail="Certificate not found")

        return CertificateResponse(
            id=cert.id,
            certificate_id=cert.certificate_id,
            filename=cert.filename,
            file_hash=cert.file_hash,
            file_size=cert.file_size,
            imgbb_url=cert.imgbb_url,
            created_at=cert.created_at,
            owner_name=cert.owner_name,
            owner_email=cert.owner_email,
            block_number=cert.block_number,
        )

    @app.post("/scan", response_model=ScanResponse)
    async def scan(payload: ScanRequest = Body(...), db: Session = Depends(get_db)) -> ScanResponse:
        cert = db.query(Certificate).filter(Certificate.certificate_id == payload.certificate_id).first()
        if cert is None:
            raise HTTPException(status_code=404, detail="Certificate not found")

        imgbb_url = cert.imgbb_url

        try:
            async with httpx.AsyncClient(timeout=60) as client:
                resp = await client.get(
                    "https://serpapi.com/search.json",
                    params={
                        "engine": "google_reverse_image",
                        "image_url": imgbb_url,
                        "api_key": serpapi_key,
                    },
                )
            resp.raise_for_status()
            data = resp.json()
        except Exception as e:
            raise HTTPException(status_code=502, detail=f"SerpApi request failed: {e}") from e

        image_results = (data or {}).get("image_results")
        if not isinstance(image_results, list) or len(image_results) == 0:
            return ScanResponse(
                certificate_id=payload.certificate_id,
                matches=[],
                total=0,
                warning="No image_results returned by SerpApi.",
            )

        matches: list[ScanMatch] = []
        for r in image_results:
            if not isinstance(r, dict):
                continue

            matches.append(
                ScanMatch(
                    title=r.get("title"),
                    link=r.get("link"),
                    source=r.get("source"),
                    thumbnail=r.get("thumbnail"),
                )
            )

        return ScanResponse(
            certificate_id=payload.certificate_id,
            matches=matches,
            total=len(matches),
            warning=None,
        )

    DMCA_TEMPLATE = """To Whom It May Concern,

I am writing to notify you of copyright infringement on your platform.

ORIGINAL WORK:
Filename: {filename}
Created: {created_at}
Certificate ID: {cert_id}
SHA-256 Fingerprint: {file_hash}

INFRINGING URL:
{infringing_url}

I have a good faith belief that use of this material is unauthorized by the copyright owner, its agent, or the law. Under penalty of perjury, I am the owner of the copyright allegedly infringed.

Please remove or disable access to the infringing material immediately.

Sincerely,
{owner_name}
{owner_email}
"""

    def _build_pdf(dmca_text: str, cert_id: int) -> bytes:
        from reportlab.lib.pagesizes import LETTER
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

        buf = BytesIO()
        doc = SimpleDocTemplate(buf, pagesize=LETTER, title="DMCA Takedown Notice")
        styles = getSampleStyleSheet()
        story = [
            Paragraph("DMCA Takedown Notice", styles["Title"]),
            Paragraph(f"Certificate ID: {cert_id}", styles["Normal"]),
            Spacer(1, 12),
        ]
        # Preserve line breaks
        story.append(Paragraph(dmca_text.replace("\n", "<br/>"), styles["Normal"]))
        doc.build(story)
        return buf.getvalue()

    def _send_email(
        *,
        host: str,
        port: int,
        user: str,
        password: str,
        recipient: str,
        subject: str,
        body: str,
        attachment_name: str,
        attachment_bytes: bytes,
    ) -> None:
        msg = EmailMessage()
        msg["From"] = user
        msg["To"] = recipient
        msg["Subject"] = subject
        msg.set_content(body)
        msg.add_attachment(
            attachment_bytes,
            maintype="application",
            subtype="pdf",
            filename=attachment_name,
        )

        if port == 465:
            with smtplib.SMTP_SSL(host, port) as smtp:
                smtp.login(user, password)
                smtp.send_message(msg)
            return

        with smtplib.SMTP(host, port) as smtp:
            smtp.ehlo()
            smtp.starttls()
            smtp.ehlo()
            smtp.login(user, password)
            smtp.send_message(msg)

    @app.post("/report", response_model=ReportResponse)
    def report(payload: ReportRequest, db: Session = Depends(get_db)) -> ReportResponse:
        cert = db.query(Certificate).filter(Certificate.certificate_id == payload.certificate_id).first()
        if cert is None:
            raise HTTPException(status_code=404, detail="Certificate not found")

        domain = _normalize_domain(payload.infringing_url)
        abuse_contact = _PLATFORM_ABUSE_CONTACTS.get(domain) or (f"abuse@{domain}" if domain else "")

        dmca_text = DMCA_TEMPLATE.format(
            filename=cert.filename,
            created_at=cert.created_at,
            cert_id=cert.id,
            file_hash=cert.file_hash,
            infringing_url=payload.infringing_url,
            owner_name=cert.owner_name,
            owner_email=cert.owner_email,
        )

        pdf_bytes = _build_pdf(dmca_text, cert.id)

        smtp_host = os.getenv("SMTP_HOST", "").strip()
        smtp_port_raw = os.getenv("SMTP_PORT", "").strip()
        smtp_user = os.getenv("SMTP_USER", "").strip()
        smtp_pass = os.getenv("SMTP_PASS", "").strip()
        recipient = os.getenv("REPORT_RECIPIENT", "shresthkumarkarnani@gmail.com").strip()

        try:
            smtp_port = int(smtp_port_raw or "0")
        except ValueError:
            smtp_port = 0

        if not smtp_host or not smtp_port or not smtp_user or not smtp_pass or not recipient:
            raise HTTPException(status_code=502, detail="Email failed: SMTP credentials not configured")

        try:
            _send_email(
                host=smtp_host,
                port=smtp_port,
                user=smtp_user,
                password=smtp_pass,
                recipient=recipient,
                subject=f"DMCA Takedown Notice - {cert.filename}",
                body=dmca_text,
                attachment_name=f"DMCA_Notice_{cert.id}.pdf",
                attachment_bytes=pdf_bytes,
            )
        except Exception as e:
            raise HTTPException(status_code=502, detail=f"Email failed: {e}") from e

        try:
            notice = DmcaNotice(
                certificate_id=payload.certificate_id,
                infringing_url=payload.infringing_url,
                abuse_contact=abuse_contact,
                dmca_text=dmca_text,
            )
            db.add(notice)
            db.commit()
        except Exception:
            db.rollback()
            # Email may already be sent; still respond sent

        return ReportResponse(status="sent", sent_to=recipient, certificate_id=cert.id)

    return app


app = create_app()

