"""
Unit tests for the prompt management system.

Validates: Requirements 3.1, 4.1, 5.1, 6.1
"""

import pytest
import json
from datetime import datetime
from unittest.mock import Mock, AsyncMock

from src.core.prompts import (
    PromptManager,
    PromptTemplate,
    TemplateVariable,
    TemplateVariableType,
    AgentType,
    DifficultyLevel,
    ContextInjector,
    get_prompt_manager,
    generate_with_prompt,
    chat_with_prompt
)


# ============================================================================
# Test Data Models
# ============================================================================

def test_template_variable_validation():
    """Test TemplateVariable validation"""
    
    # String variable with regex validation
    string_var = TemplateVariable(
        name="username",
        type=TemplateVariableType.STRING,
        description="Username",
        required=True,
        validation_regex=r"^[a-zA-Z0-9_]{3,20}$"
    )
    
    assert string_var.validate("test_user") == True
    assert string_var.validate("ab") == False  # Too short
    assert string_var.validate("test-user") == False  # Invalid character
    
    # Integer variable
    int_var = TemplateVariable(
        name="age",
        type=TemplateVariableType.INTEGER,
        description="Age",
        required=True
    )
    
    assert int_var.validate(25) == True
    assert int_var.validate("25") == False  # Not an integer
    assert int_var.validate(None) == False  # Required but None
    
    # Optional variable with default
    optional_var = TemplateVariable(
        name="optional_field",
        type=TemplateVariableType.STRING,
        description="Optional field",
        required=False,
        default="default_value"
    )
    
    assert optional_var.validate(None) == True
    assert optional_var.validate("custom_value") == True
    
    # List variable
    list_var = TemplateVariable(
        name="items",
        type=TemplateVariableType.LIST,
        description="List of items",
        required=True
    )
    
    assert list_var.validate(["item1", "item2"]) == True
    assert list_var.validate("not a list") == False
    
    # Dict variable
    dict_var = TemplateVariable(
        name="config",
        type=TemplateVariableType.DICT,
        description="Configuration dictionary",
        required=True
    )
    
    assert dict_var.validate({"key": "value"}) == True
    assert dict_var.validate(["not", "a", "dict"]) == False
    
    # Variable with allowed values
    enum_var = TemplateVariable(
        name="status",
        type=TemplateVariableType.STRING,
        description="Status",
        required=True,
        allowed_values=["active", "inactive", "pending"]
    )
    
    assert enum_var.validate("active") == True
    assert enum_var.validate("unknown") == False


def test_prompt_template_creation():
    """Test PromptTemplate creation and basic properties"""
    
    template = PromptTemplate(
        name="test_template",
        agent_type=AgentType.RESEARCH,
        template="Hello {{ name }}! Your age is {{ age }}.",
        variables={
            "name": TemplateVariable(
                name="name",
                type=TemplateVariableType.STRING,
                description="User name",
                required=True
            ),
            "age": TemplateVariable(
                name="age",
                type=TemplateVariableType.INTEGER,
                description="User age",
                required=False,
                default=30
            )
        },
        description="Test template"
    )
    
    assert template.name == "test_template"
    assert template.agent_type == AgentType.RESEARCH
    assert len(template.variables) == 2
    assert template.get_required_variables() == ["name"]
    assert template.get_optional_variables() == ["age"]


