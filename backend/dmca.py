from __future__ import annotations

from datetime import datetime
from typing import Any
from urllib.parse import quote, urlparse

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, HttpUrl
from sqlalchemy.orm import Session

from .database import Base, engine, get_db
from .models import Certificate, DmcaNotice


router = APIRouter(prefix="/dmca", tags=["dmca"])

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

_DMCA_TEMPLATE = """To Whom It May Concern,

I am writing to notify you of copyright infringement on your platform.

ORIGINAL WORK:
Filename: {filename}
Created: {created_at}
Certificate ID: {certificate_id}
SHA-256 Fingerprint: {file_hash}

INFRINGING URL:
{infringing_url}

I have a good faith belief that use of this material is unauthorized by the copyright owner, its agent, or the law. Under penalty of perjury, I am the owner of the copyright allegedly infringed.

Please remove or disable access to the infringing material immediately.

Sincerely,
{owner_name}
{owner_email}
"""


def _get_cert_field(cert: Any, name: str, default: str = "") -> str:
    if cert is None:
        return default
    if isinstance(cert, dict):
        val = cert.get(name, default)
    else:
        val = getattr(cert, name, default)
    if val is None:
        return default
    if isinstance(val, datetime):
        return val.isoformat()
    return str(val)


def _normalize_domain(infringing_url: str) -> str:
    parsed = urlparse(str(infringing_url))
    host = (parsed.hostname or "").lower().strip()
    if host.startswith("www."):
        host = host[4:]
    return host


def _is_email(s: str) -> bool:
    s = (s or "").strip()
    return ("@" in s) and (not s.lower().startswith("http"))


def generate_dmca(cert: Any, infringing_url: str) -> tuple[str, str, str]:
    """
    Takes a certificate object and an infringing URL and returns:
    - dmca_text: filled DMCA notice
    - abuse_contact: email or form URL
    - mailto_link: properly url-encoded mailto string (empty if abuse_contact is not an email)
    """
    domain = _normalize_domain(infringing_url)
    abuse_contact = _PLATFORM_ABUSE_CONTACTS.get(domain) or (f"abuse@{domain}" if domain else "")

    dmca_text = _DMCA_TEMPLATE.format(
        filename=_get_cert_field(cert, "filename", ""),
        created_at=_get_cert_field(cert, "created_at", ""),
        certificate_id=_get_cert_field(cert, "certificate_id", ""),
        file_hash=_get_cert_field(cert, "file_hash", ""),
        infringing_url=str(infringing_url),
        owner_name=_get_cert_field(cert, "owner_name", ""),
        owner_email=_get_cert_field(cert, "owner_email", ""),
    )

    if not _is_email(abuse_contact):
        return dmca_text, abuse_contact, ""

    subject = f"DMCA Takedown Notice ({domain})" if domain else "DMCA Takedown Notice"
    mailto_link = f"mailto:{abuse_contact}?subject={quote(subject)}&body={quote(dmca_text)}"
    return dmca_text, abuse_contact, mailto_link


class DmcaCreateRequest(BaseModel):
    certificate_id: str
    infringing_url: HttpUrl
    # note: certificate contains owner_name/owner_email/filename/file_hash/created_at


class DmcaCreateResponse(BaseModel):
    dmca_text: str
    abuse_contact: str
    mailto_link: str


@router.on_event("startup")
def _create_tables() -> None:
    Base.metadata.create_all(bind=engine)


@router.post("", response_model=DmcaCreateResponse)
def create_notice(payload: DmcaCreateRequest, db: Session = Depends(get_db)) -> DmcaCreateResponse:
    try:
        cert = db.query(Certificate).filter(Certificate.certificate_id == payload.certificate_id).first()
        if cert is None:
            raise HTTPException(status_code=404, detail="Certificate not found")

        dmca_text, abuse_contact, mailto_link = generate_dmca(cert, str(payload.infringing_url))

        notice = DmcaNotice(
            certificate_id=cert.certificate_id,
            infringing_url=str(payload.infringing_url),
            abuse_contact=abuse_contact,
            dmca_text=dmca_text,
            mailto_link=mailto_link,
        )
        db.add(notice)
        db.commit()
        db.refresh(notice)
        return DmcaCreateResponse(dmca_text=dmca_text, abuse_contact=abuse_contact, mailto_link=mailto_link)
    except HTTPException:
        db.rollback()
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail="Failed to create DMCA notice") from e

