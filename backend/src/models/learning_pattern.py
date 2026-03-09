"""
LearningPattern model for Super_DAD
"""

import uuid
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import Column, String, DateTime, UUID, JSON, Integer, Index, Text
from sqlalchemy.orm import relationship
from ..core.database import Base


class LearningPattern(Base):
    """LearningPattern model representing successful patterns learned from agent interactions"""
    
    __tablename__ = "learning_patterns"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    pattern_type = Column(String(100), nullable=False, index=True)  # e.g., "code_generation", "concept_explanation"
    context = Column(JSON, nullable=False)  # Context in which pattern was successful
    successful_approach = Column(Text, nullable=False)  # Description of successful approach
    success_count = Column(Integer, default=1, nullable=False)
    last_used = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    
    # Indexes
    __table_args__ = (
        Index("idx_learning_patterns_pattern_type", "pattern_type"),
    )
    
    def __repr__(self) -> str:
        return f"<LearningPattern(id={self.id}, pattern_type={self.pattern_type}, success_count={self.success_count})>"