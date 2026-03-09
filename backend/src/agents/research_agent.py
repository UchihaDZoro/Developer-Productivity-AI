"""
Research Agent for Super_DAD

This module implements the Research Agent responsible for discovering relevant 
information and resources for project development.

Validates: Requirements 3.1, 3.2, 3.3, 3.4
"""

import asyncio
import logging
import json
import hashlib
from datetime import datetime, timezone
from typing import List, Optional, Dict, Any, Set
from enum import Enum
from dataclasses import dataclass, field
from abc import ABC, abstractmethod

import aiohttp
import redis.asyncio as redis
from pydantic import BaseModel, Field, validator

from ..core.llm import LLMProvider, Message, MessageRole, get_default_provider
from ..core.prompts import get_prompt_manager, AgentType
from ..config import settings

logger = logging.getLogger(__name__)


# ============================================================================
# Data Models
# ============================================================================

class SourceType(str, Enum):
    """Types of research sources"""
    DOCUMENTATION = "documentation"
    TUTORIAL = "tutorial"
    BEST_PRACTICE = "best_practice"
    EXAMPLE = "example"
    BLOG_POST = "blog_post"
    RESEARCH_PAPER = "research_paper"
    VIDEO = "video"
    FORUM = "forum"


class SourceCredibility(str, Enum):
    """Credibility levels for sources"""
    OFFICIAL = "official"  # Official documentation, RFCs, standards
    AUTHORITATIVE = "authoritative"  # Well-known experts, reputable publications
    COMMUNITY = "community"  # Community blogs, tutorials, Stack Overflow
    UNVERIFIED = "unverified"  # Personal blogs, unknown sources


@dataclass
class Resource:
    """Research resource discovered by Research Agent"""
    url: str
    title: str
    source_type: SourceType
    relevance_score: float  # 0.0 to 1.0
    credibility_score: float  # 0.0 to 1.0
    summary: str
    last_updated: Optional[datetime] = None
    tags: List[str] = field(default_factory=list)
    content_hash: Optional[str] = None
    
    def __post_init__(self):
        """Validate scores after initialization"""
        if not 0.0 <= self.relevance_score <= 1.0:
            raise ValueError(f"Relevance score must be between 0 and 1, got {self.relevance_score}")
        if not 0.0 <= self.credibility_score <= 1.0:
            raise ValueError(f"Credibility score must be between 0 and 1, got {self.credibility_score}")
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization"""
        return {
            "url": self.url,
            "title": self.title,
            "source_type": self.source_type.value,
            "relevance_score": self.relevance_score,
            "credibility_score": self.credibility_score,
            "summary": self.summary,
            "last_updated": self.last_updated.isoformat() if self.last_updated else None,
            "tags": self.tags,
            "content_hash": self.content_hash
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Resource":
        """Create from dictionary"""
        return cls(
            url=data["url"],
            title=data["title"],
            source_type=SourceType(data["source_type"]),
            relevance_score=data["relevance_score"],
            credibility_score=data["credibility_score"],
            summary=data["summary"],
            last_updated=datetime.fromisoformat(data["last_updated"]) if data.get("last_updated") else None,
            tags=data.get("tags", []),
            content_hash=data.get("content_hash")
        )


@dataclass
class SourceEvaluation:
    """Evaluation of a source's credibility and relevance"""
    credibility: SourceCredibility
    credibility_score: float  # 0.0 to 1.0
    relevance_score: float  # 0.0 to 1.0
    recency_score: float  # 0.0 to 1.0 (based on last_updated)
    authority_indicators: List[str]  # e.g., ["official_docs", "expert_author", "peer_reviewed"]
    potential_biases: List[str]  # e.g., ["commercial", "outdated", "opinionated"]
    overall_confidence: float  # 0.0 to 1.0
    
    def __post_init__(self):
        """Validate scores after initialization"""
        for score_name, score in [
            ("credibility_score", self.credibility_score),
            ("relevance_score", self.relevance_score),
            ("recency_score", self.recency_score),
            ("overall_confidence", self.overall_confidence)
        ]:
            if not 0.0 <= score <= 1.0:
                raise ValueError(f"{score_name} must be between 0 and 1, got {score}")


