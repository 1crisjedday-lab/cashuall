from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models.intelligence import ChatMessage, Conversation, Notification, Prediction


class IntelligenceRepository:
    """Repositorio para alertas, predicciones y conversaciones del asistente."""

    def __init__(self, db: Session):
        self.db = db

    def list_notifications(
        self, business_id: int, unread_only: bool = False, limit: int = 100
    ) -> List[Notification]:
        stmt = select(Notification).where(Notification.business_id == business_id)
        if unread_only:
            stmt = stmt.where(Notification.is_read.is_(False))
        stmt = stmt.order_by(Notification.created_at.desc(), Notification.id.desc()).limit(limit)
        return list(self.db.scalars(stmt))

    def get_notification_by_dedup(
        self, business_id: int, dedup_key: str
    ) -> Optional[Notification]:
        return self.db.scalar(
            select(Notification).where(
                Notification.business_id == business_id,
                Notification.dedup_key == dedup_key,
            )
        )

    def get_latest_predictions(self, business_id: int) -> List[Prediction]:
        return list(
            self.db.scalars(
                select(Prediction)
                .where(Prediction.business_id == business_id)
                .order_by(Prediction.generated_at.desc(), Prediction.id.desc())
            )
        )

    def list_conversations(self, business_id: int, user_id: int) -> List[Conversation]:
        return list(
            self.db.scalars(
                select(Conversation)
                .where(
                    Conversation.business_id == business_id,
                    Conversation.user_id == user_id,
                )
                .order_by(Conversation.updated_at.desc(), Conversation.id.desc())
            )
        )

    def get_conversation(
        self, business_id: int, user_id: int, conversation_id: int
    ) -> Optional[Conversation]:
        return self.db.scalar(
            select(Conversation)
            .options(joinedload(Conversation.messages))
            .where(
                Conversation.id == conversation_id,
                Conversation.business_id == business_id,
                Conversation.user_id == user_id,
            )
        )

    def list_messages(self, business_id: int, conversation_id: int) -> List[ChatMessage]:
        return list(
            self.db.scalars(
                select(ChatMessage)
                .where(
                    ChatMessage.business_id == business_id,
                    ChatMessage.conversation_id == conversation_id,
                )
                .order_by(ChatMessage.created_at.asc(), ChatMessage.id.asc())
            )
        )

