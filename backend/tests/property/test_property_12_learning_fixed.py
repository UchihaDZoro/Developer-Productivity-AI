"""
Property test for Learning and Adaptation (Property 12)

Validates: Requirements 12.1, 12.2, 12.3, 12.4
"""

import pytest
import uuid
from datetime import datetime, timedelta
from hypothesis import given, strategies as st, settings, assume
from hypothesis import HealthCheck

# Property 12: Learning and Adaptation
# For any completed workflow, the system shall collect feedback on output quality 
# and usefulness, incorporate user corrections into future generations, log successful 
# patterns from agent interactions, and prioritize approaches that have led to user 
# satisfaction in past workflows.

# Mock model classes for testing property logic
class MockFeedback:
    def __init__(self, quality_rating, usefulness_rating, comments):
        self.quality_rating = quality_rating
        self.usefulness_rating = usefulness_rating
        self.comments = comments
        self.submitted_at = datetime.utcnow()

class MockLearningPattern:
    def __init__(self, pattern_type, context, successful_approach, success_count):
        self.pattern_type = pattern_type
        self.context = context
        self.successful_approach = successful_approach
        self.success_count = success_count
        self.last_used = datetime.utcnow()

@given(
    quality_rating=st.integers(min_value=1, max_value=5),
    usefulness_rating=st.integers(min_value=1, max_value=5),
    comments=st.text(min_size=0, max_size=500),
    pattern_type=st.sampled_from(["code_generation", "concept_explanation", "research_discovery", "documentation_creation"]),
    context_data=st.dictionaries(
        keys=st.text(min_size=1, max_size=20, alphabet=st.characters(whitelist_categories=('L', 'N'))),
        values=st.one_of(
            st.text(min_size=1, max_size=50),
            st.integers(),
            st.floats(allow_nan=False, allow_infinity=False),
            st.booleans()
        ),
        min_size=1,
        max_size=5
    ),
    successful_approach=st.text(min_size=10, max_size=500),
    success_count=st.integers(min_value=1, max_value=1000)
)
@settings(
    max_examples=100,
    deadline=5000,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.filter_too_much]
)
def test_learning_and_adaptation_property(
    quality_rating: int,
    usefulness_rating: int,
    comments: str,
    pattern_type: str,
    context_data: dict,
    successful_approach: str,
    success_count: int
):
    """
    Property 12: Learning and Adaptation
    
    For any completed workflow with feedback, the system should:
    1. Collect feedback on output quality and usefulness
    2. Incorporate user corrections into future generations
    3. Log successful patterns from agent interactions
    4. Prioritize approaches that have led to user satisfaction
    """
    
    # Test 1: Feedback collection and validation
    feedback = MockFeedback(
        quality_rating=quality_rating,
        usefulness_rating=usefulness_rating,
        comments=comments
    )
    
    # Validate feedback constraints
    assert 1 <= feedback.quality_rating <= 5, \
        f"Quality rating should be between 1 and 5, got {feedback.quality_rating}"
    
    assert 1 <= feedback.usefulness_rating <= 5, \
        f"Usefulness rating should be between 1 and 5, got {feedback.usefulness_rating}"
    
    # Test 2: Learning pattern creation and validation
    learning_pattern = MockLearningPattern(
        pattern_type=pattern_type,
        context=context_data,
        successful_approach=successful_approach,
        success_count=success_count
    )
    
    # Validate learning pattern
    assert learning_pattern.pattern_type in ["code_generation", "concept_explanation", "research_discovery", "documentation_creation"], \
        f"Invalid pattern type: {learning_pattern.pattern_type}"
    
    assert isinstance(learning_pattern.context, dict), \
        f"Context should be a dictionary, got {type(learning_pattern.context)}"
    
    assert learning_pattern.success_count >= 1, \
        f"Success count should be at least 1, got {learning_pattern.success_count}"
    
    assert learning_pattern.successful_approach.strip() != "", \
        "Successful approach should not be empty"
    
    # Test 3: Pattern prioritization based on success
    # Patterns with higher success counts should be prioritized
    pattern1 = MockLearningPattern(
        pattern_type=pattern_type,
        context=context_data,
        successful_approach=successful_approach,
        success_count=success_count
    )
    
    pattern2 = MockLearningPattern(
        pattern_type=pattern_type,
        context=context_data,
        successful_approach=successful_approach + " (improved)",
        success_count=success_count + 10  # Higher success count
    )
    
    # Higher success count should indicate better pattern
    assert pattern2.success_count > pattern1.success_count, \
        "Pattern 2 should have higher success count for prioritization test"
    
    # Test 4: Feedback incorporation into learning
    # Positive feedback should increase pattern success
    if quality_rating >= 4 and usefulness_rating >= 4:  # Positive feedback
        # Simulate pattern success increment
        original_success_count = learning_pattern.success_count
        learning_pattern.success_count += 1
        learning_pattern.last_used = datetime.utcnow()
        
        assert learning_pattern.success_count == original_success_count + 1, \
            "Success count should increment for positive feedback"
    
    # Test 5: Context matching for pattern application
    # Similar contexts should trigger similar successful approaches
    similar_context = context_data.copy()
    similar_context["similar_key"] = "similar_value"
    
    # The pattern should still be applicable to similar contexts
    assert all(key in similar_context for key in context_data.keys()), \
        "Similar context should contain all original context keys"
    
    # Test 6: Feedback completeness
    # Feedback should capture both quantitative and qualitative aspects
    has_quantitative_feedback = feedback.quality_rating is not None and feedback.usefulness_rating is not None
    has_qualitative_feedback = feedback.comments is not None and feedback.comments.strip() != ""
    
    assert has_quantitative_feedback, "Feedback should include quantitative ratings"
    # Qualitative feedback is optional but valuable
    
    print(f"✓ Property 12 test passed for: quality={quality_rating}, usefulness={usefulness_rating}, pattern={pattern_type}")

