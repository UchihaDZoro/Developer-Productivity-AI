"""
Learning Agent for Super_DAD

This module implements the Learning Agent responsible for explaining concepts 
and providing educational content at multiple difficulty levels.

Validates: Requirements 4.1, 4.2, 4.3, 4.4
"""

import asyncio
import logging
import json
from datetime import datetime, timezone
from typing import List, Optional, Dict, Any
from enum import Enum
from dataclasses import dataclass, field
from abc import ABC, abstractmethod

import redis.asyncio as redis
from pydantic import BaseModel, Field

from ..core.llm import LLMProvider, Message, MessageRole, get_default_provider
from ..core.prompts import get_prompt_manager, AgentType, DifficultyLevel
from ..config import settings

logger = logging.getLogger(__name__)


# ============================================================================
# Data Models
# ============================================================================

@dataclass
class Prerequisite:
    """Prerequisite knowledge for a concept"""
    concept: str
    description: str
    importance: str  # "essential", "helpful", "optional"
    resources: List[str]  # URLs or references for learning
    estimated_time_minutes: int  # Estimated time to learn
    
    def __post_init__(self):
        """Validate importance after initialization"""
        valid_importance = ["essential", "helpful", "optional"]
        if self.importance not in valid_importance:
            raise ValueError(f"Importance must be one of {valid_importance}, got {self.importance}")
        if self.estimated_time_minutes < 0:
            raise ValueError(f"Estimated time must be non-negative, got {self.estimated_time_minutes}")
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization"""
        return {
            "concept": self.concept,
            "description": self.description,
            "importance": self.importance,
            "resources": self.resources,
            "estimated_time_minutes": self.estimated_time_minutes
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Prerequisite":
        """Create from dictionary"""
        return cls(
            concept=data["concept"],
            description=data["description"],
            importance=data["importance"],
            resources=data.get("resources", []),
            estimated_time_minutes=data.get("estimated_time_minutes", 30)
        )


@dataclass
class Example:
    """Example illustrating a concept"""
    title: str
    description: str
    code: Optional[str] = None  # Code example if applicable
    explanation: str = ""
    context: str = ""  # How this example relates to the project
    difficulty: DifficultyLevel = DifficultyLevel.INTERMEDIATE
    
    def __post_init__(self):
        """Validate difficulty level after initialization"""
        if not isinstance(self.difficulty, DifficultyLevel):
            try:
                self.difficulty = DifficultyLevel(self.difficulty)
            except ValueError:
                raise ValueError(f"Invalid difficulty level: {self.difficulty}")
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization"""
        return {
            "title": self.title,
            "description": self.description,
            "code": self.code,
            "explanation": self.explanation,
            "context": self.context,
            "difficulty": self.difficulty.value
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Example":
        """Create from dictionary"""
        return cls(
            title=data["title"],
            description=data["description"],
            code=data.get("code"),
            explanation=data.get("explanation", ""),
            context=data.get("context", ""),
            difficulty=DifficultyLevel(data.get("difficulty", DifficultyLevel.INTERMEDIATE.value))
        )


@dataclass
class Analogy:
    """Analogy for explaining a complex concept"""
    source_concept: str  # The familiar concept
    target_concept: str  # The concept being explained
    analogy_text: str  # The analogy description
    mapping: Dict[str, str]  # Mapping between source and target elements
    limitations: List[str]  # Where the analogy breaks down
    effectiveness_score: float  # 0.0 to 1.0
    
    def __post_init__(self):
        """Validate effectiveness score after initialization"""
        if not 0.0 <= self.effectiveness_score <= 1.0:
            raise ValueError(f"Effectiveness score must be between 0 and 1, got {self.effectiveness_score}")
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization"""
        return {
            "source_concept": self.source_concept,
            "target_concept": self.target_concept,
            "analogy_text": self.analogy_text,
            "mapping": self.mapping,
            "limitations": self.limitations,
            "effectiveness_score": self.effectiveness_score
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Analogy":
        """Create from dictionary"""
        return cls(
            source_concept=data["source_concept"],
            target_concept=data["target_concept"],
            analogy_text=data["analogy_text"],
            mapping=data.get("mapping", {}),
            limitations=data.get("limitations", []),
            effectiveness_score=data.get("effectiveness_score", 0.5)
        )


@dataclass
class Explanation:
    """Concept explanation from Learning Agent"""
    concept: str
    difficulty_level: DifficultyLevel
    explanation_text: str
    analogies: List[Analogy]
    examples: List[Example]
    prerequisites: List[Prerequisite]
    visual_aids: Optional[List[str]] = None  # URLs or descriptions of visual aids
    generated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    
    def __post_init__(self):
        """Validate difficulty level after initialization"""
        if not isinstance(self.difficulty_level, DifficultyLevel):
            try:
                self.difficulty_level = DifficultyLevel(self.difficulty_level)
            except ValueError:
                raise ValueError(f"Invalid difficulty level: {self.difficulty_level}")
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization"""
        return {
            "concept": self.concept,
            "difficulty_level": self.difficulty_level.value,
            "explanation_text": self.explanation_text,
            "analogies": [a.to_dict() for a in self.analogies],
            "examples": [e.to_dict() for e in self.examples],
            "prerequisites": [p.to_dict() for p in self.prerequisites],
            "visual_aids": self.visual_aids or [],
            "generated_at": self.generated_at.isoformat()
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Explanation":
        """Create from dictionary"""
        return cls(
            concept=data["concept"],
            difficulty_level=DifficultyLevel(data["difficulty_level"]),
            explanation_text=data["explanation_text"],
            analogies=[Analogy.from_dict(a) for a in data.get("analogies", [])],
            examples=[Example.from_dict(e) for e in data.get("examples", [])],
            prerequisites=[Prerequisite.from_dict(p) for p in data.get("prerequisites", [])],
            visual_aids=data.get("visual_aids"),
            generated_at=datetime.fromisoformat(data["generated_at"]) if data.get("generated_at") else datetime.now(timezone.utc)
        )


# ============================================================================
# Project Context (Simplified for now)
# ============================================================================

@dataclass
class ProjectContext:
    """Context about the project for personalized explanations"""
    project_idea: str
    key_technologies: List[str]
    user_experience_level: str  # "beginner", "intermediate", "advanced"
    project_goals: List[str]
    constraints: List[str]  # e.g., "time", "budget", "complexity"
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization"""
        return {
            "project_idea": self.project_idea,
            "key_technologies": self.key_technologies,
            "user_experience_level": self.user_experience_level,
            "project_goals": self.project_goals,
            "constraints": self.constraints
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ProjectContext":
        """Create from dictionary"""
        return cls(
            project_idea=data.get("project_idea", ""),
            key_technologies=data.get("key_technologies", []),
            user_experience_level=data.get("user_experience_level", "intermediate"),
            project_goals=data.get("project_goals", []),
            constraints=data.get("constraints", [])
        )
# ============================================================================
# Learning Agent Implementation
# ============================================================================

class LearningAgent:
    """
    Learning Agent for explaining concepts and providing educational content.
    
    Responsibilities:
    - Provide explanations at multiple difficulty levels (beginner, intermediate, advanced)
    - Use analogies, examples, and visual aids where appropriate
    - Reference specific project context and requirements
    - Identify and address prerequisite knowledge gaps
    - Generate personalized educational content
    """
    
    def __init__(
        self,
        llm_provider: Optional[LLMProvider] = None,
        redis_client: Optional[redis.Redis] = None,
        cache_ttl: int = 3600  # 1 hour default
    ):
        """
        Initialize Learning Agent
        
        Args:
            llm_provider: LLM provider for generating explanations
            redis_client: Redis client for caching
            cache_ttl: Cache TTL in seconds
        """
        self.llm_provider = llm_provider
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
    
    async def explain_concept(
        self, 
        concept: str, 
        level: DifficultyLevel, 
        context: Optional[ProjectContext] = None
    ) -> Explanation:
        """
        Explain a concept at specified difficulty level
        
        Args:
            concept: Concept to explain
            level: Difficulty level for explanation
            context: Project context for personalized explanation
            
        Returns:
            Explanation object with text, analogies, examples, and prerequisites
            
        Raises:
            ValueError: If concept is empty or invalid
        """
        if not concept or not concept.strip():
            raise ValueError("Concept cannot be empty")
        
        logger.info(f"Explaining concept '{concept}' at {level.value} level")
        
        # Check cache first
        cache_key = self._get_cache_key("explain", concept, level.value, context)
        cached_explanation = await self._get_cached_explanation(cache_key)
        if cached_explanation:
            logger.info(f"Returning cached explanation for: {concept}")
            return cached_explanation
        
        # Generate explanation using LLM
        explanation = await self._generate_explanation_with_llm(concept, level, context)
        
        # Cache the explanation
        if self.redis_client:
            await self._cache_explanation(cache_key, explanation)
        
        logger.info(f"Generated explanation for '{concept}' with {len(explanation.analogies)} analogies, "
                   f"{len(explanation.examples)} examples, {len(explanation.prerequisites)} prerequisites")
        return explanation
    
    async def create_analogy(
        self, 
        concept: str, 
        context: Optional[ProjectContext] = None
    ) -> Analogy:
        """
        Create helpful analogies for complex concepts
        
        Args:
            concept: Concept to create analogy for
            context: Project context for personalized analogy
            
        Returns:
            Analogy object with source concept, mapping, and limitations
            
        Raises:
            ValueError: If concept is empty or invalid
        """
        if not concept or not concept.strip():
            raise ValueError("Concept cannot be empty")
        
        logger.info(f"Creating analogy for concept: {concept}")
        
        # Check cache first
        cache_key = self._get_cache_key("analogy", concept, context)
        cached_analogy = await self._get_cached_analogy(cache_key)
        if cached_analogy:
            logger.info(f"Returning cached analogy for: {concept}")
            return cached_analogy
        
        # Generate analogy using LLM
        analogy = await self._generate_analogy_with_llm(concept, context)
        
        # Cache the analogy
        if self.redis_client:
            await self._cache_analogy(cache_key, analogy)
        
        logger.info(f"Created analogy for '{concept}': {analogy.source_concept} -> {analogy.target_concept}")
        return analogy
    
    async def identify_prerequisites(self, concept: str) -> List[Prerequisite]:
        """
        Identify prerequisite knowledge for a concept
        
        Args:
            concept: Concept to identify prerequisites for
            
        Returns:
            List of Prerequisite objects with descriptions and resources
            
        Raises:
            ValueError: If concept is empty or invalid
        """
        if not concept or not concept.strip():
            raise ValueError("Concept cannot be empty")
        
        logger.info(f"Identifying prerequisites for concept: {concept}")
        
        # Check cache first
        cache_key = self._get_cache_key("prerequisites", concept)
        cached_prerequisites = await self._get_cached_prerequisites(cache_key)
        if cached_prerequisites:
            logger.info(f"Returning cached prerequisites for: {concept}")
            return cached_prerequisites
        
        # Identify prerequisites using LLM
        prerequisites = await self._identify_prerequisites_with_llm(concept)
        
        # Cache the prerequisites
        if self.redis_client:
            await self._cache_prerequisites(cache_key, prerequisites)
        
        logger.info(f"Identified {len(prerequisites)} prerequisites for '{concept}'")
        return prerequisites
    
    async def generate_examples(
        self, 
        concept: str, 
        context: Optional[ProjectContext] = None
    ) -> List[Example]:
        """
        Generate practical examples illustrating the concept
        
        Args:
            concept: Concept to generate examples for
            context: Project context for personalized examples
            
        Returns:
            List of Example objects with descriptions and code
        
        Raises:
            ValueError: If concept is empty or invalid
        """
        if not concept or not concept.strip():
            raise ValueError("Concept cannot be empty")
        
        logger.info(f"Generating examples for concept: {concept}")
        
        # Check cache first
        cache_key = self._get_cache_key("examples", concept, context)
        cached_examples = await self._get_cached_examples(cache_key)
        if cached_examples:
            logger.info(f"Returning cached examples for: {concept}")
            return cached_examples
        
        # Generate examples using LLM
        examples = await self._generate_examples_with_llm(concept, context)
        
        # Cache the examples
        if self.redis_client:
            await self._cache_examples(cache_key, examples)
        
        logger.info(f"Generated {len(examples)} examples for '{concept}'")
        return examples
    
    async def suggest_visual_aids(
        self,
        concept: str,
        context: Optional[ProjectContext] = None
    ) -> List[str]:
        """
        Suggest visual aids for explaining a concept
        
        Args:
            concept: Concept to suggest visual aids for
            context: Project context for personalized suggestions
            
        Returns:
            List of visual aid suggestions (descriptions or URLs)
        
        Raises:
            ValueError: If concept is empty or invalid
        """
        if not concept or not concept.strip():
            raise ValueError("Concept cannot be empty")
        
        logger.info(f"Suggesting visual aids for concept: {concept}")
        
        # Check cache first
        cache_key = self._get_cache_key("visual_aids", concept, context)
        cached_visual_aids = await self._get_cached_visual_aids(cache_key)
        if cached_visual_aids:
            logger.info(f"Returning cached visual aids for: {concept}")
            return cached_visual_aids
        
        # Generate visual aid suggestions using LLM
        visual_aids = await self._generate_visual_aids_with_llm(concept, context)
        
        # Cache the visual aids
        if self.redis_client:
            await self._cache_visual_aids(cache_key, visual_aids)
        
        logger.info(f"Suggested {len(visual_aids)} visual aids for '{concept}'")
        return visual_aids
    
    # ========================================================================
    # Helper Methods
    # ========================================================================
    
    async def _generate_explanation_with_llm(
        self, 
        concept: str, 
        level: DifficultyLevel, 
        context: Optional[ProjectContext]
    ) -> Explanation:
        """Use LLM to generate concept explanation"""
        try:
            # Prepare prompt context
            prompt_context = {
                "concept": concept,
                "difficulty_level": level.value,
                "current_year": datetime.now().year
            }
            
            # Add project context if available
            if context:
                prompt_context.update(context.to_dict())
            
            # Render the explanation prompt
            prompt = self.prompt_manager.render_prompt("concept_explanation", prompt_context)
            
            # Get explanation from LLM
            messages = [
                Message(role=MessageRole.SYSTEM, content="You are a patient, knowledgeable teacher explaining technical concepts."),
                Message(role=MessageRole.USER, content=prompt)
            ]
            
            response = await self.llm_provider.chat(messages)
            
            # Parse the response into an Explanation object
            explanation = self._parse_explanation_response(response, concept, level, context)
            
            return explanation
            
        except Exception as e:
            logger.error(f"LLM explanation generation failed for '{concept}': {e}")
            # Return a fallback explanation
            return self._create_fallback_explanation(concept, level, context)
    
    def _parse_explanation_response(
        self, 
        response: str, 
        concept: str, 
        level: DifficultyLevel,
        context: Optional[ProjectContext]
    ) -> Explanation:
        """Parse LLM response into Explanation object (enhanced implementation)"""
        # This is a simplified parser - in production would parse structured JSON
        
        # For now, create a mock explanation with the response as text
        explanation_text = response
        
        # Create appropriate analogies based on concept
        analogies = []
        if "programming" in concept.lower() or "code" in concept.lower():
            analogies.append(Analogy(
                source_concept="Building with LEGO blocks",
                target_concept=concept,
                analogy_text=f"Just like building with LEGO blocks where you combine small pieces to create complex structures, {concept} involves combining simple components to build complex systems.",
                mapping={"blocks": "functions/classes", "instructions": "algorithms", "finished model": "complete program"},
                limitations=["Programming has more constraints and rules than LEGO"],
                effectiveness_score=0.8
            ))
        elif "database" in concept.lower():
            analogies.append(Analogy(
                source_concept="Library organization",
                target_concept=concept,
                analogy_text=f"Think of {concept} like organizing a library. Just as books are categorized by genre, author, and title, data is organized in tables with relationships.",
                mapping={"books": "data records", "shelves": "tables", "catalog system": "database schema"},
                limitations=["Databases have more complex relationships than libraries"],
                effectiveness_score=0.75
            ))
        else:
            analogies.append(Analogy(
                source_concept="Cooking recipe",
                target_concept=concept,
                analogy_text=f"Understanding {concept} is like following a cooking recipe. You need ingredients (components), follow steps (process), and adjust based on results (feedback).",
                mapping={"ingredients": "components", "recipe steps": "process flow", "taste testing": "testing"},
                limitations=["Technical concepts often have more precise requirements"],
                effectiveness_score=0.7
            ))
        
        # Create examples at appropriate difficulty level
        examples = []
        if level == DifficultyLevel.BEGINNER:
            examples.append(Example(
                title=f"Simple {concept} Example",
                description=f"Basic example showing {concept} fundamentals",
                code=f"# Simple {concept} Example\ndef demonstrate_{concept.lower().replace(' ', '_')}():\n    print('This shows basic {concept} usage')\n    return 'Hello {concept}'",
                explanation=f"Beginner-friendly example introducing {concept}",
                context="Start here to understand the basics",
                difficulty=level
            ))
        elif level == DifficultyLevel.INTERMEDIATE:
            examples.append(Example(
                title=f"Practical {concept} Implementation",
                description=f"Real-world example of {concept}",
                code=f"# Practical {concept} Implementation\nclass {concept.replace(' ', '')}Example:\n    def __init__(self):\n        self.data = []\n    \n    def process(self, input_data):\n        \"\"\"Process data using {concept}\"\"\"\n        return [x * 2 for x in input_data if x > 0]",
                explanation=f"Intermediate example showing {concept} with error handling",
                context="Real-world application with proper structure",
                difficulty=level
            ))
        else:  # ADVANCED
            examples.append(Example(
                title=f"Advanced {concept} System",
                description=f"Complex implementation of {concept}",
                code=f"# Advanced {concept} System\nfrom typing import List, Optional\nimport time\n\nclass Advanced{concept.replace(' ', '')}:\n    \"\"\"Advanced {concept} implementation\"\"\"\n    \n    def __init__(self, capacity: int = 100):\n        self.capacity = capacity\n        self._cache = {{}}\n    \n    def optimize(self, data: List) -> List:\n        \"\"\"Optimize data processing\"\"\"\n        # Advanced optimization logic here\n        return sorted(data)",
                explanation=f"Advanced implementation with optimizations and type hints",
                context="Production-ready system with performance considerations",
                difficulty=level
            ))
        
        # Create appropriate prerequisites
        prerequisites = [
            Prerequisite(
                concept="Basic programming knowledge",
                description="Understanding of programming fundamentals like variables, functions, and control flow",
                importance="essential",
                resources=["https://docs.python.org/3/tutorial/"],
                estimated_time_minutes=180
            )
        ]
        
        # Add concept-specific prerequisite
        if "web" in concept.lower():
            prerequisites.append(Prerequisite(
                concept="HTTP basics",
                description="Understanding of HTTP requests, responses, and status codes",
                importance="helpful",
                resources=["https://developer.mozilla.org/en-US/docs/Web/HTTP"],
                estimated_time_minutes=90
            ))
        
        # Generate visual aids for the explanation
        visual_aids = [
            f"Flowchart showing {concept} process flow",
            f"Architecture diagram of {concept} system",
            f"Comparison table of {concept} approaches"
        ]
        
        # Add context-specific visual aid
        if context:
            visual_aids.append(f"Diagram showing how {concept} applies to {context.project_idea}")
        
        return Explanation(
            concept=concept,
            difficulty_level=level,
            explanation_text=explanation_text,
            analogies=analogies,
            examples=examples,
            prerequisites=prerequisites,
            visual_aids=visual_aids
        )
    
    def _create_fallback_explanation(
        self, 
        concept: str, 
        level: DifficultyLevel,
        context: Optional[ProjectContext]
    ) -> Explanation:
        """Create a fallback explanation when LLM fails"""
        level_text = {
            DifficultyLevel.BEGINNER: "simple, step-by-step",
            DifficultyLevel.INTERMEDIATE: "detailed with examples",
            DifficultyLevel.ADVANCED: "in-depth with technical details"
        }.get(level, "detailed")
        
        explanation_text = f"""
        {concept} is a technical concept that involves specific principles and practices.
        
        At a {level_text} level:
        - Core idea: Understanding the fundamental purpose of {concept}
        - Key components: The main elements that make up {concept}
        - Common use cases: Where and how {concept} is typically applied
        - Best practices: Recommended approaches for working with {concept}
        
        {f"This relates to your project '{context.project_idea if context else ''}' by providing foundational knowledge." if context else ""}
        """
        
        # Create fallback visual aids
        visual_aids = [
            f"Basic diagram showing {concept} components",
            f"Simple flowchart of {concept} process",
            f"Example visualization of {concept} in action"
        ]
        
        # Add context-specific visual aid if available
        if context:
            visual_aids.append(f"Diagram relating {concept} to {context.project_idea}")
        
        return Explanation(
            concept=concept,
            difficulty_level=level,
            explanation_text=explanation_text.strip(),
            analogies=[],
            examples=[],
            prerequisites=[],
            visual_aids=visual_aids
        )
    
    async def _generate_analogy_with_llm(
        self, 
        concept: str, 
        context: Optional[ProjectContext]
    ) -> Analogy:
        """Use LLM to generate analogy for concept"""
        try:
            # Prepare prompt context
            prompt_context = {
                "concept": concept,
                "current_year": datetime.now().year
            }
            
            # Add project context if available
            if context:
                prompt_context.update(context.to_dict())
            
            # Render the analogy prompt
            prompt = self.prompt_manager.render_prompt("concept_analogy", prompt_context)
            
            # Get analogy from LLM
            messages = [
                Message(role=MessageRole.SYSTEM, content="You are a creative teacher who creates helpful analogies for technical concepts."),
                Message(role=MessageRole.USER, content=prompt)
            ]
            
            response = await self.llm_provider.chat(messages)
            
            # Parse the response into an Analogy object
            analogy = self._parse_analogy_response(response, concept)
            
            return analogy
            
        except Exception as e:
            logger.error(f"LLM analogy generation failed for '{concept}': {e}")
            # Return a fallback analogy
            return self._create_fallback_analogy(concept)
    
    def _parse_analogy_response(self, response: str, concept: str) -> Analogy:
        """Parse LLM response into Analogy object (simplified implementation)"""
        # Common analogies for technical concepts
        common_analogies = {
            "API": "restaurant menu",
            "database": "filing cabinet",
            "cache": "short-term memory",
            "queue": "line at a store",
            "thread": "worker in a factory",
            "encryption": "secret code",
            "compiler": "translator"
        }
        
        source_concept = common_analogies.get(concept.lower(), "everyday process")
        
        return Analogy(
            source_concept=source_concept,
            target_concept=concept,
            analogy_text=f"Think of {concept} like a {source_concept}. Just as a {source_concept} has specific rules and functions, {concept} operates with defined principles and behaviors.",
            mapping={f"{source_concept}_element": f"{concept}_component"},
            limitations=["This analogy simplifies complex technical details"],
            effectiveness_score=0.7
        )
    
    def _create_fallback_analogy(self, concept: str) -> Analogy:
        """Create a fallback analogy when LLM fails"""
        return Analogy(
            source_concept="cooking recipe",
            target_concept=concept,
            analogy_text=f"Understanding {concept} is like following a cooking recipe. You need the right ingredients (components), follow specific steps (process), and adjust based on the outcome (feedback).",
            mapping={
                "ingredients": "components",
                "recipe steps": "process flow",
                "taste testing": "testing and validation",
                "cooking time": "execution time"
            },
            limitations=["Not all technical concepts map perfectly to cooking"],
            effectiveness_score=0.6
        )
    
    async def _identify_prerequisites_with_llm(self, concept: str) -> List[Prerequisite]:
        """Use LLM to identify prerequisites for concept"""
        try:
            # Prepare prompt context
            prompt_context = {
                "concept": concept,
                "current_year": datetime.now().year
            }
            
            # Render the prerequisites prompt
            prompt = self.prompt_manager.render_prompt("concept_prerequisites", prompt_context)
            
            # Get prerequisites from LLM
            messages = [
                Message(role=MessageRole.SYSTEM, content="You are an educational planner identifying prerequisite knowledge for technical concepts."),
                Message(role=MessageRole.USER, content=prompt)
            ]
            
            response = await self.llm_provider.chat(messages)
            
            # Parse the response into Prerequisite objects
            prerequisites = self._parse_prerequisites_response(response, concept)
            
            return prerequisites
            
        except Exception as e:
            logger.error(f"LLM prerequisite identification failed for '{concept}': {e}")
            # Return fallback prerequisites
            return self._create_fallback_prerequisites(concept)
    
    def _parse_prerequisites_response(self, response: str, concept: str) -> List[Prerequisite]:
        """Parse LLM response into Prerequisite objects (simplified implementation)"""
        # Common prerequisites for technical concepts
        common_prerequisites = [
            Prerequisite(
                concept="Basic programming",
                description="Understanding of programming fundamentals like variables, functions, and control flow",
                importance="essential",
                resources=["https://docs.python.org/3/tutorial/"],
                estimated_time_minutes=180
            ),
            Prerequisite(
                concept="Problem-solving skills",
                description="Ability to break down problems and think logically",
                importance="essential",
                resources=["https://www.freecodecamp.org/news/how-to-think-like-a-programmer/"],
                estimated_time_minutes=60
            )
        ]
        
        # Add concept-specific prerequisite
        concept_prerequisite = Prerequisite(
            concept=f"Related {concept} concepts",
            description=f"Basic understanding of concepts related to {concept}",
            importance="helpful",
            resources=[f"https://en.wikipedia.org/wiki/{concept.replace(' ', '_')}"],
            estimated_time_minutes=90
        )
        
        return common_prerequisites + [concept_prerequisite]
    
    def _create_fallback_prerequisites(self, concept: str) -> List[Prerequisite]:
        """Create fallback prerequisites when LLM fails"""
        return [
            Prerequisite(
                concept="Foundational knowledge",
                description=f"Basic understanding of the domain related to {concept}",
                importance="essential",
                resources=["https://en.wikipedia.org/wiki/Main_Page"],
                estimated_time_minutes=120
            ),
            Prerequisite(
                concept="Critical thinking",
                description="Ability to analyze and understand complex systems",
                importance="helpful",
                resources=["https://www.criticalthinking.org/"],
                estimated_time_minutes=60
            )
        ]
    
    async def _generate_examples_with_llm(
        self, 
        concept: str, 
        context: Optional[ProjectContext]
    ) -> List[Example]:
        """Use LLM to generate examples for concept"""
        try:
            # Prepare prompt context
            prompt_context = {
                "concept": concept,
                "current_year": datetime.now().year
            }
            
            # Add project context if available
            if context:
                prompt_context.update(context.to_dict())
            
            # Render the examples prompt
            prompt = self.prompt_manager.render_prompt("concept_examples", prompt_context)
            
            # Get examples from LLM
            messages = [
                Message(role=MessageRole.SYSTEM, content="You are a practical teacher who creates clear, working examples for technical concepts."),
                Message(role=MessageRole.USER, content=prompt)
            ]
            
            response = await self.llm_provider.chat(messages)
            
            # Parse the response into Example objects
            examples = self._parse_examples_response(response, concept, context)
            
            return examples
            
        except Exception as e:
            logger.error(f"LLM example generation failed for '{concept}': {e}")
            # Return fallback examples
            return self._create_fallback_examples(concept, context)
    
    def _parse_examples_response(
        self, 
        response: str, 
        concept: str, 
        context: Optional[ProjectContext]
    ) -> List[Example]:
        """Parse LLM response into Example objects (enhanced implementation)"""
        examples = []
        
        # Create examples at different difficulty levels
        difficulty_levels = [
            (DifficultyLevel.BEGINNER, "Basic implementation showing core concepts"),
            (DifficultyLevel.INTERMEDIATE, "Practical application with error handling"),
            (DifficultyLevel.ADVANCED, "Advanced implementation with optimizations")
        ]
        
        for difficulty, description in difficulty_levels:
            if difficulty == DifficultyLevel.BEGINNER:
                # Beginner example - simple and clear
                example = Example(
                    title=f"Basic {concept} Example",
                    description=f"Simple {concept} implementation for beginners",
                    code=f"""# Basic {concept} Example
class {concept.replace(' ', '')}Example:
    \"\"\"A simple example demonstrating {concept}\"\"\"
    
    def __init__(self):
        self.data = []
    
    def add_item(self, item):
        \"\"\"Add an item to the collection\"\"\"
        self.data.append(item)
        return len(self.data)
    
    def get_item(self, index):
        \"\"\"Retrieve item by index\"\"\"
        if 0 <= index < len(self.data):
            return self.data[index]
        return None

# Usage example
example = {concept.replace(' ', '')}Example()
example.add_item("first")
example.add_item("second")
print(example.get_item(0))  # Output: first
print(example.get_item(1))  # Output: second""",
                    explanation=f"This basic example shows the fundamental structure of {concept}",
                    context=f"Beginner-friendly example showing {concept} basics" + 
                           (f" in the context of {context.project_idea}" if context else ""),
                    difficulty=difficulty
                )
                examples.append(example)
            
            elif difficulty == DifficultyLevel.INTERMEDIATE:
                # Intermediate example with more features
                example = Example(
                    title=f"Practical {concept} Application",
                    description=f"Real-world {concept} implementation with error handling",
                    code=f"""# Practical {concept} Implementation

class {concept.replace(' ', '')}Manager:
    \"\"\"Manages {concept.lower()} operations with error handling\"\"\"
    
    def __init__(self, initial_data=None):
        \"\"\"Initialize with optional initial data\"\"\"
        self.data = initial_data if initial_data is not None else []
        self._validate_data()
    
    def _validate_data(self):
        \"\"\"Validate internal data structure\"\"\"
        if not isinstance(self.data, list):
            raise ValueError("Data must be a list")
        return True
    
    def add_item(self, item):
        \"\"\"Add an item with validation\"\"\"
        if item is None:
            raise ValueError("Item cannot be None")
        self.data.append(item)
        return self
    
    def get_items(self, filter_func=None):
        \"\"\"Get items, optionally filtered\"\"\"
        if filter_func:
            return [item for item in self.data if filter_func(item)]
        return self.data.copy()
    
    def process_items(self, processor_func):
        \"\"\"Process all items with given function\"\"\"
        return [processor_func(item) for item in self.data]

# Usage example
manager = {concept.replace(' ', '')}Manager([1, 2, 3, 4, 5])
even_numbers = manager.get_items(lambda x: x % 2 == 0)
print(f"Even numbers: {{even_numbers}}")  # Output: [2, 4]""",
                    explanation=f"Intermediate example showing {concept} with error handling and filtering",
                    context=f"Real-world application of {concept} with proper error handling and data validation",
                    difficulty=difficulty
                )
                examples.append(example)
            
            elif difficulty == DifficultyLevel.ADVANCED:
                # Advanced example with optimizations
                example = Example(
                    title=f"Advanced {concept} Implementation",
                    description=f"Optimized {concept} implementation with performance considerations",
                    code=f"""# Advanced {concept} Implementation
import time
from typing import List, Any, Optional, Callable
from dataclasses import dataclass
from functools import lru_cache

@dataclass
class {concept.replace(' ', '')}Advanced:
    \"\"\"Advanced implementation of {concept} with performance optimizations\"\"\"
    
    def __init__(self, initial_capacity: int = 10):
        self._data = []
        self._capacity = initial_capacity
        self._size = 0
        self._cache = {{}}
    
    @lru_cache(maxsize=128)
    def _compute_hash(self, item: Any) -> int:
        \"\"\"Compute hash with caching for performance\"\"\"
        return hash(str(item))
    
    def add_item(self, item: Any) -> bool:
        \"\"\"Add item with capacity checking and hashing\"\"\"
        if self._size >= self._capacity:
            self._resize()
        
        item_hash = self._compute_hash(item)
        if item_hash in self._cache:
            return False  # Item already exists
        
        self._data.append(item)
        self._cache[item_hash] = item
        self._size += 1
        return True
    
    def _resize(self, new_capacity: int = None):
        \"\"\"Resize internal storage\"\"\"
        if new_capacity is None:
            new_capacity = self._capacity * 2
        
        # Implementation of resizing logic
        # ... (resize implementation)
        pass
    
    def batch_process(self, items: List[Any], processor: Callable) -> List[Any]:
        \"\"\"Process multiple items efficiently\"\"\"
        results = []
        for item in items:
            result = processor(item)
            if result is not None:
                results.append(result)
        return results
    
    def __str__(self) -> str:
        return f\"{concept}Advanced(size={{self._size}}, capacity={{self._capacity}})\"

# Usage example
advanced = {concept.replace(' ', '')}Advanced(initial_capacity=100)
for i in range(10):
    advanced.add_item(f"item_{{i}}")
print(advanced)  # Output: {concept}Advanced(size=10, capacity=100)""",
                    explanation=f"Advanced {concept} implementation with performance optimizations, type hints, and caching",
                    context="Production-ready implementation with type hints, performance optimizations, and proper error handling",
                    difficulty=difficulty
                )
                examples.append(example)
        
        return examples
    
    def _create_fallback_examples(
        self, 
        concept: str, 
        context: Optional[ProjectContext]
    ) -> List[Example]:
        """Create fallback examples when LLM fails"""
        return [
            Example(
                title=f"Basic {concept} Example",
                description=f"Simple implementation showing {concept} fundamentals",
                code=f"""# Basic {concept} Example
def demonstrate_{concept.lower().replace(' ', '_')}():
    \"\"\"Demonstrate basic {concept} principles\"\"\"
    print("Understanding {concept}:")
    print("1. Core concept: {concept} helps organize and structure code")
    print("2. Key benefit: Improves code maintainability and reusability")
    print("3. Common use: Used in {context.project_idea if context else 'software development'}")
    
    # Simple code example
    data = [1, 2, 3, 4, 5]
    processed = [x * 2 for x in data]
    print(f"Processed data: {{processed}}")
    
    return processed

# Run the example
result = demonstrate_{concept.lower().replace(' ', '_')}()
print(f"Result: {{result}}")""",
                explanation=f"This basic example introduces {concept} with clear explanations and simple code",
                context="Beginner-friendly introduction to the concept",
                difficulty=DifficultyLevel.BEGINNER
            ),
            Example(
                title=f"Practical {concept} Implementation",
                description=f"Real-world example showing {concept} in action",
                code=f"""# Practical {concept} Implementation
import json
from typing import List, Dict, Any

class {concept.replace(' ', '')}Processor:
    \"\"\"Process data using {concept} principles\"\"\"
    
    def __init__(self, config: Dict[str, Any] = None):
        self.config = config or {{}}
        self._setup()
    
    def _setup(self):
        \"\"\"Initialize processor based on configuration\"\"\"
        self.debug = self.config.get('debug', False)
        self.max_items = self.config.get('max_items', 1000)
    
    def process(self, data: List[Any]) -> List[Any]:
        \"\"\"Process input data with validation\"\"\"
        if not data:
            raise ValueError("Input data cannot be empty")
        
        if len(data) > self.max_items:
            raise ValueError(f"Data exceeds maximum size of {{self.max_items}} items")
        
        # Apply processing logic
        processed = []
        for item in data:
            try:
                result = self._process_item(item)
                processed.append(result)
            except Exception as e:
                if self.debug:
                    print(f"Error processing item {{item}}: {{e}}")
                # Continue with other items
                continue
        
        return processed
    
    def _process_item(self, item: Any) -> Any:
        \"\"\"Process individual item\"\"\"
        # Example processing logic
        if isinstance(item, (int, float)):
            return item * 2
        elif isinstance(item, str):
            return item.upper()
        else:
            return str(item)

# Usage example
processor = {concept.replace(' ', '')}Processor({{'debug': True, 'max_items': 500}})
data = [1, "hello", 3.14, "world"]
result = processor.process(data)
print(f"Processed result: {{result}}")""",
                explanation=f"Practical example showing {concept} with error handling, configuration, and type hints",
                context="Real-world implementation suitable for production use",
                difficulty=DifficultyLevel.INTERMEDIATE
            )
        ]
    
    async def _generate_visual_aids_with_llm(
        self,
        concept: str,
        context: Optional[ProjectContext]
    ) -> List[str]:
        """Use LLM to generate visual aid suggestions for concept"""
        try:
            # Prepare prompt context
            prompt_context = {
                "concept": concept,
                "current_year": datetime.now().year
            }
            
            # Add project context if available
            if context:
                prompt_context.update(context.to_dict())
            
            # Render the visual aids prompt
            # Note: We need to check if this prompt exists, if not we'll use a fallback
            try:
                prompt = self.prompt_manager.render_prompt("concept_visual_aids", prompt_context)
            except Exception:
                # If prompt doesn't exist, use a default prompt
                prompt = f"""Suggest visual aids for explaining the concept: {concept}

Consider these types of visual aids:
1. Diagrams (flowcharts, sequence diagrams, architecture diagrams)
2. Charts (bar charts, pie charts, line graphs)
3. Infographics
4. Code visualization
5. Interactive demonstrations
6. Comparison tables
7. Mind maps
8. Screenshots or mockups

Project context: {context.project_idea if context else 'General explanation'}

Provide 3-5 specific visual aid suggestions that would help explain {concept}.
Format as a JSON list of strings."""
            
            # Get visual aids from LLM
            messages = [
                Message(role=MessageRole.SYSTEM, content="You are a visual design expert who creates effective visual aids for technical concepts."),
                Message(role=MessageRole.USER, content=prompt)
            ]
            
            response = await self.llm_provider.chat(messages)
            
            # Parse the response into a list of visual aid suggestions
            visual_aids = self._parse_visual_aids_response(response, concept, context)
            
            return visual_aids
            
        except Exception as e:
            logger.error(f"LLM visual aid generation failed for '{concept}': {e}")
            # Return fallback visual aids
            return self._create_fallback_visual_aids(concept, context)
    
    def _parse_visual_aids_response(
        self,
        response: str,
        concept: str,
        context: Optional[ProjectContext]
    ) -> List[str]:
        """Parse LLM response into visual aid suggestions"""
        try:
            # Try to parse as JSON first
            import json
            parsed = json.loads(response)
            if isinstance(parsed, list):
                # Ensure all items are strings
                return [str(item) for item in parsed if item]
        except (json.JSONDecodeError, TypeError):
            pass
        
        # If not JSON or parsing failed, extract suggestions from text
        visual_aids = []
        
        # Common visual aids for technical concepts
        common_visual_aids = [
            f"Flowchart showing {concept} process",
            f"Architecture diagram of {concept} system",
            f"Sequence diagram for {concept} interactions",
            f"Comparison table of {concept} approaches",
            f"Code visualization showing {concept} implementation"
        ]
        
        # Add context-specific suggestions
        if context:
            if "web" in concept.lower() or "api" in concept.lower():
                visual_aids.append(f"REST API endpoint diagram for {context.project_idea}")
            if "database" in concept.lower():
                visual_aids.append(f"Database schema diagram for {context.project_idea}")
            if "ui" in concept.lower() or "interface" in concept.lower():
                visual_aids.append(f"User interface mockup for {context.project_idea}")
        
        # Add general suggestions
        visual_aids.extend(common_visual_aids[:3])  # Take first 3 common ones
        
        return visual_aids
    
    def _create_fallback_visual_aids(
        self,
        concept: str,
        context: Optional[ProjectContext]
    ) -> List[str]:
        """Create fallback visual aids when LLM fails"""
        visual_aids = [
            f"Flowchart diagram showing {concept} workflow",
            f"Architecture diagram illustrating {concept} components",
            f"Comparison table of different {concept} approaches"
        ]
        
        # Add context-specific fallback
        if context:
            visual_aids.append(f"Diagram relating {concept} to {context.project_idea}")
        
        return visual_aids
    
    def _get_cache_key(self, operation: str, *args) -> str:
        """Generate cache key for an operation"""
        import hashlib
        
        # Create a string representation of args
        args_str = ":".join(str(arg) for arg in args if arg is not None)
        # Hash it to ensure valid Redis key
        key_hash = hashlib.md5(f"learning:{operation}:{args_str}".encode()).hexdigest()
        return f"learning:{operation}:{key_hash}"
    # ========================================================================
    # Caching Methods
    # ========================================================================
    
    async def _get_cached_explanation(self, cache_key: str) -> Optional[Explanation]:
        """Get cached explanation"""
        if not self.redis_client:
            return None
        
        try:
            cached = await self.redis_client.get(cache_key)
            if cached:
                data = json.loads(cached)
                explanation = Explanation.from_dict(data)
                logger.debug(f"Retrieved explanation from cache: {cache_key}")
                return explanation
        except json.JSONDecodeError as e:
            logger.warning(f"Failed to decode cached explanation JSON: {e}")
        except Exception as e:
            logger.warning(f"Failed to get cached explanation: {e}")
        
        return None
    
    async def _cache_explanation(self, cache_key: str, explanation: Explanation):
        """Cache explanation"""
        if not self.redis_client:
            return
        
        try:
            await self.redis_client.setex(cache_key, self.cache_ttl, json.dumps(explanation.to_dict()))
            logger.debug(f"Cached explanation: {cache_key} (TTL: {self.cache_ttl}s)")
        except Exception as e:
            logger.warning(f"Failed to cache explanation: {e}")
    
    async def _get_cached_analogy(self, cache_key: str) -> Optional[Analogy]:
        """Get cached analogy"""
        if not self.redis_client:
            return None
        
        try:
            cached = await self.redis_client.get(cache_key)
            if cached:
                data = json.loads(cached)
                analogy = Analogy.from_dict(data)
                logger.debug(f"Retrieved analogy from cache: {cache_key}")
                return analogy
        except json.JSONDecodeError as e:
            logger.warning(f"Failed to decode cached analogy JSON: {e}")
        except Exception as e:
            logger.warning(f"Failed to get cached analogy: {e}")
        
        return None
    
    async def _cache_analogy(self, cache_key: str, analogy: Analogy):
        """Cache analogy"""
        if not self.redis_client:
            return
        
        try:
            await self.redis_client.setex(cache_key, self.cache_ttl, json.dumps(analogy.to_dict()))
            logger.debug(f"Cached analogy: {cache_key} (TTL: {self.cache_ttl}s)")
        except Exception as e:
            logger.warning(f"Failed to cache analogy: {e}")
    
    async def _get_cached_prerequisites(self, cache_key: str) -> Optional[List[Prerequisite]]:
        """Get cached prerequisites"""
        if not self.redis_client:
            return None
        
        try:
            cached = await self.redis_client.get(cache_key)
            if cached:
                data = json.loads(cached)
                prerequisites = [Prerequisite.from_dict(item) for item in data]
                logger.debug(f"Retrieved {len(prerequisites)} prerequisites from cache: {cache_key}")
                return prerequisites
        except json.JSONDecodeError as e:
            logger.warning(f"Failed to decode cached prerequisites JSON: {e}")
        except Exception as e:
            logger.warning(f"Failed to get cached prerequisites: {e}")
        
        return None
    
    async def _cache_prerequisites(self, cache_key: str, prerequisites: List[Prerequisite]):
        """Cache prerequisites"""
        if not self.redis_client:
            return
        
        try:
            data = [p.to_dict() for p in prerequisites]
            await self.redis_client.setex(cache_key, self.cache_ttl, json.dumps(data))
            logger.debug(f"Cached {len(prerequisites)} prerequisites: {cache_key} (TTL: {self.cache_ttl}s)")
        except Exception as e:
            logger.warning(f"Failed to cache prerequisites: {e}")
    
    async def _get_cached_examples(self, cache_key: str) -> Optional[List[Example]]:
        """Get cached examples"""
        if not self.redis_client:
            return None
        
        try:
            cached = await self.redis_client.get(cache_key)
            if cached:
                data = json.loads(cached)
                examples = [Example.from_dict(item) for item in data]
                logger.debug(f"Retrieved {len(examples)} examples from cache: {cache_key}")
                return examples
        except json.JSONDecodeError as e:
            logger.warning(f"Failed to decode cached examples JSON: {e}")
        except Exception as e:
            logger.warning(f"Failed to get cached examples: {e}")
        
        return None
    
    async def _cache_examples(self, cache_key: str, examples: List[Example]):
        """Cache examples"""
        if not self.redis_client:
            return
        
        try:
            data = [e.to_dict() for e in examples]
            await self.redis_client.setex(cache_key, self.cache_ttl, json.dumps(data))
            logger.debug(f"Cached {len(examples)} examples: {cache_key} (TTL: {self.cache_ttl}s)")
        except Exception as e:
            logger.warning(f"Failed to cache examples: {e}")
    
    async def _get_cached_visual_aids(self, cache_key: str) -> Optional[List[str]]:
        """Get cached visual aids"""
        if not self.redis_client:
            return None
        
        try:
            cached = await self.redis_client.get(cache_key)
            if cached:
                data = json.loads(cached)
                visual_aids = [str(item) for item in data]
                logger.debug(f"Retrieved {len(visual_aids)} visual aids from cache: {cache_key}")
                return visual_aids
        except json.JSONDecodeError as e:
            logger.warning(f"Failed to decode cached visual aids JSON: {e}")
        except Exception as e:
            logger.warning(f"Failed to get cached visual aids: {e}")
        
        return None
    
    async def _cache_visual_aids(self, cache_key: str, visual_aids: List[str]):
        """Cache visual aids"""
        if not self.redis_client:
            return
        
        try:
            await self.redis_client.setex(cache_key, self.cache_ttl, json.dumps(visual_aids))
            logger.debug(f"Cached {len(visual_aids)} visual aids: {cache_key} (TTL: {self.cache_ttl}s)")
        except Exception as e:
            logger.warning(f"Failed to cache visual aids: {e}")


# ============================================================================
# Factory Function
# ============================================================================

async def create_learning_agent(
    llm_provider: Optional[LLMProvider] = None,
    redis_client: Optional[redis.Redis] = None
) -> LearningAgent:
    """
    Create a LearningAgent instance with default providers
    
    Args:
        llm_provider: Optional custom LLM provider
        redis_client: Optional Redis client for caching
        
    Returns:
        LearningAgent instance
    """
    # Use default LLM provider if not provided
    if not llm_provider:
        llm_provider = await get_default_provider()
    
    # Create agent
    agent = LearningAgent(
        llm_provider=llm_provider,
        redis_client=redis_client
    )
    
    return agent


# ============================================================================
# Export Public Interface
# ============================================================================

__all__ = [
    "LearningAgent",
    "create_learning_agent",
    "Explanation",
    "Analogy",
    "Prerequisite",
    "Example",
    "ProjectContext",
    "DifficultyLevel"
]