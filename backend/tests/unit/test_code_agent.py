"""
Unit tests for Code Agent

Tests specific examples and edge cases for the Code Agent implementation.
"""

import pytest
import asyncio
import json
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

from backend.src.agents.code_agent import (
    CodeAgent,
    CodeArtifact,
    CodeRequirements,
    Limitation,
    ProjectContext,
    ProgrammingLanguage,
    CodeQuality,
    CodeAnalyzer
)

# Test data
SAMPLE_FUNCTIONALITY = "Create a function to calculate factorial"
SAMPLE_CONTEXT = ProjectContext(
    project_idea="Build a math utility library",
    key_technologies=["python", "numpy", "pytest"],
    user_experience_level="beginner",
    project_goals=["learn functions", "practice recursion", "write tests"],
    constraints=["educational", "simple implementation"]
)

SAMPLE_PYTHON_CODE = '''"""
Calculate factorial of a number
"""
def factorial(n: int) -> int:
    """Calculate factorial recursively"""
    if n <= 1:
        return 1
    return n * factorial(n - 1)

if __name__ == "__main__":
    result = factorial(5)
    print(f"Factorial of 5 is: {result}")'''

SAMPLE_JAVASCRIPT_CODE = '''/*
Calculate factorial of a number
*/
function factorial(n) {
    if (n <= 1) {
        return 1;
    }
    return n * factorial(n - 1);
}

// Test the function
const result = factorial(5);
console.log(`Factorial of 5 is: ${result}`);'''


class TestCodeAnalyzer:
    """Test suite for Code Analyzer"""
    
    def test_validate_python_syntax_valid(self):
        """Test Python syntax validation with valid code"""
        # Arrange
        code = "def hello():\n    print('Hello, World!')"
        
        # Act
        is_valid, error = CodeAnalyzer.validate_syntax(code, ProgrammingLanguage.PYTHON)
        
        # Assert
        assert is_valid is True
        assert error is None
    
    def test_validate_python_syntax_invalid(self):
        """Test Python syntax validation with invalid code"""
        # Arrange
        code = "def hello()\n    print('Hello, World!')"  # Missing colon
        
        # Act
        is_valid, error = CodeAnalyzer.validate_syntax(code, ProgrammingLanguage.PYTHON)
        
        # Assert
        assert is_valid is False
        assert "Python syntax error" in error
    
    def test_validate_javascript_syntax_valid(self):
        """Test JavaScript syntax validation with valid code"""
        # Arrange
        code = "function hello() { console.log('Hello'); }"
        
        # Act
        is_valid, error = CodeAnalyzer.validate_syntax(code, ProgrammingLanguage.JAVASCRIPT)
        
        # Assert
        assert is_valid is True
        assert error is None
    
    def test_validate_json_syntax_valid(self):
        """Test JSON syntax validation with valid JSON"""
        # Arrange
        code = '{"name": "test", "value": 42}'
        
        # Act
        is_valid, error = CodeAnalyzer.validate_syntax(code, ProgrammingLanguage.JSON)
        
        # Assert
        assert is_valid is True
        assert error is None
    
    def test_validate_json_syntax_invalid(self):
        """Test JSON syntax validation with invalid JSON"""
        # Arrange
        code = '{"name": "test", "value": 42'  # Missing closing brace
        
        # Act
        is_valid, error = CodeAnalyzer.validate_syntax(code, ProgrammingLanguage.JSON)
        
        # Assert
        assert is_valid is False
        assert "JSON syntax error" in error
    
    def test_detect_language_python(self):
        """Test language detection for Python code"""
        # Arrange
        code = "import os\ndef main():\n    pass"
        
        # Act
        language = CodeAnalyzer.detect_language(code)
        
        # Assert
        assert language == ProgrammingLanguage.PYTHON
    
    def test_detect_language_javascript(self):
        """Test language detection for JavaScript code"""
        # Arrange
        code = "function test() { return true; }"
        
        # Act
        language = CodeAnalyzer.detect_language(code)
        
        # Assert
        assert language == ProgrammingLanguage.JAVASCRIPT
    
    def test_detect_language_html(self):
        """Test language detection for HTML code"""
        # Arrange
        code = "<html><body><h1>Hello</h1></body></html>"
        
        # Act
        language = CodeAnalyzer.detect_language(code)
        
        # Assert
        assert language == ProgrammingLanguage.HTML
    
    def test_extract_comments_python(self):
        """Test comment extraction from Python code"""
        # Arrange
        code = '''# This is a comment
def test():
    # Another comment
    return 42'''
        
        # Act
        comments = CodeAnalyzer.extract_comments(code, ProgrammingLanguage.PYTHON)
        
        # Assert
        assert len(comments) == 2
        assert 1 in comments
        assert comments[1] == "This is a comment"
        assert 3 in comments
        assert comments[3] == "Another comment"
    
    def test_extract_comments_javascript(self):
        """Test comment extraction from JavaScript code"""
        # Arrange
        code = '''// This is a comment
function test() {
    // Another comment
    return 42;
}'''
        
        # Act
        comments = CodeAnalyzer.extract_comments(code, ProgrammingLanguage.JAVASCRIPT)
        
        # Assert
        assert len(comments) == 2
        assert 1 in comments
        assert comments[1] == "This is a comment"
        assert 3 in comments
        assert comments[3] == "Another comment"
    
    def test_check_best_practices_python(self):
        """Test best practices checking for Python code"""
        # Arrange
        code = '''import os
from typing import List

def process_data(data: List[int]) -> List[int]:
    """Process list of integers"""
    try:
        return [x * 2 for x in data]
    except Exception as e:
        print(f"Error: {e}")
        return []

if __name__ == "__main__":
    result = process_data([1, 2, 3])
    print(result)'''
        
        # Act
        best_practices = CodeAnalyzer.check_best_practices(code, ProgrammingLanguage.PYTHON)
        
        # Assert
        assert len(best_practices) > 0
        assert "Uses explicit imports" in best_practices
        assert "Uses type hints" in best_practices
        assert "Includes error handling" in best_practices
        assert "Includes main guard" in best_practices