def test_prompt_template_rendering():
    """Test PromptTemplate rendering with variables"""
    
    template = PromptTemplate(
        name="greeting_template",
        agent_type=AgentType.LEARNING,
        template="""Welcome to {{ project_name }}!

Project Details:
- Description: {{ project_description }}
- Technologies: {{ technologies }}
- Difficulty: {{ difficulty }}

Current time: {{ timestamp }}""",
        variables={
            "project_name": TemplateVariable(
                name="project_name",
                type=TemplateVariableType.STRING,
                description="Project name",
                required=True
            ),
            "project_description": TemplateVariable(
                name="project_description",
                type=TemplateVariableType.STRING,
                description="Project description",
                required=True
            ),
            "technologies": TemplateVariable(
                name="technologies",
                type=TemplateVariableType.LIST,
                description="List of technologies",
                required=False,
                default=["Python", "FastAPI"]
            ),
            "difficulty": TemplateVariable(
                name="difficulty",
                type=TemplateVariableType.STRING,
                description="Project difficulty",
                required=False,
                default="intermediate",
                allowed_values=["beginner", "intermediate", "advanced"]
            ),
            "timestamp": TemplateVariable(
                name="timestamp",
                type=TemplateVariableType.STRING,
                description="Current timestamp",
                required=False,
                default="2024-01-15T10:30:00"
            )
        }
    )
    
    # Test successful rendering
    context = {
        "project_name": "Super_DAD",
        "project_description": "AI Developer Assistant System"
    }
    
    rendered = template.render(context)
    
    assert "Super_DAD" in rendered
    assert "AI Developer Assistant System" in rendered
    assert "Python" in rendered  # From default value
    assert "intermediate" in rendered  # From default value
    assert "2024-01-15T10:30:00" in rendered  # From default value
    
    # Test with custom values
    context_custom = {
        "project_name": "Test Project",
        "project_description": "A test project",
        "technologies": ["TypeScript", "React", "Next.js"],
        "difficulty": "advanced",
        "timestamp": "2024-01-16T14:45:00"
    }
    
    rendered_custom = template.render(context_custom)
    
    assert "Test Project" in rendered_custom
    assert "TypeScript" in rendered_custom
    assert "React" in rendered_custom
    assert "Next.js" in rendered_custom
    assert "advanced" in rendered_custom
    assert "2024-01-16T14:45:00" in rendered_custom
    
    # Test missing required variable
    with pytest.raises(ValueError, match="Required variable 'project_name' is missing"):
        template.render({"project_description": "Test"})
    
    # Test invalid variable value
    with pytest.raises(ValueError, match="Variable 'difficulty' failed validation"):
        template.render({
            "project_name": "Test",
            "project_description": "Test",
            "difficulty": "invalid_difficulty"
        })


def test_prompt_template_with_complex_types():
    """Test PromptTemplate rendering with complex data types"""
    
    template = PromptTemplate(
        name="complex_template",
        agent_type=AgentType.CODE,
        template="""Project Configuration:
{{ config }}

Features to implement:
{{ features }}

Dependencies:
{{ dependencies }}""",
        variables={
            "config": TemplateVariable(
                name="config",
                type=TemplateVariableType.DICT,
                description="Project configuration",
                required=True
            ),
            "features": TemplateVariable(
                name="features",
                type=TemplateVariableType.LIST,
                description="List of features",
                required=True
            ),
            "dependencies": TemplateVariable(
                name="dependencies",
                type=TemplateVariableType.DICT,
                description="Dependencies with versions",
                required=False,
                default={"python": ">=3.8"}
            )
        }
    )
    
    context = {
        "config": {
            "language": "Python",
            "framework": "FastAPI",
            "database": "PostgreSQL"
        },
        "features": [
            "User authentication",
            "API endpoints",
            "Database models"
        ]
    }
    
    rendered = template.render(context)
    
    # Check that complex types are properly formatted
    assert "language" in rendered
    assert "FastAPI" in rendered
    assert "PostgreSQL" in rendered
    assert "User authentication" in rendered
    assert "API endpoints" in rendered
    assert "Database models" in rendered
    assert "python" in rendered
    assert ">=3.8" in rendered


# ============================================================================
# Test Context Injector
# ============================================================================

def test_context_injector_basic():
    """Test basic context injection"""
    
    injector = ContextInjector()
    
    base_context = {
        "project_name": "Test Project",
        "user_id": 123
    }
    
    additional_context = {
        "additional_info": "Some extra context"
    }
    
    result = injector.inject_context(base_context, additional_context)
    
    assert result["project_name"] == "Test Project"
    assert result["user_id"] == 123
    assert result["additional_info"] == "Some extra context"
    assert "system_info" in result  # Injected by default handler
    assert "timestamp" in result  # Injected by default handler