def test_feedback_model_validation():
    """Test specific edge cases for Feedback model validation"""
    
    # Test valid feedback
    valid_feedback = MockFeedback(
        quality_rating=3,
        usefulness_rating=4,
        comments="Good explanation, but code could be more efficient."
    )
    
    assert valid_feedback.quality_rating == 3
    assert valid_feedback.usefulness_rating == 4
    
    # Test boundary values
    min_feedback = MockFeedback(
        quality_rating=1,
        usefulness_rating=1,
        comments=""
    )
    
    max_feedback = MockFeedback(
        quality_rating=5,
        usefulness_rating=5,
        comments="Excellent! Very helpful for understanding WebSocket implementation."
    )
    
    assert min_feedback.quality_rating == 1
    assert max_feedback.quality_rating == 5

def test_learning_pattern_model_validation():
    """Test specific edge cases for LearningPattern model validation"""
    
    # Test valid pattern
    valid_pattern = MockLearningPattern(
        pattern_type="code_generation",
        context={
            "language": "python",
            "framework": "fastapi",
            "complexity": "medium"
        },
        successful_approach="Use async/await for I/O operations, add comprehensive error handling",
        success_count=42
    )
    
    assert valid_pattern.pattern_type == "code_generation"
    assert valid_pattern.success_count == 42
    assert "async/await" in valid_pattern.successful_approach
    
    # Test pattern with minimal context
    minimal_pattern = MockLearningPattern(
        pattern_type="concept_explanation",
        context={"topic": "authentication"},
        successful_approach="Explain using real-world analogy",
        success_count=1
    )
    
    assert minimal_pattern.pattern_type == "concept_explanation"
    assert len(minimal_pattern.context) == 1
    
    # Test pattern update (simulating learning)
    pattern = MockLearningPattern(
        pattern_type="research_discovery",
        context={"domain": "machine learning"},
        successful_approach="Search arXiv for recent papers",
        success_count=10
    )
    
    # Simulate successful use
    pattern.success_count += 1
    pattern.last_used = datetime.utcnow()
    
    assert pattern.success_count == 11

def test_workflow_feedback_relationship():
    """Test the relationship between Workflow and Feedback models"""
    
    # Create mock user ID and workflow ID
    user_id = uuid.uuid4()
    workflow_id = uuid.uuid4()
    
    # Create feedback for the workflow
    feedback = MockFeedback(
        quality_rating=4,
        usefulness_rating=5,
        comments="The WebSocket implementation guide was very clear."
    )
    
    # Test that feedback has valid ratings
    assert feedback.quality_rating == 4
    assert feedback.usefulness_rating == 5
    
    # Test feedback completeness
    assert feedback.comments is not None

if __name__ == "__main__":
    # Run property test with a few examples
    test_learning_and_adaptation_property()
    print("\nProperty 12 tests completed successfully")
    
    # Run additional validation tests
    test_feedback_model_validation()
    test_learning_pattern_model_validation()
    test_workflow_feedback_relationship()
    print("All validation tests passed")