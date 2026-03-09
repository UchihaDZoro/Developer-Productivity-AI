"""
Simple test to verify ResearchAgent implementation without external dependencies
"""

import sys
import os
sys.path.insert(0, 'src')

# Mock Redis before importing research_agent
import unittest.mock as mock

# Create mock for redis
redis_mock = mock.MagicMock()
redis_mock.asyncio = mock.MagicMock()
redis_mock.asyncio.Redis = mock.MagicMock()
redis_mock.asyncio.from_url = mock.MagicMock(return_value=mock.AsyncMock())

# Mock other dependencies
sys.modules['redis'] = redis_mock
sys.modules['redis.asyncio'] = redis_mock.asyncio

# Mock the config module
config_mock = mock.MagicMock()
config_mock.settings = mock.MagicMock()
config_mock.settings.REDIS_URL = None
config_mock.settings.REDIS_POOL_SIZE = 10
sys.modules['src.config'] = config_mock

# Mock the prompts module
prompts_mock = mock.MagicMock()
prompts_mock.get_prompt_manager = mock.MagicMock(return_value=mock.MagicMock())
prompts_mock.AgentType = mock.MagicMock()
sys.modules['src.core.prompts'] = prompts_mock

# Mock the llm module
llm_mock = mock.MagicMock()
llm_mock.LLMProvider = mock.MagicMock()
llm_mock.Message = mock.MagicMock()
llm_mock.MessageRole = mock.MagicMock()
llm_mock.get_default_provider = mock.AsyncMock(return_value=mock.MagicMock())
sys.modules['src.core.llm'] = llm_mock

# Now import the research_agent
from agents.research_agent import (
    ResearchAgent,
    Resource,
    SourceType,
    SourceEvaluation,
    ResearchSummary,
    Conflict,
    MockWebSearchProvider,
    SourceCredibility
)


async def test_basic_functionality():
    """Test basic ResearchAgent functionality"""
    print("Testing ResearchAgent basic functionality...")
    
    # Create a mock LLM provider
    class MockLLMProvider:
        async def chat(self, messages, **kwargs):
            return '{"credibility": "authoritative", "credibility_score": 0.8, "relevance_score": 0.7, "recency_score": 0.9, "authority_indicators": ["official_docs"], "potential_biases": [], "overall_confidence": 0.8}'
    
    # Create research agent
    mock_llm = MockLLMProvider()
    mock_web_search = MockWebSearchProvider()
    
    async with ResearchAgent(
        llm_provider=mock_llm,
        web_search_provider=mock_web_search,
        redis_client=None
    ) as agent:
        # Test 1: Discover resources
        print("\n1. Testing resource discovery...")
        resources = await agent.discover_resources(
            "Python web development",
            {"key_technologies": ["python", "fastapi"]}
        )
        
        print(f"   Discovered {len(resources)} resources")
        assert len(resources) > 0, "Should discover at least one resource"
        
        # Test 2: Evaluate a source
        print("\n2. Testing source evaluation...")
        if resources:
            evaluation = await agent.evaluate_source(resources[0])
            print(f"   Evaluation: credibility={evaluation.credibility}, score={evaluation.credibility_score}")
            assert evaluation.credibility_score >= 0.0 and evaluation.credibility_score <= 1.0
        
        # Test 3: Summarize findings
        print("\n3. Testing findings summarization...")
        summary = await agent.summarize_findings(resources)
        print(f"   Summary: {summary.total_resources} resources, {len(summary.key_findings)} key findings")
        assert summary.total_resources == len(resources)
        
        # Test 4: Check data models
        print("\n4. Testing data models...")
        
        # Test Resource model
        resource = Resource(
            url="https://example.com",
            title="Test Resource",
            source_type=SourceType.DOCUMENTATION,
            relevance_score=0.8,
            credibility_score=0.9,
            summary="Test summary",
            tags=["test"]
        )
        print(f"   Resource created: {resource.title}")
        
        # Test SourceEvaluation model
        evaluation = SourceEvaluation(
            credibility=SourceCredibility.AUTHORITATIVE,
            credibility_score=0.8,
            relevance_score=0.7,
            recency_score=0.9,
            authority_indicators=["official_docs"],
            potential_biases=[],
            overall_confidence=0.8
        )
        print(f"   Evaluation created: {evaluation.credibility}")
        
        # Test ResearchSummary model
        summary = ResearchSummary(
            topic="Test Topic",
            total_resources=3,
            resources_by_type={SourceType.DOCUMENTATION: 2, SourceType.TUTORIAL: 1},
            average_relevance=0.8,
            average_credibility=0.85,
            key_findings=["Finding 1", "Finding 2"],
            conflicting_information=["Conflict 1"],
            recommendations=["Recommendation 1"],
            top_resources=[resource]
        )
        print(f"   Summary created: {summary.topic}")
        
        # Test Conflict model
        conflict = Conflict(
            topic="Testing Approach",
            conflicting_sources=[resource, resource],
            source_a_claim="Use TDD",
            source_b_claim="Use BDD",
            suggested_resolution="Choose based on project needs",
            confidence=0.7
        )
        print(f"   Conflict created: {conflict.topic}")
        
        print("\n✅ All basic tests passed!")


async def test_deduplication():
    """Test resource deduplication"""
    print("\nTesting resource deduplication...")
    
    from agents.research_agent import Resource, SourceType
    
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
    
    # Create agent instance to access deduplication method
    agent = ResearchAgent(llm_provider=None, web_search_provider=None, redis_client=None)
    
    deduplicated = agent._deduplicate_resources(resources)
    
    print(f"   Original: {len(resources)} resources")
    print(f"   Deduplicated: {len(deduplicated)} resources")
    
    urls = [r.url for r in deduplicated]
    assert len(urls) == len(set(urls)), "Should have no duplicate URLs"
    assert len(deduplicated) == 2, "Should have 2 unique resources"
    
    print("✅ Deduplication test passed!")


async def test_search_query_generation():
    """Test search query generation"""
    print("\nTesting search query generation...")
    
    agent = ResearchAgent(llm_provider=None, web_search_provider=None, redis_client=None)
    
    topic = "Python web development"
    context = {
        "key_technologies": ["python", "fastapi"],
        "project_complexity": "intermediate",
        "target_audience": "developers"
    }
    
    queries = agent._generate_search_queries(topic, context)
    
    print(f"   Generated {len(queries)} queries for: {topic}")
    for i, query in enumerate(queries[:3]):  # Show first 3
        print(f"   {i+1}. {query}")
    
    assert len(queries) > 0, "Should generate at least one query"
    assert any("python" in q.lower() for q in queries), "Should include 'python' in queries"
    
    print("✅ Search query generation test passed!")


async def main():
    """Run all tests"""
    print("=" * 60)
    print("Research Agent Implementation Test")
    print("=" * 60)
    
    try:
        await test_basic_functionality()
        await test_deduplication()
        await test_search_query_generation()
        
        print("\n" + "=" * 60)
        print("✅ All tests completed successfully!")
        print("=" * 60)
        
    except Exception as e:
        print(f"\n❌ Test failed with error: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    return 0


if __name__ == "__main__":
    import asyncio
    exit_code = asyncio.run(main())
    exit(exit_code)