def test_context_injector_project_context():
    """Test project context injection handler"""
    
    injector = ContextInjector()
    
    # Test with empty project context
    context = {}
    result = injector._inject_project_context(context)
    
    assert isinstance(result, dict)
    assert "project_idea" in result
    assert result["project_idea"] == "Unknown project"
    assert "key_technologies" in result
    assert result["key_technologies"] == []
    assert "complexity" in result
    assert result["complexity"] == "medium"
    assert "created_at" in result
    
    # Test with existing project context
    existing_context = {
        "project_context": {
            "project_idea": "Build a chat app",
            "key_technologies": ["WebSockets", "React", "Node.js"],
            "complexity": "advanced",
            "custom_field": "custom_value"
        }
    }
    
    result = injector._inject_project_context(existing_context)
    
    assert result["project_idea"] == "Build a chat app"
    assert result["key_technologies"] == ["WebSockets", "React", "Node.js"]
    assert result["complexity"] == "advanced"
    assert result["custom_field"] == "custom_value"


def test_context_injector_agent_outputs():
    """Test agent output injection handlers"""
    
    injector = ContextInjector()
    
    # Test research output injection
    research_context = {
        "research_output": [
            {"title": "Doc 1", "url": "https://example.com/1"},
            {"title": "Doc 2", "url": "https://example.com/2"}
        ]
    }
    
    result = injector._inject_research_output(research_context)
    assert len(result) == 2
    assert result[0]["title"] == "Doc 1"
    assert result[1]["url"] == "https://example.com/2"
    
    # Test with string JSON
    research_context_str = {
        "research_output": '[{"title": "JSON Doc", "summary": "From JSON string"}]'
    }
    
    result = injector._inject_research_output(research_context_str)
    assert len(result) == 1
    assert result[0]["title"] == "JSON Doc"
    
    # Test with invalid data
    research_context_invalid = {
        "research_output": "not a list or json"
    }
    
    result = injector._inject_research_output(research_context_invalid)
    assert result == []  # Should return empty list on error


# ============================================================================
# Test Template Registry
# ============================================================================

def test_template_registry_basic():
    """Test basic TemplateRegistry operations"""
    
    registry = TemplateRegistry()
    
    # Create a test template
    template = PromptTemplate(
        name="test_registry_template",
        agent_type=AgentType.RESEARCH,
        template="Test {{ variable }}",
        variables={
            "variable": TemplateVariable(
                name="variable",
                type=TemplateVariableType.STRING,
                description="Test variable",
                required=True
            )
        }
    )
    
    # Register template
    registry.register_template(template)
    
    # Retrieve template
    retrieved = registry.get_template("test_registry_template")
    assert retrieved is not None
    assert retrieved.name == "test_registry_template"
    assert retrieved.agent_type == AgentType.RESEARCH
    
    # Get templates by agent type
    research_templates = registry.get_templates_by_agent(AgentType.RESEARCH)
    assert len(research_templates) >= 1  # At least our test template
    
    learning_templates = registry.get_templates_by_agent(AgentType.LEARNING)
    assert len(learning_templates) >= 1  # Should have default templates
    
    # Test template not found
    assert registry.get_template("non_existent_template") is None


def test_template_registry_rendering():
    """Test template rendering through registry"""
    
    registry = TemplateRegistry()
    
    # Get a known template (should have default templates)
    template_name = "research_discovery"
    template = registry.get_template(template_name)
    
    if template:  # Only test if template exists
        context = {
            "project_topic": "Building a REST API",
            "specific_aspects": ["authentication", "rate limiting", "documentation"]
        }
        
        rendered = registry.render_template(template_name, context)
        
        assert "Building a REST API" in rendered
        assert "authentication" in rendered
        assert "rate limiting" in rendered
        assert "documentation" in rendered
        
        # Test validation
        errors = registry.validate_context(template_name, {})
        assert len(errors) > 0  # Should have validation errors for missing required variables
        
        valid_context = {
            "project_topic": "Test",
            "specific_aspects": ["test"]
        }
        
        errors = registry.validate_context(template_name, valid_context)
        assert len(errors) == 0  # Should be valid


