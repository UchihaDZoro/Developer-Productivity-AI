"""
Unit tests for Learning Agent

Tests specific examples and edge cases for the Learning Agent implementation.
"""

import pytest
import asyncio
import json
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

from backend.src.agents.learning_agent import (
    LearningAgent,
    create_learning_agent,
    Explanation,
    Analogy,
    Prerequisite,
    Example,
    ProjectContext,
    DifficultyLevel
)

# Test data
SAMPLE_CONCEPT = "Object-Oriented Programming"
SAMPLE_CONTEXT = ProjectContext(
    project_idea="Build a task management application",
    key_technologies=["python", "fastapi", "sqlite"],
    user_experience_level="intermediate",
    project_goals=["learn OOP", "build practical application", "understand APIs"],
    constraints=["time limited", "educational focus"]
)


class TestLearningAgent:
    """Test suite for Learning Agent"""
    
    @pytest.fixture
    def mock_llm_provider(self):
        """Create a mock LLM provider"""
        mock = AsyncMock()
        # Mock response for explanation
        mock.chat.return_value = """
        Object-Oriented Programming (OOP) is a programming paradigm based on the concept of "objects".
        
        Key concepts:
        - Classes: Blueprints for objects
        - Objects: Instances of classes
        - Inheritance: Reusing code from parent classes
        - Polymorphism: Using a single interface for different types
        - Encapsulation: Bundling data with methods
        
        This is essential for building modular, maintainable software.
        """
        return mock
    
    @pytest.fixture
    def learning_agent(self, mock_llm_provider):
        """Create a LearningAgent instance with mock dependencies"""
        return LearningAgent(
            llm_provider=mock_llm_provider,
            redis_client=None  # Disable caching for tests
        )
    
    @pytest.mark.asyncio
    async def test_explain_concept_basic(self, learning_agent):
        """Test basic concept explanation"""
        # Act
        explanation = await learning_agent.explain_concept(
            concept=SAMPLE_CONCEPT,
            level=DifficultyLevel.BEGINNER,
            context=SAMPLE_CONTEXT
        )
        
        # Assert
        assert isinstance(explanation, Explanation)
        assert explanation.concept == SAMPLE_CONCEPT
        assert explanation.difficulty_level == DifficultyLevel.BEGINNER
        assert len(explanation.explanation_text) > 0
        # Should have some analogies, examples, and prerequisites (even if mock)
        assert isinstance(explanation.analogies, list)
        assert isinstance(explanation.examples, list)
        assert isinstance(explanation.prerequisites, list)
    
    @pytest.mark.asyncio
    async def test_explain_concept_different_levels(self, learning_agent):
        """Test concept explanation at different difficulty levels"""
        # Test beginner level
        beginner_explanation = await learning_agent.explain_concept(
            concept=SAMPLE_CONCEPT,
            level=DifficultyLevel.BEGINNER,
            context=None
        )
        assert beginner_explanation.difficulty_level == DifficultyLevel.BEGINNER
        
        # Test intermediate level
        intermediate_explanation = await learning_agent.explain_concept(
            concept=SAMPLE_CONCEPT,
            level=DifficultyLevel.INTERMEDIATE,
            context=None
        )
        assert intermediate_explanation.difficulty_level == DifficultyLevel.INTERMEDIATE
        
        # Test advanced level
        advanced_explanation = await learning_agent.explain_concept(
            concept=SAMPLE_CONCEPT,
            level=DifficultyLevel.ADVANCED,
            context=None
        )
        assert advanced_explanation.difficulty_level == DifficultyLevel.ADVANCED
    
    @pytest.mark.asyncio
    async def test_explain_concept_empty_concept(self, learning_agent):
        """Test that empty concept raises ValueError"""
        with pytest.raises(ValueError, match="Concept cannot be empty"):
            await learning_agent.explain_concept(
                concept="",
                level=DifficultyLevel.BEGINNER,
                context=None
            )
        
        with pytest.raises(ValueError, match="Concept cannot be empty"):
            await learning_agent.explain_concept(
                concept="   ",
                level=DifficultyLevel.BEGINNER,
                context=None
            )
    
    @pytest.mark.asyncio
    async def test_create_analogy(self, learning_agent):
        """Test analogy creation"""
        # Act
        analogy = await learning_agent.create_analogy(
            concept=SAMPLE_CONCEPT,
            context=SAMPLE_CONTEXT
        )
        
        # Assert
        assert isinstance(analogy, Analogy)
        assert analogy.target_concept == SAMPLE_CONCEPT
        assert len(analogy.analogy_text) > 0
        assert isinstance(analogy.mapping, dict)
        assert isinstance(analogy.limitations, list)
        assert 0.0 <= analogy.effectiveness_score <= 1.0
    
    @pytest.mark.asyncio
    async def test_create_analogy_empty_concept(self, learning_agent):
        """Test that empty concept raises ValueError for analogy"""
        with pytest.raises(ValueError, match="Concept cannot be empty"):
            await learning_agent.create_analogy(concept="", context=None)
    
    @pytest.mark.asyncio
    async def test_identify_prerequisites(self, learning_agent):
        """Test prerequisite identification"""
        # Act
        prerequisites = await learning_agent.identify_prerequisites(SAMPLE_CONCEPT)
        
        # Assert
        assert isinstance(prerequisites, list)
        assert len(prerequisites) > 0
        
        for prerequisite in prerequisites:
            assert isinstance(prerequisite, Prerequisite)
            assert len(prerequisite.concept) > 0
            assert len(prerequisite.description) > 0
            assert prerequisite.importance in ["essential", "helpful", "optional"]
            assert isinstance(prerequisite.resources, list)
            assert prerequisite.estimated_time_minutes >= 0
    
    @pytest.mark.asyncio
    async def test_identify_prerequisites_empty_concept(self, learning_agent):
        """Test that empty concept raises ValueError for prerequisites"""
        with pytest.raises(ValueError, match="Concept cannot be empty"):
            await learning_agent.identify_prerequisites("")
    
    @pytest.mark.asyncio
    async def test_generate_examples(self, learning_agent):
        """Test example generation"""
        # Act
        examples = await learning_agent.generate_examples(
            concept=SAMPLE_CONCEPT,
            context=SAMPLE_CONTEXT
        )
        
        # Assert
        assert isinstance(examples, list)
        assert len(examples) > 0
        
        for example in examples:
            assert isinstance(example, Example)
            assert len(example.title) > 0
            assert len(example.description) > 0
            assert isinstance(example.difficulty, DifficultyLevel)
    
    @pytest.mark.asyncio
    async def test_generate_examples_empty_concept(self, learning_agent):
        """Test that empty concept raises ValueError for examples"""
        with pytest.raises(ValueError, match="Concept cannot be empty"):
            await learning_agent.generate_examples(concept="", context=None)
    
    @pytest.mark.asyncio
    async def test_suggest_visual_aids(self, learning_agent):
        """Test visual aid suggestion"""
        # Act
        visual_aids = await learning_agent.suggest_visual_aids(
            concept=SAMPLE_CONCEPT,
            context=SAMPLE_CONTEXT
        )
        
        # Assert
        assert isinstance(visual_aids, list)
        assert len(visual_aids) > 0
        
        for visual_aid in visual_aids:
            assert isinstance(visual_aid, str)
            assert len(visual_aid) > 0
    
    @pytest.mark.asyncio
    async def test_suggest_visual_aids_empty_concept(self, learning_agent):
        """Test that empty concept raises ValueError for visual aids"""
        with pytest.raises(ValueError, match="Concept cannot be empty"):
            await learning_agent.suggest_visual_aids(concept="", context=None)
    
    @pytest.mark.asyncio
    async def test_create_learning_agent_factory(self, mock_llm_provider):
        """Test factory function for creating learning agent"""
        # Act
        agent = await create_learning_agent(llm_provider=mock_llm_provider)
        
        # Assert
        assert isinstance(agent, LearningAgent)
        assert agent.llm_provider == mock_llm_provider
    
    @pytest.mark.asyncio
    async def test_explanation_serialization(self):
        """Test Explanation serialization and deserialization"""
        # Create a sample explanation
        original = Explanation(
            concept=SAMPLE_CONCEPT,
            difficulty_level=DifficultyLevel.INTERMEDIATE,
            explanation_text="Test explanation text",
            analogies=[
                Analogy(
                    source_concept="building",
                    target_concept=SAMPLE_CONCEPT,
                    analogy_text="Like building with LEGO blocks",
                    mapping={"blocks": "classes", "instructions": "inheritance"},
                    limitations=["OOP is more complex"],
                    effectiveness_score=0.7
                )
            ],
            examples=[
                Example(
                    title="Basic OOP Example",
                    description="Simple class definition",
                    code="class Animal:\n    def __init__(self, name):\n        self.name = name",
                    explanation="Shows basic class structure",
                    context="Educational example",
                    difficulty=DifficultyLevel.BEGINNER
                )
            ],
            prerequisites=[
                Prerequisite(
                    concept="Basic Python",
                    description="Understanding of Python syntax",
                    importance="essential",
                    resources=["https://docs.python.org/3/tutorial/"],
                    estimated_time_minutes=120
                )
            ],
            visual_aids=["diagram.png"]
        )
        
        # Serialize
        serialized = original.to_dict()
        
        # Deserialize
        deserialized = Explanation.from_dict(serialized)
        
        # Verify round-trip
        assert deserialized.concept == original.concept
        assert deserialized.difficulty_level == original.difficulty_level
        assert deserialized.explanation_text == original.explanation_text
        assert len(deserialized.analogies) == len(original.analogies)
        assert len(deserialized.examples) == len(original.examples)
        assert len(deserialized.prerequisites) == len(original.prerequisites)
        assert deserialized.visual_aids == original.visual_aids
    
    @pytest.mark.asyncio
    async def test_project_context_serialization(self):
        """Test ProjectContext serialization and deserialization"""
        # Create original context
        original = SAMPLE_CONTEXT
        
        # Serialize
        serialized = original.to_dict()
        
        # Deserialize
        deserialized = ProjectContext.from_dict(serialized)
        
        # Verify round-trip
        assert deserialized.project_idea == original.project_idea
        assert deserialized.key_technologies == original.key_technologies
        assert deserialized.user_experience_level == original.user_experience_level
        assert deserialized.project_goals == original.project_goals
        assert deserialized.constraints == original.constraints


if __name__ == "__main__":
    pytest.main([__file__, "-v"])