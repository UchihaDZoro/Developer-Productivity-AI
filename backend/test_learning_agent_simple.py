"""
Simple test for Learning Agent to verify basic functionality
"""

import asyncio
import sys
import os

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from agents.learning_agent import (
    Explanation,
    Analogy,
    Prerequisite,
    Example,
    ProjectContext,
    DifficultyLevel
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
    print("Learning Agent Simple Test Suite")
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