def test_template_registry_default_templates():
    """Test that default templates are registered"""
    
    registry = TemplateRegistry()
    
    # Check that default templates are registered
    expected_templates = [
        "research_discovery",
        "learning_explanation", 
        "code_generation",
        "documentation_readme"
    ]
    
    for template_name in expected_templates:
        template = registry.get_template(template_name)
        assert template is not None, f"Default template '{template_name}' should be registered"
        assert template.name == template_name


# ============================================================================
# Test Prompt Manager
# ============================================================================

def test_prompt_manager_basic():
    """Test basic PromptManager operations"""
    
    manager = PromptManager()
    
    # Test getting templates
    research_templates = manager.get_templates_for_agent(AgentType.RESEARCH)
    assert len(research_templates) > 0
    
    learning_templates = manager.get_templates_for_agent(AgentType.LEARNING)
    assert len(learning_templates) > 0
    
    code_templates = manager.get_templates_for_agent(AgentType.CODE)
    assert len(code_templates) > 0
    
    documentation_templates = manager.get_templates_for_agent(AgentType.DOCUMENTATION)
    assert len(documentation_templates) > 0
    
    # Test getting specific template
    template = manager.get_template("research_discovery")
    assert template is not None
    assert template.agent_type == AgentType.RESEARCH


def test_prompt_manager_rendering():
    """Test prompt rendering through manager"""
    
    manager = PromptManager()
    
    # Test rendering a research template
    context = {
        "project_topic": "Machine Learning Pipeline",
        "specific_aspects": ["data preprocessing", "model training", "evaluation"]
    }
    
    rendered = manager.render_prompt("research_discovery", context)
    
    assert "Machine Learning Pipeline" in rendered
    assert "data preprocessing" in rendered
    assert "model training" in rendered
    assert "evaluation" in rendered
    
    # Test context validation
    errors = manager.validate_context("research_discovery", {})
    assert len(errors) > 0  # Missing required variables
    
    errors = manager.validate_context("research_discovery", context)
    assert len(errors) == 0  # Valid context


def test_prompt_manager_context_injection():
    """Test context injection through manager"""
    
    manager = PromptManager()
    
    base_context = {
        "project_name": "Test Project",
        "user_input": "Build a chatbot"
    }
    
    additional_context = {
        "research_findings": "Found relevant documentation",
        "technical_details": "Uses WebSockets and NLP"
    }
    
    result = manager.inject_context(base_context, additional_context)
    
    # Check that all context is present
    assert result["project_name"] == "Test Project"
    assert result["user_input"] == "Build a chatbot"
    assert result["research_findings"] == "Found relevant documentation"
    assert result["technical_details"] == "Uses WebSockets and NLP"
    
    # Check that injected context is present
    assert "system_info" in result
    assert "timestamp" in result


def test_prompt_manager_custom_template():
    """Test creating custom templates"""
    
    manager = PromptManager()
    
    # Create a custom template
    custom_template = manager.create_custom_template(
        name="custom_greeting",
        agent_type=AgentType.LEARNING,
        template="Hello {{ name }}! Welcome to {{ course }}.",
        variables={
            "name": TemplateVariable(
                name="name",
                type=TemplateVariableType.STRING,
                description="Student name",
                required=True
            ),
            "course": TemplateVariable(
                name="course",
                type=TemplateVariableType.STRING,
                description="Course name",
                required=True
            )
        },
        description="Custom greeting template for learning agent"
    )
    
    # Verify template was created
    retrieved = manager.get_template("custom_greeting")
    assert retrieved is not None
    assert retrieved.name == "custom_greeting"
    assert retrieved.agent_type == AgentType.LEARNING
    
    # Test rendering the custom template
    context = {
        "name": "Alice",
        "course": "Introduction to Python"
    }
    
    rendered = manager.render_prompt("custom_greeting", context)
    assert "Alice" in rendered
    assert "Introduction to Python" in rendered


