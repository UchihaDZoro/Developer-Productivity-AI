"""
Feedback model for Super_DAD
"""

import uuid
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import Column, String, DateTime, UUID, ForeignKey, Text, Integer, CheckConstraint, Index
from sqlalchemy.orm import relationship
from ..core.database import Base


class Feedback(Base):
    """Feedback model representing user feedback on workflows"""
    
    __tablename__ = "feedback"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    workflow_id = Column(UUID(as_uuid=True), ForeignKey("workflows.id"), nullable=False, index=True)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    quality_rating = Column(Integer, nullable=True)  # 1-5
    usefulness_rating = Column(Integer, nullable=True)  # 1-5
    comments = Column(Text, nullable=True)
    submitted_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    
    # Relationships
    workflow = relationship("Workflow", back_populates="feedback")
    user = relationship("User", back_populates="feedback")
    
    # Constraints
    __table_args__ = (
        CheckConstraint("quality_rating >= 1 AND quality_rating <= 5", name="check_quality_rating_range"),
        CheckConstraint("usefulness_rating >= 1 AND usefulness_rating <= 5", name="check_usefulness_rating_range"),
        Index("idx_feedback_workflow_id", "workflow_id"),
        Index("idx_feedback_user_id", "user_id"),
    )
    
    def __repr__(self) -> str:
        return f"<Feedback(id={self.id}, workflow_id={self.workflow_id}, quality={self.quality_rating}, usefulness={self.usefulness_rating})>"