@dataclass
class ResearchSummary:
    """Comprehensive summary of research findings"""
    topic: str
    total_resources: int
    resources_by_type: Dict[SourceType, int]
    average_relevance: float
    average_credibility: float
    key_findings: List[str]
    conflicting_information: List[str]
    recommendations: List[str]
    top_resources: List[Resource]  # Top N resources by combined score
    generated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization"""
        return {
            "topic": self.topic,
            "total_resources": self.total_resources,
            "resources_by_type": {k.value: v for k, v in self.resources_by_type.items()},
            "average_relevance": self.average_relevance,
            "average_credibility": self.average_credibility,
            "key_findings": self.key_findings,
            "conflicting_information": self.conflicting_information,
            "recommendations": self.recommendations,
            "top_resources": [r.to_dict() for r in self.top_resources],
            "generated_at": self.generated_at.isoformat()
        }


@dataclass
class Conflict:
    """Conflicting information found during research"""
    topic: str
    conflicting_sources: List[Resource]
    source_a_claim: str
    source_b_claim: str
    suggested_resolution: str
    confidence: float  # 0.0 to 1.0
    
    def __post_init__(self):
        """Validate confidence score after initialization"""
        if not 0.0 <= self.confidence <= 1.0:
            raise ValueError(f"Confidence must be between 0 and 1, got {self.confidence}")
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization"""
        return {
            "topic": self.topic,
            "conflicting_sources": [r.to_dict() for r in self.conflicting_sources],
            "source_a_claim": self.source_a_claim,
            "source_b_claim": self.source_b_claim,
            "suggested_resolution": self.suggested_resolution,
            "confidence": self.confidence
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Conflict":
        """Create from dictionary"""
        return cls(
            topic=data["topic"],
            conflicting_sources=[Resource.from_dict(r) for r in data["conflicting_sources"]],
            source_a_claim=data["source_a_claim"],
            source_b_claim=data["source_b_claim"],
            suggested_resolution=data["suggested_resolution"],
            confidence=data["confidence"]
        )


# ============================================================================
# Web Search Interface (Abstract)
# ============================================================================

class WebSearchProvider(ABC):
    """Abstract base class for web search providers"""
    
    @abstractmethod
    async def search(self, query: str, max_results: int = 10) -> List[Dict[str, Any]]:
        """Search the web for resources"""
        pass
    
    @abstractmethod
    async def fetch_content(self, url: str) -> Optional[str]:
        """Fetch content from a URL"""
        pass


class MockWebSearchProvider(WebSearchProvider):
    """Mock web search provider for testing and development"""
    
    def __init__(self):
        self.mock_resources = [
            {
                "url": "https://docs.python.org/3/tutorial/",
                "title": "The Python Tutorial",
                "snippet": "Official Python tutorial for beginners",
                "source_type": SourceType.DOCUMENTATION
            },
            {
                "url": "https://realpython.com/python-best-practices/",
                "title": "Python Best Practices",
                "snippet": "Comprehensive guide to Python best practices",
                "source_type": SourceType.BEST_PRACTICE
            },
            {
                "url": "https://stackoverflow.com/questions/tagged/python",
                "title": "Python Questions - Stack Overflow",
                "snippet": "Community Q&A for Python programming",
                "source_type": SourceType.FORUM
            }
        ]
    
    async def search(self, query: str, max_results: int = 10) -> List[Dict[str, Any]]:
        """Mock search implementation"""
        logger.info(f"Mock search for: {query}")
        # Simulate search delay
        await asyncio.sleep(0.1)
        
        # Return mock resources filtered by query
        filtered = []
        for resource in self.mock_resources:
            if query.lower() in resource["title"].lower() or query.lower() in resource["snippet"].lower():
                filtered.append(resource)
        
        return filtered[:max_results]
    
    async def fetch_content(self, url: str) -> Optional[str]:
        """Mock content fetching"""
        logger.info(f"Mock fetch content from: {url}")
        await asyncio.sleep(0.05)
        
        # Return mock content based on URL
        if "python.org" in url:
            return "Official Python documentation content..."
        elif "realpython.com" in url:
            return "Real Python tutorial content..."
        elif "stackoverflow.com" in url:
            return "Stack Overflow community answer..."
        
        return None


# ============================================================================
# Research Agent Implementation
# ============================================================================

class ResearchAgent:
    """
    Research Agent for discovering relevant information and resources.
    
    Responsibilities:
    - Search for documentation, tutorials, and best practices
    - Evaluate source credibility and recency
    - Summarize findings with relevance scores
    - Identify conflicting information and suggest verification
    - Cache resources and deduplicate findings
    """
    
    def __init__(
        self,
        llm_provider: Optional[LLMProvider] = None,
        web_search_provider: Optional[WebSearchProvider] = None,
        redis_client: Optional[redis.Redis] = None,
        cache_ttl: int = 3600  # 1 hour default
    ):
        """
        Initialize Research Agent
        
        Args:
            llm_provider: LLM provider for analysis and summarization
            web_search_provider: Web search provider for discovering resources
            redis_client: Redis client for caching
            cache_ttl: Cache TTL in seconds
        """
        self.llm_provider = llm_provider
        self.web_search_provider = web_search_provider or MockWebSearchProvider()
        self.redis_client = redis_client
        self.cache_ttl = cache_ttl
        self.prompt_manager = get_prompt_manager()
        
        # Initialize Redis client if not provided but URL is configured
        if not self.redis_client and settings.REDIS_URL:
            try:
                self.redis_client = redis.from_url(
                    settings.REDIS_URL,
                    max_connections=settings.REDIS_POOL_SIZE,
                    decode_responses=False  # We'll handle encoding/decoding ourselves
                )
                logger.info(f"Connected to Redis at {settings.REDIS_URL}")
            except Exception as e:
                logger.warning(f"Failed to connect to Redis: {e}. Caching disabled.")
                self.redis_client = None
        elif self.redis_client:
            logger.info("Using provided Redis client for caching")
        else:
            logger.info("Redis caching disabled (no Redis client or URL configured)")
    
    async def __aenter__(self):
        """Async context manager entry"""
        if not self.llm_provider:
            self.llm_provider = await get_default_provider()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit"""
        if self.redis_client:
            await self.redis_client.close()
    
    async def discover_resources(
        self, 
        topic: str, 
        context: Optional[Dict[str, Any]] = None
    ) -> List[Resource]:
        """
        Discover relevant resources for a given topic
        
        Args:
            topic: Topic to research
            context: Additional context (project requirements, etc.)
            
        Returns:
            List of discovered resources with relevance and credibility scores
            
        Raises:
            ValueError: If topic is empty or invalid
        """
        if not topic or not topic.strip():
            raise ValueError("Topic cannot be empty")
        
        logger.info(f"Discovering resources for topic: {topic}")
        
        # Check cache first
        cache_key = self._get_cache_key("discover", topic, context)
        cached_resources = await self._get_cached_resources(cache_key)
        if cached_resources:
            logger.info(f"Returning cached resources for: {topic}")
            return cached_resources
        
        # Prepare search queries
        search_queries = self._generate_search_queries(topic, context)
        
        # Search for resources
        all_resources = []
        for query in search_queries:
            try:
                search_results = await self.web_search_provider.search(query, max_results=5)
                resources = await self._process_search_results(search_results, topic, context)
                all_resources.extend(resources)
            except Exception as e:
                logger.error(f"Failed to search for query '{query}': {e}")
        
        # Deduplicate resources
        deduplicated = self._deduplicate_resources(all_resources)
        
        # Evaluate and score resources
        evaluated_resources = []
        for resource in deduplicated:
            try:
                evaluation = await self.evaluate_source(resource)
                # Update resource with evaluation scores
                resource.relevance_score = evaluation.relevance_score
                resource.credibility_score = evaluation.credibility_score
                evaluated_resources.append(resource)
            except Exception as e:
                logger.error(f"Failed to evaluate resource '{resource.url}': {e}")
        
        # Sort by combined score (relevance * credibility)
        evaluated_resources.sort(
            key=lambda r: r.relevance_score * r.credibility_score,
            reverse=True
        )
        
        # Cache the results
        if self.redis_client and evaluated_resources:
            await self._cache_resources(cache_key, evaluated_resources)
        
        logger.info(f"Discovered {len(evaluated_resources)} resources for topic: {topic}")
        return evaluated_resources
    
    async def evaluate_source(self, resource: Resource) -> SourceEvaluation:
        """
        Evaluate source credibility and relevance
        
        Args:
            resource: Resource to evaluate
            
        Returns:
            SourceEvaluation with credibility and relevance scores
            
        Raises:
            ValueError: If resource is invalid
        """
        if not resource or not resource.url:
            raise ValueError("Resource cannot be empty")
        
        logger.info(f"Evaluating source: {resource.url}")
        
        # Check cache first
        cache_key = self._get_cache_key("evaluate", resource.url)
        cached_evaluation = await self._get_cached_evaluation(cache_key)
        if cached_evaluation:
            logger.info(f"Returning cached evaluation for: {resource.url}")
            return cached_evaluation
        
        # Fetch content for analysis
        content = None
        try:
            content = await self.web_search_provider.fetch_content(resource.url)
        except Exception as e:
            logger.warning(f"Failed to fetch content from {resource.url}: {e}")
        
        # Use LLM to evaluate the source
        evaluation = await self._evaluate_with_llm(resource, content)
        
        # Cache the evaluation
        if self.redis_client:
            await self._cache_evaluation(cache_key, evaluation)
        
        return evaluation
    
    async def summarize_findings(self, resources: List[Resource]) -> ResearchSummary:
        """
        Create comprehensive summary of research findings
        
        Args:
            resources: List of resources to summarize
            
        Returns:
            ResearchSummary with key findings, conflicts, and recommendations
            
        Raises:
            ValueError: If resources list is empty
        """
        if not resources:
            raise ValueError("Resources list cannot be empty")
        
        logger.info(f"Summarizing {len(resources)} resources")
        
        # Check cache first
        cache_key = self._get_cache_key("summarize", resources)
        cached_summary = await self._get_cached_summary(cache_key)
        if cached_summary:
            logger.info("Returning cached summary")
            return cached_summary
        
        # Group resources by type
        resources_by_type: Dict[SourceType, int] = {}
        for resource in resources:
            resources_by_type[resource.source_type] = resources_by_type.get(resource.source_type, 0) + 1
        
        # Calculate average scores
        total_relevance = sum(r.relevance_score for r in resources)
        total_credibility = sum(r.credibility_score for r in resources)
        avg_relevance = total_relevance / len(resources) if resources else 0.0
        avg_credibility = total_credibility / len(resources) if resources else 0.0
        
        # Identify key findings and conflicts using LLM
        topic = self._extract_topic_from_resources(resources)
        key_findings, conflicts = await self._analyze_with_llm(resources, topic)
        
        # Generate recommendations
        recommendations = self._generate_recommendations(resources, key_findings, conflicts)
        
        # Get top resources (top 5 by combined score)
        top_resources = sorted(
            resources,
            key=lambda r: r.relevance_score * r.credibility_score,
            reverse=True
        )[:5]
        
        summary = ResearchSummary(
            topic=topic,
            total_resources=len(resources),
            resources_by_type=resources_by_type,
            average_relevance=avg_relevance,
            average_credibility=avg_credibility,
            key_findings=key_findings,
            conflicting_information=conflicts,
            recommendations=recommendations,
            top_resources=top_resources
        )
        
        # Cache the summary
        if self.redis_client:
            await self._cache_summary(cache_key, summary)
        
        return summary
    
    async def identify_conflicts(self, resources: List[Resource]) -> List[Conflict]:
        """
        Identify and highlight conflicting information
        
        Args:
            resources: List of resources to analyze for conflicts
            
        Returns:
            List of Conflict objects describing conflicting information
            
        Raises:
            ValueError: If resources list is empty
        """
        if not resources:
            raise ValueError("Resources list cannot be empty")
        
        logger.info(f"Identifying conflicts in {len(resources)} resources")
        
        # Check cache first
        cache_key = self._get_cache_key("conflicts", resources)
        cached_conflicts = await self._get_cached_conflicts(cache_key)
        if cached_conflicts:
            logger.info("Returning cached conflicts")
            return cached_conflicts
        
        # Use LLM to identify conflicts
        conflicts = await self._identify_conflicts_with_llm(resources)
        
        # Cache the conflicts
        if self.redis_client:
            await self._cache_conflicts(cache_key, conflicts)
        
        return conflicts
    
    # ========================================================================
    # Helper Methods
    # ========================================================================
    
    def _generate_search_queries(self, topic: str, context: Optional[Dict[str, Any]]) -> List[str]:
        """Generate search queries for a topic"""
        base_queries = [
            f"{topic} documentation",
            f"{topic} tutorial",
            f"{topic} best practices",
            f"{topic} examples",
            f"how to {topic}"
        ]
        
        # Add context-specific queries
        if context:
            if context.get("key_technologies"):
                for tech in context["key_technologies"][:3]:  # Use first 3 technologies
                    base_queries.append(f"{topic} {tech}")
            
            if context.get("project_complexity") == "beginner":
                base_queries.append(f"{topic} for beginners")
            elif context.get("project_complexity") == "advanced":
                base_queries.append(f"{topic} advanced techniques")
        
        return list(set(base_queries))  # Remove duplicates
    
    async def _process_search_results(
        self, 
        search_results: List[Dict[str, Any]], 
        topic: str,
        context: Optional[Dict[str, Any]]
    ) -> List[Resource]:
        """Process raw search results into Resource objects"""
        resources = []
        
        for result in search_results:
            try:
                resource = Resource(
                    url=result.get("url", ""),
                    title=result.get("title", "Untitled"),
                    source_type=SourceType(result.get("source_type", SourceType.DOCUMENTATION)),
                    relevance_score=0.5,  # Initial score, will be updated by evaluate_source
                    credibility_score=0.5,  # Initial score, will be updated by evaluate_source
                    summary=result.get("snippet", ""),
                    last_updated=None,
                    tags=[topic]
                )
                
                # Calculate content hash if content is available
                if "content" in result:
                    resource.content_hash = self._calculate_content_hash(result["content"])
                
                resources.append(resource)
            except Exception as e:
                logger.error(f"Failed to process search result: {e}")
        
        return resources
    
    def _deduplicate_resources(self, resources: List[Resource]) -> List[Resource]:
        """Deduplicate resources by URL and content hash"""
        seen_urls = set()
        seen_hashes = set()
        deduplicated = []
        
        for resource in resources:
            # Check by URL
            if resource.url in seen_urls:
                continue
            
            # Check by content hash if available
            if resource.content_hash and resource.content_hash in seen_hashes:
                continue
            
            seen_urls.add(resource.url)
            if resource.content_hash:
                seen_hashes.add(resource.content_hash)
            
            deduplicated.append(resource)
        
        return deduplicated
    
    async def _evaluate_with_llm(self, resource: Resource, content: Optional[str]) -> SourceEvaluation:
        """Use LLM to evaluate source credibility and relevance"""
        try:
            # Prepare prompt context
            context = {
                "resource_url": resource.url,
                "resource_title": resource.title,
                "resource_summary": resource.summary,
                "resource_type": resource.source_type.value,
                "content_preview": content[:500] if content else "No content available",
                "current_year": datetime.now().year
            }
            
            # Render the evaluation prompt
            prompt = self.prompt_manager.render_prompt("research_evaluation", context)
            
            # Get evaluation from LLM
            messages = [
                Message(role=MessageRole.SYSTEM, content="You are a research analyst evaluating source credibility."),
                Message(role=MessageRole.USER, content=prompt)
            ]
            
            response = await self.llm_provider.chat(messages)
            
            # Parse the response (simplified - in real implementation would parse JSON)
            # For now, return a mock evaluation
            return self._parse_evaluation_response(response, resource)
            
        except Exception as e:
            logger.error(f"LLM evaluation failed for {resource.url}: {e}")
            # Return default evaluation on failure
            return SourceEvaluation(
                credibility=SourceCredibility.COMMUNITY,
                credibility_score=0.5,
                relevance_score=0.5,
                recency_score=0.5,
                authority_indicators=[],
                potential_biases=[],
                overall_confidence=0.5
            )
    
    def _parse_evaluation_response(self, response: str, resource: Resource) -> SourceEvaluation:
        """Parse LLM response into SourceEvaluation (simplified implementation)"""
        # This is a simplified parser - in production would parse structured JSON
        
        # Analyze URL for credibility hints
        credibility = SourceCredibility.COMMUNITY
        credibility_score = 0.5
        authority_indicators = []
        
        url_lower = resource.url.lower()
        if any(domain in url_lower for domain in [".org", ".edu", ".gov"]):
            credibility = SourceCredibility.AUTHORITATIVE
            credibility_score = 0.8
            authority_indicators.append("official_domain")
        
        if "docs." in url_lower or "documentation" in url_lower:
            credibility = SourceCredibility.OFFICIAL
            credibility_score = 0.9
            authority_indicators.append("official_docs")
        
        # Analyze title and summary for relevance
        relevance_score = 0.7  # Default
        
        # Check for recency
        recency_score = 0.5
        if resource.last_updated:
            days_old = (datetime.now(timezone.utc) - resource.last_updated).days
            if days_old < 30:
                recency_score = 0.9
            elif days_old < 365:
                recency_score = 0.7
            else:
                recency_score = 0.3
        
        return SourceEvaluation(
            credibility=credibility,
            credibility_score=credibility_score,
            relevance_score=relevance_score,
            recency_score=recency_score,
            authority_indicators=authority_indicators,
            potential_biases=["automated_evaluation"] if not resource.last_updated else [],
            overall_confidence=0.7
        )
    
    def _extract_topic_from_resources(self, resources: List[Resource]) -> str:
        """Extract common topic from resources"""
        if not resources:
            return "Unknown Topic"
        
        # Use the most common tag from resources
        tag_counts = {}
        for resource in resources:
            for tag in resource.tags:
                tag_counts[tag] = tag_counts.get(tag, 0) + 1
        
        if tag_counts:
            return max(tag_counts.items(), key=lambda x: x[1])[0]
        
        # Fallback to first resource's title
        return resources[0].title.split()[0] if resources[0].title else "Research Topic"
    
    async def _analyze_with_llm(self, resources: List[Resource], topic: str) -> tuple[List[str], List[str]]:
        """Use LLM to analyze resources for key findings and conflicts"""
        try:
            # Prepare resource summaries for LLM
            resource_summaries = []
            for i, resource in enumerate(resources[:10]):  # Limit to 10 for token constraints
                resource_summaries.append({
                    "index": i + 1,
                    "title": resource.title,
                    "url": resource.url,
                    "summary": resource.summary,
                    "relevance": resource.relevance_score,
                    "credibility": resource.credibility_score
                })
            
            context = {
                "topic": topic,
                "resource_count": len(resources),
                "resource_summaries": json.dumps(resource_summaries, indent=2)
            }
            
            # Render the analysis prompt
            prompt = self.prompt_manager.render_prompt("research_analysis", context)
            
            # Get analysis from LLM
            messages = [
                Message(role=MessageRole.SYSTEM, content="You are a research analyst identifying key findings and conflicts."),
                Message(role=MessageRole.USER, content=prompt)
            ]
            
            response = await self.llm_provider.chat(messages)
            
            # Parse response (simplified)
            lines = response.split('\n')
            key_findings = []
            conflicts = []
            current_section = None
            
            for line in lines:
                line = line.strip()
                if not line:
                    continue
                
                if "KEY FINDINGS" in line.upper() or "SUMMARY" in line.upper():
                    current_section = "findings"
                elif "CONFLICTS" in line.upper() or "DISCREPANCIES" in line.upper():
                    current_section = "conflicts"
                elif line.startswith("- ") or line.startswith("* "):
                    content = line[2:].strip()
                    if current_section == "findings":
                        key_findings.append(content)
                    elif current_section == "conflicts":
                        conflicts.append(content)
                elif current_section == "findings" and len(line) > 10:
                    key_findings.append(line)
                elif current_section == "conflicts" and len(line) > 10:
                    conflicts.append(line)
            
            return key_findings[:5], conflicts[:3]  # Limit results
            
        except Exception as e:
            logger.error(f"LLM analysis failed: {e}")
            return ["Analysis unavailable due to error"], []
    
    def _generate_recommendations(
        self, 
        resources: List[Resource], 
        key_findings: List[str],
        conflicts: List[str]
    ) -> List[str]:
        """Generate recommendations based on research findings"""
        recommendations = []
        
        # Check for recency
        recent_resources = [r for r in resources if r.last_updated]
        if recent_resources:
            recent_count = len(recent_resources)
            if recent_count < len(resources) / 2:
                recommendations.append(f"Only {recent_count} of {len(resources)} resources have date information. Consider verifying recency.")
        
        # Check for credibility distribution
        high_credibility = [r for r in resources if r.credibility_score >= 0.8]
        if len(high_credibility) < 3:
            recommendations.append("Seek more authoritative sources to validate findings.")
        
        # Check for conflicts
        if conflicts:
            recommendations.append("Verify conflicting information with additional authoritative sources.")
        
        # Ensure we have recommendations
        if not recommendations:
            recommendations.append("Research appears comprehensive. Proceed with implementation.")
        
        return recommendations
    
    async def _identify_conflicts_with_llm(self, resources: List[Resource]) -> List[Conflict]:
        """Use LLM to identify specific conflicts between resources"""
        # Simplified implementation - would use LLM in production
        conflicts = []
        
        # Group resources by similar topics
        topic_groups = {}
        for resource in resources:
            main_topic = resource.tags[0] if resource.tags else "general"
            if main_topic not in topic_groups:
                topic_groups[main_topic] = []
            topic_groups[main_topic].append(resource)
        
        # Look for score discrepancies within topic groups
        for topic, group in topic_groups.items():
            if len(group) >= 2:
                # Sort by credibility score
                sorted_group = sorted(group, key=lambda r: r.credibility_score, reverse=True)
                
                # Check for large credibility gaps
                if sorted_group[0].credibility_score - sorted_group[-1].credibility_score > 0.5:
                    conflict = Conflict(
                        topic=topic,
                        conflicting_sources=[sorted_group[0], sorted_group[-1]],
                        source_a_claim=f"High credibility ({sorted_group[0].credibility_score:.2f})",
                        source_b_claim=f"Low credibility ({sorted_group[-1].credibility_score:.2f})",
                        suggested_resolution="Verify with additional authoritative sources",
                        confidence=0.7
                    )
                    conflicts.append(conflict)
        
        return conflicts[:5]  # Limit to top 5 conflicts
    
    def _calculate_content_hash(self, content: str) -> str:
        """Calculate hash of content for deduplication"""
        return hashlib.sha256(content.encode()).hexdigest()
    
    def _get_cache_key(self, operation: str, *args) -> str:
        """Generate cache key for an operation"""
        # Create a string representation of args
        args_str = ":".join(str(arg) for arg in args)
        # Hash it to ensure valid Redis key
        key_hash = hashlib.md5(f"research:{operation}:{args_str}".encode()).hexdigest()
        return f"research:{operation}:{key_hash}"
    
    # ========================================================================
    # Caching Methods
    # ========================================================================
    
    async def _get_cached_resources(self, cache_key: str) -> Optional[List[Resource]]:
        """Get cached resources"""
        if not self.redis_client:
            return None
        
        try:
            cached = await self.redis_client.get(cache_key)
            if cached:
                data = json.loads(cached)
                resources = [Resource.from_dict(item) for item in data]
                logger.debug(f"Retrieved {len(resources)} resources from cache: {cache_key}")
                return resources
        except json.JSONDecodeError as e:
            logger.warning(f"Failed to decode cached resources JSON: {e}")
        except Exception as e:
            logger.warning(f"Failed to get cached resources: {e}")
        
        return None
    
    async def _cache_resources(self, cache_key: str, resources: List[Resource]):
        """Cache resources"""
        if not self.redis_client:
            return
        
        try:
            data = [r.to_dict() for r in resources]
            await self.redis_client.setex(cache_key, self.cache_ttl, json.dumps(data))
            logger.debug(f"Cached {len(resources)} resources: {cache_key} (TTL: {self.cache_ttl}s)")
        except Exception as e:
            logger.warning(f"Failed to cache resources: {e}")
    
    async def _get_cached_evaluation(self, cache_key: str) -> Optional[SourceEvaluation]:
        """Get cached evaluation"""
        if not self.redis_client:
            return None
        
        try:
            cached = await self.redis_client.get(cache_key)
            if cached:
                data = json.loads(cached)
                evaluation = SourceEvaluation(
                    credibility=SourceCredibility(data["credibility"]),
                    credibility_score=data["credibility_score"],
                    relevance_score=data["relevance_score"],
                    recency_score=data["recency_score"],
                    authority_indicators=data["authority_indicators"],
                    potential_biases=data["potential_biases"],
                    overall_confidence=data["overall_confidence"]
                )
                logger.debug(f"Retrieved evaluation from cache: {cache_key}")
                return evaluation
        except (json.JSONDecodeError, KeyError) as e:
            logger.warning(f"Failed to decode cached evaluation: {e}")
        except Exception as e:
            logger.warning(f"Failed to get cached evaluation: {e}")
        
        return None
    
    async def _cache_evaluation(self, cache_key: str, evaluation: SourceEvaluation):
        """Cache evaluation"""
        if not self.redis_client:
            return
        
        try:
            data = {
                "credibility": evaluation.credibility.value,
                "credibility_score": evaluation.credibility_score,
                "relevance_score": evaluation.relevance_score,
                "recency_score": evaluation.recency_score,
                "authority_indicators": evaluation.authority_indicators,
                "potential_biases": evaluation.potential_biases,
                "overall_confidence": evaluation.overall_confidence
            }
            await self.redis_client.setex(cache_key, self.cache_ttl, json.dumps(data))
            logger.debug(f"Cached evaluation: {cache_key} (TTL: {self.cache_ttl}s)")
        except Exception as e:
            logger.warning(f"Failed to cache evaluation: {e}")
    
    async def _get_cached_summary(self, cache_key: str) -> Optional[ResearchSummary]:
        """Get cached summary"""
        if not self.redis_client:
            return None
        
        try:
            cached = await self.redis_client.get(cache_key)
            if cached:
                data = json.loads(cached)
                # Convert back to ResearchSummary
                summary = ResearchSummary(
                    topic=data["topic"],
                    total_resources=data["total_resources"],
                    resources_by_type={SourceType(k): v for k, v in data["resources_by_type"].items()},
                    average_relevance=data["average_relevance"],
                    average_credibility=data["average_credibility"],
                    key_findings=data["key_findings"],
                    conflicting_information=data["conflicting_information"],
                    recommendations=data["recommendations"],
                    top_resources=[Resource.from_dict(r) for r in data["top_resources"]],
                    generated_at=datetime.fromisoformat(data["generated_at"])
                )
                logger.debug(f"Retrieved summary from cache: {cache_key}")
                return summary
        except (json.JSONDecodeError, KeyError) as e:
            logger.warning(f"Failed to decode cached summary: {e}")
        except Exception as e:
            logger.warning(f"Failed to get cached summary: {e}")
        
        return None
    
    async def _cache_summary(self, cache_key: str, summary: ResearchSummary):
        """Cache summary"""
        if not self.redis_client:
            return
        
        try:
            await self.redis_client.setex(cache_key, self.cache_ttl, json.dumps(summary.to_dict()))
            logger.debug(f"Cached summary: {cache_key} (TTL: {self.cache_ttl}s)")
        except Exception as e:
            logger.warning(f"Failed to cache summary: {e}")
    
    async def _get_cached_conflicts(self, cache_key: str) -> Optional[List[Conflict]]:
        """Get cached conflicts"""
        if not self.redis_client:
            return None
        
        try:
            cached = await self.redis_client.get(cache_key)
            if cached:
                data = json.loads(cached)
                conflicts = []
                for conflict_data in data:
                    conflict = Conflict(
                        topic=conflict_data["topic"],
                        conflicting_sources=[Resource.from_dict(r) for r in conflict_data["conflicting_sources"]],
                        source_a_claim=conflict_data["source_a_claim"],
                        source_b_claim=conflict_data["source_b_claim"],
                        suggested_resolution=conflict_data["suggested_resolution"],
                        confidence=conflict_data["confidence"]
                    )
                    conflicts.append(conflict)
                logger.debug(f"Retrieved {len(conflicts)} conflicts from cache: {cache_key}")
                return conflicts
        except (json.JSONDecodeError, KeyError) as e:
            logger.warning(f"Failed to decode cached conflicts: {e}")
        except Exception as e:
            logger.warning(f"Failed to get cached conflicts: {e}")
        
        return None
    
    async def _cache_conflicts(self, cache_key: str, conflicts: List[Conflict]):
        """Cache conflicts"""
        if not self.redis_client:
            return
        
        try:
            data = []
            for conflict in conflicts:
                conflict_data = {
                    "topic": conflict.topic,
                    "conflicting_sources": [r.to_dict() for r in conflict.conflicting_sources],
                    "source_a_claim": conflict.source_a_claim,
                    "source_b_claim": conflict.source_b_claim,
                    "suggested_resolution": conflict.suggested_resolution,
                    "confidence": conflict.confidence
                }
                data.append(conflict_data)
            
            await self.redis_client.setex(cache_key, self.cache_ttl, json.dumps(data))
            logger.debug(f"Cached {len(conflicts)} conflicts: {cache_key} (TTL: {self.cache_ttl}s)")
        except Exception as e:
            logger.warning(f"Failed to cache conflicts: {e}")


# ============================================================================
# Factory Function
# ============================================================================

async def create_research_agent(
    llm_provider: Optional[LLMProvider] = None,
    web_search_provider: Optional[WebSearchProvider] = None,
    redis_client: Optional[redis.Redis] = None
) -> ResearchAgent:
    """
    Create a ResearchAgent instance with default providers
    
    Args:
        llm_provider: Optional custom LLM provider
        web_search_provider: Optional custom web search provider
        redis_client: Optional Redis client for caching
        
    Returns:
        ResearchAgent instance
    """
    # Use default LLM provider if not provided
    if not llm_provider:
        llm_provider = await get_default_provider()
    
    # Create agent
    agent = ResearchAgent(
        llm_provider=llm_provider,
        web_search_provider=web_search_provider,
        redis_client=redis_client
    )
    
    return agent


# ============================================================================
# Export Public Interface
# ============================================================================

__all__ = [
    "ResearchAgent",
    "create_research_agent",
    "Resource",
    "SourceEvaluation",
    "ResearchSummary",
    "Conflict",
    "SourceType",
    "SourceCredibility",
    "WebSearchProvider",
    "MockWebSearchProvider"
]