def test_prompt_manager_list_templates():
    """Test listing all templates"""
    
    manager = PromptManager()
    
    templates = manager.list_all_templates()
    
    # Should have at least the default templates
    assert len(templates) >= 4
    
    # Check structure of template info
    for template_info in templates:
        assert "name" in template_info
        assert "agent_type" in template_info
        assert "description" in template_info
        assert "required_variables" in template_info
        assert "optional_variables" in template_info
        
        # Should have valid agent type
        assert template_info["agent_type"] in ["research", "learning", "code", "documentation"]


# ============================================================================
# Test Default Instance
# ============================================================================

def test_get_prompt_manager():
    """Test get_prompt_manager singleton"""
    
    manager1 = get_prompt_manager()
    manager2 = get_prompt_manager()
    
    # Should return the same instance
    assert manager1 is manager2
    
    # Should have default templates
    templates = manager1.list_all_templates()
    assert len(templates) >= 4


# ============================================================================
# Test Integration Functions
# ============================================================================

@pytest.mark.asyncio
async def test_generate_with_prompt():
    """Test generate_with_prompt integration function"""
    
    # Mock LLM provider
    mock_llm_provider = AsyncMock()
    mock_llm_provider.generate.return_value = "Generated response"
    
    # Get prompt manager and ensure template exists
    manager = get_prompt_manager()
    
    # Create a simple test template if needed
    if not manager.get_template("test_integration"):
        manager.create_custom_template(
            name="test_integration",
            agent_type=AgentType.RESEARCH,
            template="Test {{ input }}",
            variables={
                "input": TemplateVariable(
                    name="input",
                    type=TemplateVariableType.STRING,
                    description="Test input",
                    required=True
                )
            }
        )
    
    # Test successful generation
    context = {"input": "test value"}
    
    result = await generate_with_prompt(
        mock_llm_provider,
        "test_integration",
        context,
        temperature=0.7
    )
    
    assert result == "Generated response"
    mock_llm_provider.generate.assert_called_once()
    
    # Check that the prompt was rendered correctly
    call_args = mock_llm_provider.generate.call_args
    assert "test value" in call_args[0][0]  # First positional argument should be the rendered prompt
    
    # Test with invalid context (should raise ValueError)
    mock_llm_provider.reset_mock()
    
    with pytest.raises(ValueError, match="Context validation failed"):
        await generate_with_prompt(mock_llm_provider, "test_integration", {})


@pytest.mark.asyncio
async def test_chat_with_prompt():
    """Test chat_with_prompt integration function"""
    
    # Mock LLM provider
    mock_llm_provider = AsyncMock()
    mock_llm_provider.chat.return_value = "Chat response"
    
    # Get prompt manager
    manager = get_prompt_manager()
    
    # Test successful chat
    context = {
        "project_topic": "Web Development",
        "specific_aspects": ["frontend", "backend", "database"]
    }
    
    result = await chat_with_prompt(
        mock_llm_provider,
        "research_discovery",
        context
    )
    
    assert result == "Chat response"
    mock_llm_provider.chat.assert_called_once()
    
    # Check that messages were created correctly
    call_args = mock_llm_provider.chat.call_args
    messages = call_args[0][0]  # First positional argument should be messages list
    
    assert len(messages) == 2
    assert messages[0].role.value == "system"
    assert messages[1].role.value == "user"
    assert "Web Development" in messages[1].content
    assert "frontend" in messages[1].content


# ============================================================================
# Test Agent-Specific Templates
# ============================================================================

def test_research_agent_templates():
    """Test research agent templates meet requirements"""
    
    manager = get_prompt_manager()
    research_templates = manager.get_templates_for_agent(AgentType.RESEARCH)
    
    assert len(research_templates) > 0
    
    # Check research_discovery template
    research_template = manager.get_template("research_discovery")
    assert research_template is not None
    
    # Verify it has required variables for research
    required_vars = research_template.get_required_variables()
    assert "project_topic" in required_vars
    assert "specific_aspects" in required_vars
    
    # Check template content aligns with research requirements
    template_text = research_template.template.lower()
    assert "documentation" in template_text
    assert "tutorials" in template_text
    assert "best practices" in template_text
    assert "relevance scores" in template_text


