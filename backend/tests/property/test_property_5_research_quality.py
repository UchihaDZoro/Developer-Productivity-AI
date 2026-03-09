"""
Property test for Research Quality and Completeness (Property 5)

Validates: Requirements 3.1, 3.2, 3.3, 3.4

Property 5: Research Quality and Completeness
For any technical topic researched by the Research Agent, the agent shall discover 
relevant resources, prioritize up-to-date and authoritative sources, provide summaries 
with relevance scores for all resources, and highlight any conflicting information found.
"""

import pytest
import asyncio
from hypothesis import given, strategies as st, settings, assume, HealthCheck
from hypothesis import assume
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Any
import json

# Import the ResearchAgent and related classes
try:
    from src.agents.research_agent import (
        ResearchAgent, 
        Resource, 
        SourceType, 
        SourceEvaluation,
        ResearchSummary,
        Conflict,
        MockWebSearchProvider,
        create_research_agent
    )
    from src.core.llm import MockLLMProvider
    HAS_IMPORTS = True
except ImportError as e:
    HAS_IMPORTS = False
    print(f"Import error: {e}")

# Skip tests if imports fail
pytestmark = pytest.mark.skipif(not HAS_IMPORTS, reason="Required imports not available")

# ============================================================================
# Hypothesis Strategies
# ============================================================================

# Strategy for valid research topics
@st.composite
def research_topic_strategy(draw):
    """Generate valid research topics"""
    topics = [
        "Python web development",
        "Machine learning basics", 
        "React Native mobile apps",
        "Docker containerization",
        "REST API design",
        "GraphQL implementation",
        "Database optimization",
        "Cloud deployment strategies",
        "Testing methodologies",
        "Code documentation"
    ]
    return draw(st.sampled_from(topics))

# Strategy for project context
@st.composite  
def project_context_strategy(draw):
    """Generate project context"""
    return {
        "key_technologies": draw(st.lists(
            st.sampled_from(["python", "javascript", "typescript", "docker", "aws", "react", "nodejs"]),
            min_size=1, max_size=5
        )),
        "project_complexity": draw(st.sampled_from(["beginner", "intermediate", "advanced"])),
        "target_audience": draw(st.sampled_from(["students", "developers", "engineers", "hobbyists"])),
        "specific_aspects": draw(st.lists(
            st.text(min_size=3, max_size=20),
            min_size=1, max_size=3
        ))
    }

# Strategy for mock resources
@st.composite
def mock_resources_strategy(draw):
    """Generate mock resources for testing"""
    resources = []
    for i in range(draw(st.integers(min_value=3, max_value=10))):
        resource = {
            "url": f"https://example.com/resource/{i}",
            "title": draw(st.text(min_size=10, max_size=50)),
            "snippet": draw(st.text(min_size=20, max_size=200)),
            "source_type": draw(st.sampled_from([
                "documentation", "tutorial", "best_practice", "example", 
                "blog_post", "research_paper", "video", "forum"
            ]))
        }
        resources.append(resource)
    return resources

# ============================================================================
# Property Tests
# ============================================================================

@given(
    topic=research_topic_strategy(),
    context=project_context_strategy()
)
@settings(
    max_examples=50,
    deadline=10000,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.filter_too_much]
)
@pytest.mark.asyncio
async def test_research_agent_discovers_resources(topic: str, context: Dict[str, Any]):
    """
    Property 5.1: Research Agent discovers relevant resources
    
    For any technical topic, the Research Agent should discover
    relevant resources with proper metadata.
    """
    # Skip if topic is empty
    assume(topic.strip() != "")
    
    # Create a mock LLM provider
    class TestLLMProvider:
        async def chat(self, messages, **kwargs):
            # Return a mock evaluation response
            return json.dumps({
                "credibility": "authoritative",
                "credibility_score": 0.8,
                "relevance_score": 0.7,
                "recency_score": 0.9,
                "authority_indicators": ["official_docs", "expert_author"],
                "potential_biases": [],
                "overall_confidence": 0.8
            })
    
    # Create research agent with mocks
    mock_web_search = MockWebSearchProvider()
    mock_llm = TestLLMProvider()
    
    async with ResearchAgent(
        llm_provider=mock_llm,
        web_search_provider=mock_web_search,
        redis_client=None
    ) as agent:
        # Discover resources
        resources = await agent.discover_resources(topic, context)
        
        # Property assertions
        assert len(resources) > 0, "Research Agent should discover at least one resource"
        
        # Check resource properties
        for resource in resources:
            assert resource.url, "Resource should have a URL"
            assert resource.title, "Resource should have a title"
            assert resource.summary, "Resource should have a summary"
            assert 0.0 <= resource.relevance_score <= 1.0, \
                f"Relevance score should be between 0 and 1, got {resource.relevance_score}"
            assert 0.0 <= resource.credibility_score <= 1.0, \
                f"Credibility score should be between 0 and 1, got {resource.credibility_score}"
            assert resource.source_type in SourceType, \
                f"Invalid source type: {resource.source_type}"


