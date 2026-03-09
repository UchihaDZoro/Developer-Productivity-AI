"""
Simple test to verify ResearchAgent implementation
"""

import sys
import os
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch, AsyncMock
import json

# Mock the imports
sys.path.insert(0, 'src')

# Mock the necessary modules before importing
import unittest.mock as mock

# Create mocks for all dependencies
with mock.patch.dict('sys.modules', {
    'redis': mock.MagicMock(),
    'redis.asyncio': mock.MagicMock(),
    'src.config': mock.MagicMock(),
    'src.core.llm': mock.MagicMock(),
    'src.core.prompts': mock.MagicMock(),
}):
    # Now import the module
    from agents.research_agent import (
        ResearchAgent, 
        Resource, 
        SourceType, 
        SourceEvaluation,
        ResearchSummary,
        Conflict,
        MockWebSearchProvider
    )

async def test_basic():
    """Test basic ResearchAgent functionality"""
    print("Testing ResearchAgent basic functionality...")
    
    # Create mock LLM provider
    mock_llm = AsyncMock()
    mock_llm.chat.return_value = json.dumps({
        "credibility": "authoritative",
        "credibility_score": 0.8,
        "relevance_score": 0.7,
        "recency_score": 0.9,
        "authority_indicators": ["official_docs"],
        "potential_biases": [],
        "overall_confidence": 0.8
    })
    
    # Create mock web search provider
    mock_web_search = AsyncMock()
    mock_web_search.search.return_value = [{
        "url": "https://example.com",
        "title": "Test Resource",
        "snippet": "Test snippet",
        "source_type": "documentation"
    }]
    mock_web_search.fetch_content.return_value = "Test content"
    
    # Create agent
    agent = ResearchAgent(
        llm_provider=mock_llm,
        web_search_provider=mock_web_search,
        redis_client=None
    )
    
    print("✓ ResearchAgent created successfully")
    
    # Test data models
    print("\nTesting data models...")
    
    # Test Resource
    resource = Resource(
        url="https://example.com",
        title="Test Resource",
        source_type=SourceType.DOCUMENTATION,
        relevance_score=0.8,
        credibility_score=0.9,
        summary="Test summary",
        tags=["test", "example"]
    )
    print(f"✓ Created Resource: {resource.title}")
    
    # Test SourceEvaluation
    evaluation = SourceEvaluation(
        credibility="authoritative",
        credibility_score=0.8,
        relevance_score=0.7,
        recency_score=0.9,
        authority_indicators=["official_docs"],
        potential_biases=[],
        overall_confidence=0.8
    )
    print(f"✓ Created SourceEvaluation")
    
    print("\n✅ All basic tests passed!")

if __name__ == "__main__":
    asyncio.run(test_basic())