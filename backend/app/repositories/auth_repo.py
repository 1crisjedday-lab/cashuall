from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy import select, update
from sqlalchemy.orm import Session, joinedload

from app.models.auth import Business, BusinessMember, RefreshToken, User


class AuthRepository:
    """Acceso a datos de usuarios, negocios y membresías."""

    def __init__(self, db: Session):
        self.db = db

    def get_user_by_email(self, email: str) -> Optional[User]:
        return self.db.scalar(select(User).where(User.email == email.lower().strip()))

    def get_user_by_id(self, user_id: int) -> Optional[User]:
        return self.db.scalar(select(User).where(User.id == user_id))

    def get_primary_membership(self, user_id: int) -> Optional[BusinessMember]:
        return self.db.scalar(
            select(BusinessMember)
            .options(joinedload(BusinessMember.business))
            .where(BusinessMember.user_id == user_id, BusinessMember.is_active.is_(True))
            .order_by(BusinessMember.id.asc())
        )

    def get_membership(self, user_id: int, business_id: int) -> Optional[BusinessMember]:
        return self.db.scalar(
            select(BusinessMember).where(
                BusinessMember.user_id == user_id,
                BusinessMember.business_id == business_id,
            )
        )

    def list_business_members(self, business_id: int) -> List[BusinessMember]:
        return list(
            self.db.scalars(
                select(BusinessMember)
                .options(joinedload(BusinessMember.user))
                .where(BusinessMember.business_id == business_id)
                .order_by(BusinessMember.id.asc())
            )
        )

    def get_business_by_id(self, business_id: int) -> Optional[Business]:
        return self.db.scalar(select(Business).where(Business.id == business_id))

    def get_refresh_token(self, jti: str) -> Optional[RefreshToken]:
        return self.db.scalar(
            select(RefreshToken)
            .where(RefreshToken.jti == jti)
            .with_for_update()
        )

    def revoke_all_refresh_tokens(
        self, user_id: int, when: Optional[datetime] = None
    ) -> None:
        self.db.execute(
            update(RefreshToken)
            .where(
                RefreshToken.user_id == user_id,
                RefreshToken.revoked_at.is_(None),
            )
            .values(revoked_at=when or datetime.now(timezone.utc))
        )

