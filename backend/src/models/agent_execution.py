"""
AgentExecution model for Super_DAD
"""

import uuid
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import Column, String, DateTime, UUID, ForeignKey, JSON, Boolean, Index
from sqlalchemy.orm import relationship
from ..core.database import Base


class AgentExecution(Base):
    """AgentExecution model representing individual agent executions within workflows"""
    
    __tablename__ = "agent_executions"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    workflow_id = Column(UUID(as_uuid=True), ForeignKey("workflows.id"), nullable=False, index=True)
    agent_type = Column(String(50), nullable=False)  # research, learning, code, documentation
    input_data = Column(JSON, nullable=True)
    output_data = Column(JSON, nullable=True)
    started_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    completed_at = Column(DateTime, nullable=True)
    success = Column(Boolean, default=True, nullable=False)
    error_message = Column(String, nullable=True)
    
    # Relationships
    workflow = relationship("Workflow", back_populates="agent_executions")
    
    # Indexes
    __table_args__ = (
        Index("idx_agent_executions_workflow_id", "workflow_id"),
    )
    
    def __repr__(self) -> str:
        return f"<AgentExecution(id={self.id}, agent_type={self.agent_type}, success={self.success})>"