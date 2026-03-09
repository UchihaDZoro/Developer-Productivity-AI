"""
Unit tests for Research Agent

Tests specific examples and edge cases for the Research Agent implementation.
"""

import pytest
import asyncio
import json
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

# Test data
SAMPLE_TOPIC = "Python web development with FastAPI"
SAMPLE_CONTEXT = {
    "key_technologies": ["python", "fastapi", "postgresql"],
    "project_complexity": "intermediate",
    "target_audience": "developers",
    "specific_aspects": ["authentication", "database integration", "deployment"]
}

MOCK_RESOURCE_DATA = {
    "url": "https://fastapi.tiangolo.com/",
    "title": "FastAPI Documentation",
    "source_type": "documentation",
    "relevance_score": 0.9,
    "credibility_score": 0.95,
    "summary": "Official FastAPI documentation with examples and tutorials",
    "last_updated": datetime(2024, 1, 15, tzinfo=timezone.utc),
    "tags": ["python", "fastapi", "api"]
}


class TestResearchAgent:
    """Test suite for Research Agent"""
    
    @pytest.fixture
    def mock_llm_provider(self):
        """Create a mock LLM provider"""
        mock = AsyncMock()
        mock.chat.return_value = json.dumps({
            "credibility": "authoritative",
            "credibility_score": 0.8,
            "relevance_score": 0.7,
            "recency_score": 0.9,
            "authority_indicators": ["official_docs", "expert_author"],
            "potential_biases": [],
            "overall_confidence": 0.8
        })
        return mock
    
    @pytest.fixture
    def mock_web_search_provider(self):
        """Create a mock web search provider"""
        mock = AsyncMock()
        mock.search.return_value = [{
            "url": "https://fastapi.tiangolo.com/",
            "title": "FastAPI Documentation",
            "snippet": "Official FastAPI documentation with examples and tutorials",
            "source_type": "documentation"
        }]
        mock.fetch_content.return_value = "FastAPI is a modern, fast web framework for Python..."
        return mock
    
    @pytest.fixture
    def mock_redis_client(self):
        """Create a mock Redis client"""
        mock = AsyncMock()
        mock.get.return_value = None
        mock.setex.return_value = True
        mock.close.return_value = None
        return mock
    
    @pytest.fixture
    async def research_agent(self, mock_llm_provider, mock_web_search_provider, mock_redis_client):
        """Create a ResearchAgent instance for testing"""
        from src.agents.research_agent import ResearchAgent
        
        agent = ResearchAgent(
            llm_provider=mock_llm_provider,
            web_search_provider=mock_web_search_provider,
            redis_client=mock_redis_client,
            cache_ttl=60
        )
        
        # Mock the prompt manager
        with patch('src.agents.research_agent.get_prompt_manager') as mock_prompt_manager:
            mock_manager = MagicMock()
            mock_manager.render_prompt.return_value = "Mock prompt"
            mock_prompt_manager.return_value = mock_manager
            
            yield agent
    
    @pytest.mark.asyncio
    async def test_discover_resources_success(self, research_agent):
        """Test successful resource discovery"""
        resources = await research_agent.discover_resources(SAMPLE_TOPIC, SAMPLE_CONTEXT)
        
        assert resources is not None
        assert len(resources) > 0
        
        # Check first resource properties
        resource = resources[0]
        assert resource.url == "https://fastapi.tiangolo.com/"
        assert resource.title == "FastAPI Documentation"
        assert 0.0 <= resource.relevance_score <= 1.0
        assert 0.0 <= resource.credibility_score <= 1.0
    
    @pytest.mark.asyncio
    async def test_discover_resources_empty_topic(self, research_agent):
        """Test resource discovery with empty topic"""
        with pytest.raises(ValueError, match="Topic cannot be empty"):
            await research_agent.discover_resources("", SAMPLE_CONTEXT)
        
        with pytest.raises(ValueError, match="Topic cannot be empty"):
            await research_agent.discover_resources("   ", SAMPLE_CONTEXT)
    
    @pytest.mark.asyncio
    async def test_evaluate_source_success(self, research_agent):
        """Test successful source evaluation"""
        from src.agents.research_agent import Resource, SourceType
        
        resource = Resource(
            url="https://fastapi.tiangolo.com/",
            title="FastAPI Documentation",
            source_type=SourceType.DOCUMENTATION,
            relevance_score=0.5,
            credibility_score=0.5,
            summary="Official documentation",
            tags=["python", "fastapi"]
        )
        
        evaluation = await research_agent.evaluate_source(resource)
        
        assert evaluation is not None
        assert 0.0 <= evaluation.credibility_score <= 1.0
        assert 0.0 <= evaluation.relevance_score <= 1.0
        assert 0.0 <= evaluation.recency_score <= 1.0
        assert 0.0 <= evaluation.overall_confidence <= 1.0
        assert isinstance(evaluation.authority_indicators, list)
        assert isinstance(evaluation.potential_biases, list)
    
    @pytest.mark.asyncio
    async def test_evaluate_source_invalid_resource(self, research_agent):
        """Test source evaluation with invalid resource"""
        from src.agents.research_agent import Resource, SourceType
        
        # Test with None
        with pytest.raises(ValueError, match="Resource cannot be empty"):
            await research_agent.evaluate_source(None)
        
        # Test with empty URL
        resource = Resource(
            url="",
            title="Test",
            source_type=SourceType.DOCUMENTATION,
            relevance_score=0.5,
            credibility_score=0.5,
            summary="Test",
            tags=[]
        )
        
        with pytest.raises(ValueError, match="Resource cannot be empty"):
            await research_agent.evaluate_source(resource)
    
    @pytest.mark.asyncio
    async def test_summarize_findings_success(self, research_agent):
        """Test successful findings summarization"""
        from src.agents.research_agent import Resource, SourceType
        
        # Create test resources
        resources = [
            Resource(
                url=f"https://example.com/resource/{i}",
                title=f"Resource {i}",
                source_type=SourceType.DOCUMENTATION,
                relevance_score=0.7 + (i * 0.05),
                credibility_score=0.8 + (i * 0.03),
                summary=f"Summary for resource {i}",
                tags=["python", "testing"]
            )
            for i in range(5)
        ]
        
        summary = await research_agent.summarize_findings(resources)
        
        assert summary is not None
        assert summary.topic  # Should extract a topic
        assert summary.total_resources == 5
        assert 0.0 <= summary.average_relevance <= 1.0
        assert 0.0 <= summary.average_credibility <= 1.0
        assert isinstance(summary.key_findings, list)
        assert isinstance(summary.recommendations, list)
        assert isinstance(summary.conflicting_information, list)
        assert isinstance(summary.resources_by_type, dict)
        assert len(summary.top_resources) <= 5
    
    @pytest.mark.asyncio
    async def test_summarize_findings_empty_resources(self, research_agent):
        """Test summarization with empty resources list"""
        with pytest.raises(ValueError, match="Resources list cannot be empty"):
            await research_agent.summarize_findings([])
    
    @pytest.mark.asyncio
    async def test_identify_conflicts_success(self, research_agent):
        """Test successful conflict identification"""
        from src.agents.research_agent import Resource, SourceType
        
        # Create test resources
        resources = [
            Resource(
                url=f"https://example.com/resource/{i}",
                title=f"Resource {i}",
                source_type=SourceType.DOCUMENTATION,
                relevance_score=0.7,
                credibility_score=0.8 if i % 2 == 0 else 0.3,  # Varying credibility
                summary=f"Summary for resource {i}",
                tags=["python"]
            )
            for i in range(4)
        ]
        
        conflicts = await research_agent.identify_conflicts(resources)
        
        assert isinstance(conflicts, list)
        # Note: Mock LLM might not find conflicts, so we just check it returns a list
    
    @pytest.mark.asyncio
    async def test_identify_conflicts_empty_resources(self, research_agent):
        """Test conflict identification with empty resources list"""
        with pytest.raises(ValueError, match="Resources list cannot be empty"):
            await research_agent.identify_conflicts([])
    
    @pytest.mark.asyncio
    async def test_resource_deduplication(self, research_agent):
        """Test resource deduplication logic"""
        from src.agents.research_agent import Resource, SourceType
        
        # Create duplicate resources
        resources = [
            Resource(
                url="https://example.com/same",
                title="Resource A",
                source_type=SourceType.DOCUMENTATION,
                relevance_score=0.7,
                credibility_score=0.8,
                summary="First instance",
                tags=["python"]
            ),
            Resource(
                url="https://example.com/same",  # Same URL
                title="Resource B",
                source_type=SourceType.TUTORIAL,
                relevance_score=0.6,
                credibility_score=0.7,
                summary="Second instance - should be deduplicated",
                tags=["python"]
            ),
            Resource(
                url="https://example.com/unique",
                title="Resource C",
                source_type=SourceType.DOCUMENTATION,
                relevance_score=0.8,
                credibility_score=0.9,
                summary="Unique resource",
                tags=["python"]
            )
        ]
        
        deduplicated = research_agent._deduplicate_resources(resources)
        
        assert len(deduplicated) == 2  # Should have 2 unique URLs
        urls = [r.url for r in deduplicated]
        assert len(urls) == len(set(urls))  # No duplicate URLs
    
    @pytest.mark.asyncio
    async def test_generate_search_queries(self, research_agent):
        """Test search query generation"""
        queries = research_agent._generate_search_queries(SAMPLE_TOPIC, SAMPLE_CONTEXT)
        
        assert isinstance(queries, list)
        assert len(queries) > 0
        
        # Check that queries contain the topic
        for query in queries:
            assert SAMPLE_TOPIC.lower() in query.lower() or any(
                tech.lower() in query.lower() for tech in SAMPLE_CONTEXT["key_technologies"]
            )
        
        # Check context-specific queries
        assert any("beginner" in q.lower() or "intermediate" in q.lower() or "advanced" in q.lower() 
                  for q in queries)
    
    def test_resource_validation(self):
        """Test Resource data model validation"""
        from src.agents.research_agent import Resource, SourceType
        
        # Test valid resource
        resource = Resource(
            url="https://example.com",
            title="Test Resource",
            source_type=SourceType.DOCUMENTATION,
            relevance_score=0.7,
            credibility_score=0.8,
            summary="Test summary",
            tags=["test"]
        )
        
        assert resource.url == "https://example.com"
        assert resource.relevance_score == 0.7
        assert resource.credibility_score == 0.8
        
        # Test invalid scores
        with pytest.raises(ValueError, match="Relevance score must be between 0 and 1"):
            Resource(
                url="https://example.com",
                title="Test",
                source_type=SourceType.DOCUMENTATION,
                relevance_score=1.5,  # Invalid
                credibility_score=0.8,
                summary="Test",
                tags=[]
            )
        
        with pytest.raises(ValueError, match="Credibility score must be between 0 and 1"):
            Resource(
                url="https://example.com",
                title="Test",
                source_type=SourceType.DOCUMENTATION,
                relevance_score=0.7,
                credibility_score=-0.1,  # Invalid
                summary="Test",
                tags=[]
            )
    
    def test_source_evaluation_validation(self):
        """Test SourceEvaluation data model validation"""
        from src.agents.research_agent import SourceEvaluation, SourceCredibility
        
        # Test valid evaluation
        evaluation = SourceEvaluation(
            credibility=SourceCredibility.AUTHORITATIVE,
            credibility_score=0.8,
            relevance_score=0.7,
            recency_score=0.9,
            authority_indicators=["official_docs"],
            potential_biases=[],
            overall_confidence=0.8
        )
        
        assert evaluation.credibility == SourceCredibility.AUTHORITATIVE
        assert evaluation.credibility_score == 0.8
        
        # Test invalid scores
        with pytest.raises(ValueError, match="Credibility score must be between 0 and 1"):
            SourceEvaluation(
                credibility=SourceCredibility.AUTHORITATIVE,
                credibility_score=1.5,  # Invalid
                relevance_score=0.7,
                recency_score=0.9,
                authority_indicators=[],
                potential_biases=[],
                overall_confidence=0.8
            )
    
    @pytest.mark.asyncio
    async def test_caching_behavior(self, research_agent, mock_redis_client):
        """Test that caching works correctly"""
        from src.agents.research_agent import Resource, SourceType
        
        # Mock Redis to return cached data
        cached_resources = [
            {
                "url": "https://cached.example.com",
                "title": "Cached Resource",
                "source_type": "documentation",
                "relevance_score": 0.8,
                "credibility_score": 0.9,
                "summary": "Cached summary",
                "last_updated": None,
                "tags": ["cached"],
                "content_hash": None
            }
        ]
        
        mock_redis_client.get.return_value = json.dumps(cached_resources)
        
        # This should return cached resources
        resources = await research_agent.discover_resources("cached topic", {})
        
        # Verify Redis was called
        mock_redis_client.get.assert_called_once()
        
        # Verify we got the cached resource
        assert len(resources) == 1
        assert resources[0].url == "https://cached.example.com"
    
    @pytest.mark.asyncio
    async def test_create_research_agent_factory(self, mock_llm_provider):
        """Test the factory function for creating research agents"""
        from src.agents.research_agent import create_research_agent
        
        # Mock the get_default_provider to return our mock
        with patch('src.agents.research_agent.get_default_provider') as mock_get_default:
            mock_get_default.return_value = mock_llm_provider
            
            agent = await create_research_agent()
            
            assert agent is not None
            assert agent.llm_provider == mock_llm_provider


if __name__ == "__main__":
    # Run tests
    pytest.main([__file__, "-v"])