class TestCodeAgent:
    """Test suite for Code Agent"""
    
    @pytest.fixture
    def mock_llm_provider(self):
        """Create a mock LLM provider"""
        mock = AsyncMock()
        # Mock response for code generation
        mock.chat.return_value = f'''```python
{SAMPLE_PYTHON_CODE}
```'''
        return mock
    
    @pytest.fixture
    def code_agent(self, mock_llm_provider):
        """Create a CodeAgent instance with mock dependencies"""
        return CodeAgent(
            llm_provider=mock_llm_provider,
            redis_client=None  # Disable caching for tests
        )
    
    @pytest.fixture
    def python_requirements(self):
        """Create Python code requirements"""
        return CodeRequirements(
            functionality=SAMPLE_FUNCTIONALITY,
            language=ProgrammingLanguage.PYTHON,
            quality_level=CodeQuality.PRODUCTION,
            constraints=["recursive implementation", "type hints"]
        )
    
    @pytest.fixture
    def javascript_requirements(self):
        """Create JavaScript code requirements"""
        return CodeRequirements(
            functionality=SAMPLE_FUNCTIONALITY,
            language=ProgrammingLanguage.JAVASCRIPT,
            quality_level=CodeQuality.PROTOTYPE
        )
    
    @pytest.mark.asyncio
    async def test_generate_code_basic(self, code_agent, python_requirements):
        """Test basic code generation"""
        # Act
        artifact = await code_agent.generate_code(
            requirements=python_requirements,
            context=SAMPLE_CONTEXT
        )
        
        # Assert
        assert isinstance(artifact, CodeArtifact)
        assert artifact.language == ProgrammingLanguage.PYTHON
        assert artifact.file_name.endswith(".py")
        assert len(artifact.code) > 0
        assert "factorial" in artifact.code.lower()
        assert isinstance(artifact.dependencies, list)
        assert isinstance(artifact.comments, dict)
        assert isinstance(artifact.limitations, list)
        assert isinstance(artifact.best_practices_applied, list)
    
    @pytest.mark.asyncio
    async def test_generate_code_different_languages(self, code_agent, python_requirements, javascript_requirements):
        """Test code generation for different languages"""
        # Test Python
        python_artifact = await code_agent.generate_code(python_requirements, SAMPLE_CONTEXT)
        assert python_artifact.language == ProgrammingLanguage.PYTHON
        assert python_artifact.file_name.endswith(".py")
        
        # Test JavaScript (with mocked response)
        with patch.object(code_agent.llm_provider, 'chat', return_value=f'```javascript\n{SAMPLE_JAVASCRIPT_CODE}\n```'):
            js_artifact = await code_agent.generate_code(javascript_requirements, SAMPLE_CONTEXT)
            assert js_artifact.language == ProgrammingLanguage.JAVASCRIPT
            assert js_artifact.file_name.endswith(".js")
    
    @pytest.mark.asyncio
    async def test_generate_code_without_context(self, code_agent, python_requirements):
        """Test code generation without project context"""
        # Act
        artifact = await code_agent.generate_code(
            requirements=python_requirements,
            context=None
        )
        
        # Assert
        assert isinstance(artifact, CodeArtifact)
        assert artifact.language == ProgrammingLanguage.PYTHON
        assert len(artifact.code) > 0
    
    @pytest.mark.asyncio
    async def test_generate_code_invalid_requirements(self, code_agent):
        """Test code generation with invalid requirements"""
        # Arrange
        invalid_requirements = CodeRequirements(
            functionality="",  # Empty functionality
            language=ProgrammingLanguage.PYTHON
        )
        
        # Act & Assert
        with pytest.raises(ValueError):
            await code_agent.generate_code(invalid_requirements, SAMPLE_CONTEXT)
    
    @pytest.mark.asyncio
    async def test_apply_best_practices(self, code_agent):
        """Test applying best practices to code"""
        # Arrange
        code = "def test(x): return x*2"
        
        # Act
        improved_code = await code_agent.apply_best_practices(code, "python")
        
        # Assert
        assert isinstance(improved_code, str)
        assert len(improved_code) > 0
    
    @pytest.mark.asyncio
    async def test_apply_best_practices_empty_code(self, code_agent):
        """Test applying best practices to empty code"""
        # Act & Assert
        with pytest.raises(ValueError):
            await code_agent.apply_best_practices("", "python")
    
    @pytest.mark.asyncio
    async def test_add_comments(self, code_agent):
        """Test adding comments to code"""
        # Arrange
        code = "def factorial(n):\n    if n <= 1:\n        return 1\n    return n * factorial(n-1)"
        explanation = "Calculate factorial recursively"
        
        # Act
        commented_code = await code_agent.add_comments(code, explanation)
        
        # Assert
        assert isinstance(commented_code, str)
        assert len(commented_code) > len(code)
        assert "factorial" in commented_code
    
    @pytest.mark.asyncio
    async def test_add_comments_empty_code(self, code_agent):
        """Test adding comments to empty code"""
        # Act & Assert
        with pytest.raises(ValueError):
            await code_agent.add_comments("", "test explanation")
    
    @pytest.mark.asyncio
    async def test_document_limitations(self, code_agent):
        """Test documenting code limitations"""
        # Arrange
        code = SAMPLE_PYTHON_CODE
        
        # Act
        limitations = await code_agent.document_limitations(code)
        
        # Assert
        assert isinstance(limitations, list)
        for limitation in limitations:
            assert isinstance(limitation, Limitation)
            assert len(limitation.description) > 0
            assert limitation.impact in ["minor", "moderate", "major"]
            assert limitation.fix_priority in ["low", "medium", "high", "critical"]
    
    @pytest.mark.asyncio
    async def test_document_limitations_empty_code(self, code_agent):
        """Test documenting limitations for empty code"""
        # Act & Assert
        with pytest.raises(ValueError):
            await code_agent.document_limitations("")
    
    def test_code_artifact_serialization(self):
        """Test CodeArtifact serialization and deserialization"""
        # Arrange
        original = CodeArtifact(
            language=ProgrammingLanguage.PYTHON,
            code=SAMPLE_PYTHON_CODE,
            file_name="factorial.py",
            dependencies=["math"],
            comments={1: "Calculate factorial", 3: "Recursive implementation"},
            limitations=[
                Limitation(
                    description="Recursive implementation may cause stack overflow for large inputs",
                    impact="moderate",
                    workaround="Use iterative implementation or increase recursion limit",
                    fix_priority="medium"
                )
            ],
            best_practices_applied=["type hints", "docstrings", "error handling"]
        )
        
        # Act
        artifact_dict = original.to_dict()
        restored = CodeArtifact.from_dict(artifact_dict)
        
        # Assert
        assert restored.language == original.language
        assert restored.code == original.code
        assert restored.file_name == original.file_name
        assert restored.dependencies == original.dependencies
        assert restored.comments == original.comments
        assert len(restored.limitations) == len(original.limitations)
        assert restored.best_practices_applied == original.best_practices_applied
    
    def test_code_requirements_serialization(self):
        """Test CodeRequirements serialization and deserialization"""
        # Arrange
        original = CodeRequirements(
            functionality=SAMPLE_FUNCTIONALITY,
            language=ProgrammingLanguage.PYTHON,
            quality_level=CodeQuality.PRODUCTION,
            constraints=["no external dependencies", "must handle edge cases"],
            performance_requirements=["O(n) time complexity"],
            security_requirements=["input validation"],
            test_requirements=["unit tests", "edge cases"]
        )
        
        # Act
        requirements_dict = original.to_dict()
        restored = CodeRequirements.from_dict(requirements_dict)
        
        # Assert
        assert restored.functionality == original.functionality
        assert restored.language == original.language
        assert restored.quality_level == original.quality_level
        assert restored.constraints == original.constraints
        assert restored.performance_requirements == original.performance_requirements
        assert restored.security_requirements == original.security_requirements
        assert restored.test_requirements == original.test_requirements
    
    def test_limitation_validation(self):
        """Test Limitation field validation"""
        # Test valid limitation
        valid = Limitation(
            description="Test limitation",
            impact="minor",
            workaround="Test workaround",
            fix_priority="low"
        )
        assert valid.description == "Test limitation"
        
        # Test invalid impact
        with pytest.raises(ValueError):
            Limitation(
                description="Test",
                impact="invalid",  # Invalid impact
                workaround="Test"
            )
        
        # Test invalid fix priority
        with pytest.raises(ValueError):
            Limitation(
                description="Test",
                impact="minor",
                workaround="Test",
                fix_priority="invalid"  # Invalid priority
            )
    
    @pytest.mark.asyncio
    async def test_generate_code_syntax_validation_failure(self, code_agent, python_requirements):
        """Test code generation when syntax validation fails"""
        # Arrange - Mock LLM to return invalid Python code
        invalid_python = "def invalid code here"  # Missing colon
        code_agent.llm_provider.chat.return_value = f"```python\n{invalid_python}\n```"
        
        # Act
        artifact = await code_agent.generate_code(python_requirements, SAMPLE_CONTEXT)
        
        # Assert - Should still return an artifact (with fallback code)
        assert isinstance(artifact, CodeArtifact)
        assert artifact.language == ProgrammingLanguage.PYTHON
        assert len(artifact.code) > 0
    
    def test_file_extension_generation(self, code_agent):
        """Test file extension generation for different languages"""
        # Test Python
        ext = code_agent._get_file_extension(ProgrammingLanguage.PYTHON)
        assert ext == "py"
        
        # Test JavaScript
        ext = code_agent._get_file_extension(ProgrammingLanguage.JAVASCRIPT)
        assert ext == "js"
        
        # Test TypeScript
        ext = code_agent._get_file_extension(ProgrammingLanguage.TYPESCRIPT)
        assert ext == "ts"
        
        # Test HTML
        ext = code_agent._get_file_extension(ProgrammingLanguage.HTML)
        assert ext == "html"
        
        # Test JSON
        ext = code_agent._get_file_extension(ProgrammingLanguage.JSON)
        assert ext == "json"
    
    def test_dependency_extraction(self, code_agent):
        """Test dependency extraction from code"""
        # Arrange
        python_with_imports = '''import os
from typing import List
import sys
from collections import defaultdict

def test():
    pass'''
        
        # Act
        deps = code_agent._extract_dependencies(python_with_imports, ProgrammingLanguage.PYTHON)
        
        # Assert
        assert isinstance(deps, list)
        assert "os" in deps
        assert "typing" in deps
        assert "sys" in deps
        assert "collections" in deps