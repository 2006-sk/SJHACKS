from __future__ import annotations

import hashlib
import os
from pathlib import Path
from datetime import datetime
from urllib.parse import urlparse

import httpx
from dotenv import load_dotenv
from fastapi import Body, Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy.orm import Session

from .dmca import router as dmca_router
from .database import Base, engine, get_db
from .models import Certificate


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
    risk_level: str


class ScanResponse(BaseModel):
    certificate_id: str
    matches: list[ScanMatch]
    total: int
    warning: str | None = None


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
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(dmca_router)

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

        owner_email_domain = ""
        if "@" in (cert.owner_email or ""):
            owner_email_domain = cert.owner_email.split("@", 1)[1].lower().strip()

        matches: list[ScanMatch] = []
        for r in image_results:
            if not isinstance(r, dict):
                continue
            link = str(r.get("link") or "")
            domain = _domain_from_url(link)

            contains_owner_domain = bool(owner_email_domain) and (owner_email_domain in domain)
            if contains_owner_domain:
                risk = "low"
            elif domain.endswith(".com"):
                risk = "high"
            else:
                risk = "medium"

            matches.append(
                ScanMatch(
                    title=r.get("title"),
                    link=r.get("link"),
                    source=r.get("source"),
                    thumbnail=r.get("thumbnail"),
                    risk_level=risk,
                )
            )

        return ScanResponse(
            certificate_id=payload.certificate_id,
            matches=matches,
            total=len(matches),
            warning=None,
        )

    return app


app = create_app()