def test_learning_agent_templates():
    """Test learning agent templates meet requirements"""
    
    manager = get_prompt_manager()
    learning_template = manager.get_template("learning_explanation")
    
    assert learning_template is not None
    
    # Verify it has required variables
    required_vars = learning_template.get_required_variables()
    assert "concept" in required_vars
    assert "project_context" in required_vars
    
    # Check template supports multiple difficulty levels
    template_text = learning_template.template.lower()
    assert "beginner level" in template_text
    assert "intermediate level" in template_text
    assert "advanced level" in template_text
    assert "analogies" in template_text
    assert "examples" in template_text
    assert "prerequisite" in template_text


def test_code_agent_templates():
    """Test code agent templates meet requirements"""
    
    manager = get_prompt_manager()
    code_template = manager.get_template("code_generation")
    
    assert code_template is not None
    
    # Verify it has required variables
    required_vars = code_template.get_required_variables()
    assert "feature_description" in required_vars
    assert "programming_language" in required_vars
    
    # Check template aligns with code generation requirements
    template_text = code_template.template.lower()
    assert "syntactically correct" in template_text or "clean, maintainable code" in template_text
    assert "best practices" in template_text
    assert "comments" in template_text
    assert "error handling" in template_text
    assert "unit tests" in template_text


def test_documentation_agent_templates():
    """Test documentation agent templates meet requirements"""
    
    manager = get_prompt_manager()
    docs_template = manager.get_template("documentation_readme")
    
    assert docs_template is not None
    
    # Verify it has required variables
    required_vars = docs_template.get_required_variables()
    assert "project_name" in required_vars
    assert "project_description" in required_vars
    assert "project_purpose" in required_vars
    assert "key_features" in required_vars
    
    # Check template aligns with documentation requirements
    template_text = docs_template.template.lower()
    assert "readme" in template_text
    assert "installation" in template_text
    assert "usage" in template_text
    assert "examples" in template_text
    assert "setup instructions" in template_text


# ============================================================================
# Test Edge Cases and Error Handling
# ============================================================================

def test_template_rendering_edge_cases():
    """Test edge cases in template rendering"""
    
    # Test template with no variables
    template = PromptTemplate(
        name="no_vars_template",
        agent_type=AgentType.RESEARCH,
        template="Static template with no variables.",
        variables={}
    )
    
    rendered = template.render({})
    assert rendered == "Static template with no variables."
    
    # Test template with optional variables only
    template = PromptTemplate(
        name="optional_only_template",
        agent_type=AgentType.LEARNING,
        template="Optional: {{ optional_var }}",
        variables={
            "optional_var": TemplateVariable(
                name="optional_var",
                type=TemplateVariableType.STRING,
                description="Optional variable",
                required=False,
                default="default_value"
            )
        }
    )
    
    rendered = template.render({})
    assert "default_value" in rendered
    
    rendered_custom = template.render({"optional_var": "custom_value"})
    assert "custom_value" in rendered_custom
    
    # Test template with nested variable references
    template = PromptTemplate(
        name="nested_refs_template",
        agent_type=AgentType.CODE,
        template="Var1: {{ var1 }}, Var1 again: {{ var1 }}",
        variables={
            "var1": TemplateVariable(
                name="var1",
                type=TemplateVariableType.STRING,
                description="Test variable",
                required=True
            )
        }
    )
    
    rendered = template.render({"var1": "test"})
    assert rendered.count("test") == 2


def test_context_validation_edge_cases():
    """Test edge cases in context validation"""
    
    manager = get_prompt_manager()
    
    # Test with non-existent template
    errors = manager.validate_context("non_existent_template", {"key": "value"})
    assert len(errors) == 1
    assert "Template not found" in errors[0]
    
    # Test with extra context variables (should be ignored, not cause errors)
    template = manager.get_template("research_discovery")
    if template:
        context = {
            "project_topic": "Test",
            "specific_aspects": ["test"],
            "extra_variable": "should be ignored",
            "another_extra": 123
        }
        
        errors = manager.validate_context("research_discovery", context)
        assert len(errors) == 0  # Extra variables should not cause validation errors


if __name__ == "__main__":
    pytest.main([__file__, "-v"])