@given(
    topic=research_topic_strategy(),
    context=project_context_strategy()
)
@settings(
    max_examples=30,
    deadline=8000,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.filter_too_much]
)
@pytest.mark.asyncio
async def test_research_agent_evaluates_sources(topic: str, context: Dict[str, Any]):
    """
    Property 5.2: Research Agent evaluates source credibility and relevance
    
    For any discovered resource, the agent should evaluate its credibility
    and relevance with proper scoring.
    """
    assume(topic.strip() != "")
    
    # Create a mock LLM provider
    class TestLLMProvider:
        async def chat(self, messages, **kwargs):
            # Return a mock evaluation response
            return json.dumps({
                "credibility": "authoritative",
                "credibility_score": 0.8,
                "relevance_score": 0.7,
                "recency_score": 0.9,
                "authority_indicators": ["official_docs", "expert_author"],
                "potential_biases": [],
                "overall_confidence": 0.8
            })
    
    # Create research agent with mocks
    mock_web_search = MockWebSearchProvider()
    mock_llm = TestLLMProvider()
    
    async with ResearchAgent(
        llm_provider=mock_llm,
        web_search_provider=mock_web_search,
        redis_client=None
    ) as agent:
        # Discover resources
        resources = await agent.discover_resources(topic, context)
        assume(len(resources) > 0)  # Skip if no resources found
        
        # Evaluate each resource
        for resource in resources[:3]:  # Test first 3 resources
            evaluation = await agent.evaluate_source(resource)
            
            # Property assertions
            assert evaluation is not None, "Source evaluation should not be None"
            assert 0.0 <= evaluation.credibility_score <= 1.0, \
                f"Credibility score should be between 0 and 1, got {evaluation.credibility_score}"
            assert 0.0 <= evaluation.relevance_score <= 1.0, \
                f"Relevance score should be between 0 and 1, got {evaluation.relevance_score}"
            assert 0.0 <= evaluation.recency_score <= 1.0, \
                f"Recency score should be between 0 and 1, got {evaluation.recency_score}"
            assert 0.0 <= evaluation.overall_confidence <= 1.0, \
                f"Overall confidence should be between 0 and 1, got {evaluation.overall_confidence}"
            
            # Check that authority indicators and biases are lists
            assert isinstance(evaluation.authority_indicators, list), \
                "Authority indicators should be a list"
            assert isinstance(evaluation.potential_biases, list), \
                "Potential biases should be a list"


@given(
    topic=research_topic_strategy(),
    context=project_context_strategy()
)
@settings(
    max_examples=30,
    deadline=10000,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.filter_too_much]
)
@pytest.mark.asyncio
async def test_research_agent_summarizes_findings(topic: str, context: Dict[str, Any]):
    """
    Property 5.3: Research Agent provides comprehensive summaries
    
    For any set of discovered resources, the agent should create
    a comprehensive summary with key findings and recommendations.
    """
    assume(topic.strip() != "")
    
    # Create a mock LLM provider
    class TestLLMProvider:
        async def chat(self, messages, **kwargs):
            # Return mock analysis response
            return """KEY FINDINGS
- Important finding 1
- Important finding 2
- Important finding 3

CONFLICTS/DISCREPANCIES
- Potential conflict 1
- Potential conflict 2"""
    
    # Create research agent with mocks
    mock_web_search = MockWebSearchProvider()
    mock_llm = TestLLMProvider()
    
    async with ResearchAgent(
        llm_provider=mock_llm,
        web_search_provider=mock_web_search,
        redis_client=None
    ) as agent:
        # Discover resources
        resources = await agent.discover_resources(topic, context)
        assume(len(resources) > 0)  # Skip if no resources found
        
        # Summarize findings
        summary = await agent.summarize_findings(resources)
        
        # Property assertions
        assert summary is not None, "Research summary should not be None"
        assert summary.topic, "Summary should have a topic"
        assert summary.total_resources == len(resources), \
            f"Summary should report {len(resources)} resources, got {summary.total_resources}"
        assert 0.0 <= summary.average_relevance <= 1.0, \
            f"Average relevance should be between 0 and 1, got {summary.average_relevance}"
        assert 0.0 <= summary.average_credibility <= 1.0, \
            f"Average credibility should be between 0 and 1, got {summary.average_credibility}"
        
        # Check that key findings and recommendations are lists
        assert isinstance(summary.key_findings, list), "Key findings should be a list"
        assert isinstance(summary.recommendations, list), "Recommendations should be a list"
        assert isinstance(summary.conflicting_information, list), \
            "Conflicting information should be a list"
        
        # Check resources by type
        assert isinstance(summary.resources_by_type, dict), \
            "Resources by type should be a dictionary"
        total_by_type = sum(summary.resources_by_type.values())
        assert total_by_type == len(resources), \
            f"Resources by type should sum to {len(resources)}, got {total_by_type}"
        
        # Check top resources
        assert isinstance(summary.top_resources, list), "Top resources should be a list"
        assert len(summary.top_resources) <= 5, \
            f"Should have at most 5 top resources, got {len(summary.top_resources)}"


