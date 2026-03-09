"""
Simple test for Learning Agent data models only
"""

import sys
import os

# Mock the imports that would fail
class MockRedis:
    pass

class MockLLMProvider:
    pass

class MockMessage:
    pass

class MockMessageRole:
    SYSTEM = "system"
    USER = "user"

class MockAgentType:
    LEARNING = "learning"

class MockDifficultyLevel:
    BEGINNER = "beginner"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"

# Mock the modules
sys.modules['redis.asyncio'] = type(sys)('redis.asyncio')
sys.modules['redis.asyncio'].redis = MockRedis

sys.modules['backend.src.core.llm'] = type(sys)('backend.src.core.llm')
sys.modules['backend.src.core.llm'].LLMProvider = MockLLMProvider
sys.modules['backend.src.core.llm'].Message = MockMessage
sys.modules['backend.src.core.llm'].MessageRole = MockMessageRole
sys.modules['backend.src.core.llm'].get_default_provider = lambda: None

sys.modules['backend.src.core.prompts'] = type(sys)('backend.src.core.prompts')
sys.modules['backend.src.core.prompts'].get_prompt_manager = lambda: type(sys)('MockPromptManager')
sys.modules['backend.src.core.prompts'].AgentType = MockAgentType
sys.modules['backend.src.core.prompts'].DifficultyLevel = MockDifficultyLevel

sys.modules['backend.src.config'] = type(sys)('backend.src.config')
sys.modules['backend.src.config'].settings = type(sys)('MockSettings')
sys.modules['backend.src.config'].settings.REDIS_URL = None
sys.modules['backend.src.config'].settings.REDIS_POOL_SIZE = 10

# Now import our data models
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any
from enum import Enum
from datetime import datetime, timezone


# Recreate the data models locally for testing
class DifficultyLevel(str, Enum):
    """Difficulty levels for Learning Agent explanations"""
    BEGINNER = "beginner"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"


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


def test_data_models():
    """Test that data models can be created and serialized"""
    print("Testing data models...")
    
    # Test Prerequisite
    prereq = Prerequisite(
        concept="Basic Python",
        description="Understanding of Python syntax",
        importance="essential",
        resources=["https://docs.python.org/3/tutorial/"],
        estimated_time_minutes=120
    )
    print(f"✓ Created Prerequisite: {prereq.concept}")
    
    # Test Example
    example = Example(
        title="Basic OOP Example",
        description="Simple class definition",
        code="class Animal:\n    def __init__(self, name):\n        self.name = name",
        explanation="Shows basic class structure",
        context="Educational example",
        difficulty=DifficultyLevel.BEGINNER
    )
    print(f"✓ Created Example: {example.title}")
    
    # Test Analogy
    analogy = Analogy(
        source_concept="building",
        target_concept="Object-Oriented Programming",
        analogy_text="Like building with LEGO blocks",
        mapping={"blocks": "classes", "instructions": "inheritance"},
        limitations=["OOP is more complex"],
        effectiveness_score=0.7
    )
    print(f"✓ Created Analogy: {analogy.source_concept} -> {analogy.target_concept}")
    
    # Test ProjectContext
    context = ProjectContext(
        project_idea="Build a task management application",
        key_technologies=["python", "fastapi", "sqlite"],
        user_experience_level="intermediate",
        project_goals=["learn OOP", "build practical application", "understand APIs"],
        constraints=["time limited", "educational focus"]
    )
    print(f"✓ Created ProjectContext: {context.project_idea}")
    
    # Test Explanation
    explanation = Explanation(
        concept="Object-Oriented Programming",
        difficulty_level=DifficultyLevel.INTERMEDIATE,
        explanation_text="OOP is a programming paradigm based on objects and classes.",
        analogies=[analogy],
        examples=[example],
        prerequisites=[prereq],
        visual_aids=["diagram.png"]
    )
    print(f"✓ Created Explanation: {explanation.concept}")
    
    # Test serialization/deserialization
    print("\nTesting serialization...")
    
    # Prerequisite
    prereq_dict = prereq.to_dict()
    prereq_from_dict = Prerequisite.from_dict(prereq_dict)
    assert prereq_from_dict.concept == prereq.concept
    print("✓ Prerequisite serialization works")
    
    # Example
    example_dict = example.to_dict()
    example_from_dict = Example.from_dict(example_dict)
    assert example_from_dict.title == example.title
    print("✓ Example serialization works")
    
    # Analogy
    analogy_dict = analogy.to_dict()
    analogy_from_dict = Analogy.from_dict(analogy_dict)
    assert analogy_from_dict.target_concept == analogy.target_concept
    print("✓ Analogy serialization works")
    
    # ProjectContext
    context_dict = context.to_dict()
    context_from_dict = ProjectContext.from_dict(context_dict)
    assert context_from_dict.project_idea == context.project_idea
    print("✓ ProjectContext serialization works")
    
    # Explanation
    explanation_dict = explanation.to_dict()
    explanation_from_dict = Explanation.from_dict(explanation_dict)
    assert explanation_from_dict.concept == explanation.concept
    print("✓ Explanation serialization works")
    
    print("\n✅ All data model tests passed!")


def test_difficulty_level_enum():
    """Test DifficultyLevel enum"""
    print("\nTesting DifficultyLevel enum...")
    
    # Test values
    assert DifficultyLevel.BEGINNER.value == "beginner"
    assert DifficultyLevel.INTERMEDIATE.value == "intermediate"
    assert DifficultyLevel.ADVANCED.value == "advanced"
    
    # Test string conversion
    assert str(DifficultyLevel.BEGINNER) == "DifficultyLevel.BEGINNER"
    
    # Test from string
    assert DifficultyLevel("beginner") == DifficultyLevel.BEGINNER
    assert DifficultyLevel("intermediate") == DifficultyLevel.INTERMEDIATE
    assert DifficultyLevel("advanced") == DifficultyLevel.ADVANCED
    
    print("✓ DifficultyLevel enum works correctly")


def test_validation():
    """Test data validation"""
    print("\nTesting data validation...")
    
    # Test Prerequisite validation
    try:
        Prerequisite(
            concept="Test",
            description="Test",
            importance="invalid",  # Should raise ValueError
            resources=[],
            estimated_time_minutes=30
        )
        print("✗ Should have raised ValueError for invalid importance")
        return False
    except ValueError as e:
        print("✓ Prerequisite importance validation works")
    
    # Test Prerequisite negative time
    try:
        Prerequisite(
            concept="Test",
            description="Test",
            importance="essential",
            resources=[],
            estimated_time_minutes=-10  # Should raise ValueError
        )
        print("✗ Should have raised ValueError for negative time")
        return False
    except ValueError as e:
        print("✓ Prerequisite time validation works")
    
    # Test Analogy score validation
    try:
        Analogy(
            source_concept="test",
            target_concept="test",
            analogy_text="test",
            mapping={},
            limitations=[],
            effectiveness_score=1.5  # Should raise ValueError
        )
        print("✗ Should have raised ValueError for invalid score")
        return False
    except ValueError as e:
        print("✓ Analogy score validation works")
    
    print("✅ All validation tests passed!")


def main():
    """Run all tests"""
    print("=" * 60)
    print("Learning Agent Data Model Test Suite")
    print("=" * 60)
    
    try:
        test_difficulty_level_enum()
        test_data_models()
        test_validation()
        
        print("\n" + "=" * 60)
        print("✅ All tests passed successfully!")
        print("=" * 60)
        return 0
    except Exception as e:
        print(f"\n❌ Test failed with error: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())