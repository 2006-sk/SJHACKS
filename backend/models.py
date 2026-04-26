from __future__ import annotations

import random
import uuid
from datetime import datetime

from sqlalchemy import DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from .database import Base


class DmcaNotice(Base):
    __tablename__ = "dmca_notices"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    certificate_id: Mapped[str] = mapped_column(String(16), index=True, nullable=False)
    infringing_url: Mapped[str] = mapped_column(Text, nullable=False)
    abuse_contact: Mapped[str] = mapped_column(Text, nullable=False)
    dmca_text: Mapped[str] = mapped_column(Text, nullable=False)
    mailto_link: Mapped[str] = mapped_column(Text, nullable=False, default="")


class Certificate(Base):
    __tablename__ = "certificates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    certificate_id: Mapped[str] = mapped_column(
        String(16),
        unique=True,
        index=True,
        nullable=False,
        default=lambda: f"CS-{uuid.uuid4().hex[:8]}",
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    owner_name: Mapped[str] = mapped_column(String(255), nullable=False)
    owner_email: Mapped[str] = mapped_column(String(255), nullable=False)

    filename: Mapped[str] = mapped_column(String(512), nullable=False)
    file_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)  # sha256 hexdigest
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)
    imgbb_url: Mapped[str] = mapped_column(Text, nullable=False)
    block_number: Mapped[str] = mapped_column(
        String,
        nullable=False,
        default=lambda: str(random.randint(4_000_000, 5_000_000)),
    )