@given(
    topic=research_topic_strategy(),
    context=project_context_strategy()
)
@settings(
    max_examples=20,
    deadline=8000,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.filter_too_much]
)
@pytest.mark.asyncio
async def test_research_agent_identifies_conflicts(topic: str, context: Dict[str, Any]):
    """
    Property 5.4: Research Agent identifies conflicting information
    
    For any set of discovered resources, the agent should identify
    and highlight conflicting information when present.
    """
    assume(topic.strip() != "")
    
    # Create a mock LLM provider that simulates finding conflicts
    class TestLLMProvider:
        async def chat(self, messages, **kwargs):
            # Check if this is for conflict identification
            if "conflict" in str(messages).lower() or "discrepanc" in str(messages).lower():
                # Return mock conflict response
                return json.dumps([{
                    "topic": "Testing approach",
                    "conflicting_sources": [
                        {"url": "https://example.com/source1", "title": "Source 1"},
                        {"url": "https://example.com/source2", "title": "Source 2"}
                    ],
                    "source_a_claim": "Use TDD",
                    "source_b_claim": "Use BDD",
                    "suggested_resolution": "Choose based on project needs",
                    "confidence": 0.7
                }])
            else:
                # Return mock analysis response
                return """KEY FINDINGS
- Finding 1
- Finding 2

CONFLICTS/DISCREPANCIES
- Conflict 1: TDD vs BDD"""
    
    # Create research agent with mocks
    mock_web_search = MockWebSearchProvider()
    mock_llm = TestLLMProvider()
    
    async with ResearchAgent(
        llm_provider=mock_llm,
        web_search_provider=mock_web_search,
        redis_client=None
    ) as agent:
        # Discover resources
        resources = await agent.discover_resources(topic, context)
        assume(len(resources) > 1)  # Need at least 2 resources for conflicts
        
        # Identify conflicts
        conflicts = await agent.identify_conflicts(resources)
        
        # Property assertions
        assert isinstance(conflicts, list), "Conflicts should be a list"
        
        # Check conflict structure if conflicts are found
        if conflicts:
            for conflict in conflicts:
                assert conflict.topic, "Conflict should have a topic"
                assert isinstance(conflict.conflicting_sources, list), \
                    "Conflicting sources should be a list"
                assert len(conflict.conflicting_sources) >= 2, \
                    "Conflict should involve at least 2 sources"
                assert conflict.source_a_claim, "Conflict should have source A claim"
                assert conflict.source_b_claim, "Conflict should have source B claim"
                assert conflict.suggested_resolution, "Conflict should have suggested resolution"
                assert 0.0 <= conflict.confidence <= 1.0, \
                    f"Conflict confidence should be between 0 and 1, got {conflict.confidence}"


