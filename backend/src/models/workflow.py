"""
Workflow model for Super_DAD
"""

import uuid
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import Column, String, DateTime, UUID, ForeignKey, Text, JSON, Boolean, Index
from sqlalchemy.orm import relationship
from ..core.database import Base


class Workflow(Base):
    """Workflow model representing user project workflows"""
    
    __tablename__ = "workflows"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    project_idea = Column(Text, nullable=False)
    status = Column(String(50), nullable=False, default="pending")
    analysis = Column(JSON, nullable=True)  # ProjectAnalysis JSON
    result = Column(JSON, nullable=True)  # WorkflowResult JSON
    started_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    completed_at = Column(DateTime, nullable=True)
    error_message = Column(Text, nullable=True)
    
    # Relationships
    user = relationship("User", back_populates="workflows")
    agent_executions = relationship("AgentExecution", back_populates="workflow", cascade="all, delete-orphan")
    feedback = relationship("Feedback", back_populates="workflow", cascade="all, delete-orphan", uselist=False)
    
    # Indexes
    __table_args__ = (
        Index("idx_workflows_user_id", "user_id"),
        Index("idx_workflows_status", "status"),
    )
    
    def __repr__(self) -> str:
        return f"<Workflow(id={self.id}, status={self.status}, project_idea={self.project_idea[:50]}...)>"