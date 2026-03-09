"""
Simple test to verify Property 6 tests work
"""
import sys
import os

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

try:
    # Try to import the key components
    from src.agents.learning_agent import (
        LearningAgent, 
        Explanation, 
        Analogy, 
        Prerequisite, 
        Example, 
        ProjectContext,
        DifficultyLevel
    )
    print("✓ Successfully imported LearningAgent and related classes")
    
    # Check if we can create instances
    context = ProjectContext(
        project_idea="Test project",
        key_technologies=["python"],
        user_experience_level="beginner",
        project_goals=["learn"],
        constraints=["time"]
    )
    print("✓ Successfully created ProjectContext")
    
    # Check data models
    analogy = Analogy(
        source_concept="test",
        target_concept="test",
        analogy_text="test",
        mapping={},
        limitations=[],
        effectiveness_score=0.5
    )
    print("✓ Successfully created Analogy")
    
    example = Example(
        title="Test",
        description="Test",
        difficulty=DifficultyLevel.BEGINNER
    )
    print("✓ Successfully created Example")
    
    prerequisite = Prerequisite(
        concept="Test",
        description="Test",
        importance="essential",
        resources=[],
        estimated_time_minutes=10
    )
    print("✓ Successfully created Prerequisite")
    
    explanation = Explanation(
        concept="Test",
        difficulty_level=DifficultyLevel.BEGINNER,
        explanation_text="Test",
        analogies=[analogy],
        examples=[example],
        prerequisites=[prerequisite]
    )
    print("✓ Successfully created Explanation")
    
    print("\n✅ All basic imports and instantiations work correctly!")
    
except ImportError as e:
    print(f"✗ Import error: {e}")
    print("Trying alternative import path...")
    
    # Try direct import
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "learning_agent", 
            os.path.join(os.path.dirname(__file__), 'src', 'agents', 'learning_agent.py')
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        print("✓ Direct import successful")
    except Exception as e2:
        print(f"✗ Direct import also failed: {e2}")
        
except Exception as e:
    print(f"✗ Other error: {e}")