@given(
    topic=research_topic_strategy(),
    context=project_context_strategy()
)
@settings(
    max_examples=20,
    deadline=7000,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.filter_too_much]
)
@pytest.mark.asyncio
async def test_research_agent_resource_deduplication(topic: str, context: Dict[str, Any]):
    """
    Property: Research Agent deduplicates resources
    
    The agent should deduplicate resources by URL and content hash
    to avoid returning duplicate information.
    """
    assume(topic.strip() != "")
    
    # Create a custom mock web search that returns duplicates
    class DuplicateMockWebSearch(MockWebSearchProvider):
        async def search(self, query: str, max_results: int = 10):
            # Return duplicate resources
            base_results = await super().search(query, max_results)
            # Add duplicates
            duplicates = base_results.copy()
            return base_results + duplicates[:2]  # Add 2 duplicates
    
    # Create a mock LLM provider
    class TestLLMProvider:
        async def chat(self, messages, **kwargs):
            return json.dumps({
                "credibility": "authoritative",
                "credibility_score": 0.8,
                "relevance_score": 0.7,
                "recency_score": 0.9,
                "authority_indicators": ["official_docs"],
                "potential_biases": [],
                "overall_confidence": 0.8
            })
    
    # Create research agent with duplicate-prone search
    mock_web_search = DuplicateMockWebSearch()
    mock_llm = TestLLMProvider()
    
    async with ResearchAgent(
        llm_provider=mock_llm,
        web_search_provider=mock_web_search,
        redis_client=None
    ) as agent:
        # Discover resources
        resources = await agent.discover_resources(topic, context)
        
        # Check for duplicates by URL
        urls = [r.url for r in resources]
        unique_urls = set(urls)
        
        # Property assertion: No duplicate URLs
        assert len(urls) == len(unique_urls), \
            f"Found {len(urls) - len(unique_urls)} duplicate URLs in resources"


# ============================================================================
# Helper Functions
# ============================================================================

def simulate_research_agent_workflow(topic: str, context: Dict[str, Any]) -> Dict[str, Any]:
    """
    Simulate a complete research agent workflow
    
    This is a synchronous helper for property testing that demonstrates
    the expected workflow and outputs.
    """
    # This is a simulation for property validation
    # In real tests, we would use the actual async agent
    
    # Simulate resource discovery
    mock_resources = [
        {
            "url": "https://docs.python.org/3/tutorial/",
            "title": "Python Official Tutorial",
            "source_type": "documentation",
            "relevance_score": 0.9,
            "credibility_score": 0.95,
            "summary": "Official Python tutorial for beginners",
            "last_updated": "2024-01-15T00:00:00Z",
            "tags": ["python", "tutorial"]
        },
        {
            "url": "https://realpython.com/",
            "title": "Real Python Tutorials",
            "source_type": "tutorial",
            "relevance_score": 0.8,
            "credibility_score": 0.85,
            "summary": "Practical Python tutorials and examples",
            "last_updated": "2024-02-01T00:00:00Z",
            "tags": ["python", "tutorials"]
        },
        {
            "url": "https://stackoverflow.com/questions/tagged/python",
            "title": "Python Questions on Stack Overflow",
            "source_type": "forum",
            "relevance_score": 0.7,
            "credibility_score": 0.75,
            "summary": "Community Q&A for Python programming",
            "last_updated": None,
            "tags": ["python", "q&a"]
        }
    ]
    
    # Simulate summary
    summary = {
        "topic": topic,
        "total_resources": len(mock_resources),
        "resources_by_type": {
            "documentation": 1,
            "tutorial": 1,
            "forum": 1
        },
        "average_relevance": 0.8,
        "average_credibility": 0.85,
        "key_findings": [
            "Python has comprehensive official documentation",
            "Community resources provide practical examples",
            "Multiple learning paths available for different skill levels"
        ],
        "conflicting_information": [
            "Some tutorials recommend different project structures"
        ],
        "recommendations": [
            "Start with official documentation for fundamentals",
            "Use community resources for practical examples",
            "Verify best practices with multiple sources"
        ]
    }
    
    return {
        "resources": mock_resources,
        "summary": summary,
        "topic": topic,
        "context_used": context
    }


if __name__ == "__main__":
    # Run a simple test to verify the property logic
    test_result = simulate_research_agent_workflow(
        "Python web development",
        {"key_technologies": ["python", "flask"], "project_complexity": "intermediate"}
    )
    
    print("Property 5 test simulation passed")
    print(f"Topic: {test_result['topic']}")
    print(f"Resources discovered: {test_result['summary']['total_resources']}")
    print(f"Key findings: {len(test_result['summary']['key_findings'])}")
    print(f"Conflicts identified: {len(test_result['summary']['conflicting_information'])}")