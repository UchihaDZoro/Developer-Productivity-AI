"""
Example usage of the prompt management system.
"""

import asyncio
import sys
import os
from pathlib import Path

# Add the src directory to the path
sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))

from core.prompts import get_prompt_manager, AgentType


async def example_basic_prompt_rendering():
    """Example 1: Basic prompt rendering"""
    print("=" * 60)
    print("EXAMPLE 1: Basic Prompt Rendering")
    print("=" * 60)
    
    pm = get_prompt_manager()
    
    research_context = {
        "project_topic": "Building a REST API with FastAPI",
        "specific_aspects": ["authentication", "rate limiting", "error handling"],
        "project_complexity": "intermediate",
        "target_audience": "backend developers",
        "key_technologies": ["FastAPI", "PostgreSQL", "JWT"]
    }
    
    try:
        research_prompt = pm.render_prompt("research_discovery", research_context)
        print("Research Prompt Example (first 500 chars):")
        print("-" * 40)
        print(research_prompt[:500] + "..." if len(research_prompt) > 500 else research_prompt)
        print()
    except Exception as e:
        print(f"Error: {e}")


async def example_learning_agent_prompt():
    """Example 2: Learning agent with multiple difficulty levels"""
    print("\n" + "=" * 60)
    print("EXAMPLE 2: Learning Agent Prompt")
    print("=" * 60)
    
    pm = get_prompt_manager()
    
    learning_context = {
        "concept": "Object-Oriented Programming",
        "project_context": {
            "project_idea": "Build a task management API",
            "key_technologies": ["Python", "FastAPI", "SQLAlchemy"],
            "goal": "Learn OOP principles for building scalable APIs"
        }
    }
    
    try:
        learning_prompt = pm.render_prompt("learning_explanation", learning_context)
        print("Learning Agent Prompt (first 500 chars):")
        print("-" * 40)
        print(learning_prompt[:500] + "..." if len(learning_prompt) > 500 else learning_prompt)
        print()
    except Exception as e:
        print(f"Error: {e}")


async def example_custom_template():
    """Example 3: Creating and using a custom template"""
    print("\n" + "=" * 60)
    print("EXAMPLE 3: Custom Template Creation")
    print("=" * 60)
    
    pm = get_prompt_manager()
    
    # Create a custom template
    from core.prompts import TemplateVariable, TemplateVariableType
    
    custom_template = pm.create_custom_template(
        name="code_review_template",
        agent_type=AgentType.CODE,
        template="""Code Review for: {{ project_name }}

Code to Review:
{{ code_snippet }}

Review Guidelines:
1. Check for security vulnerabilities
2. Check for performance issues
3. Check for code style violations
4. Suggest improvements
5. Check for proper error handling

Additional Context:
- Language: {{ language }}
- Framework: {{ framework }}

Please provide a detailed code review.""",
        variables={
            "project_name": TemplateVariable(
                name="project_name",
                type=TemplateVariableType.STRING,
                description="Name of the project",
                required=True
            ),
            "code_snippet": TemplateVariable(
                name="code_snippet",
                type=TemplateVariableType.STRING,
                description="Code to review",
                required=True
            ),
            "language": TemplateVariable(
                name="language",
                type=TemplateVariableType.STRING,
                description="Programming language",
                required=True
            ),
            "framework": TemplateVariable(
                name="framework",
                type=TemplateVariableType.STRING,
                description="Framework used",
                required=False,
                default="Standard library"
            )
        },
        description="Template for code review prompts"
    )
    
    # Use the custom template
    review_context = {
        "project_name": "Authentication Service",
        "code_snippet": "def authenticate_user(username, password):\n    user = get_user(username)\n    if not user:\n        return None\n    if not check_password(user.password, password):\n        return None\n    return user",
        "language": "Python",
        "framework": "FastAPI"
    }
    
    try:
        review_prompt = pm.render_prompt("code_review_template", review_context)
        print("Custom Template Prompt (first 500 chars):")
        print("-" * 40)
        print(review_prompt[:500] + "..." if len(review_prompt) > 500 else review_prompt)
        print()
    except Exception as e:
        print(f"Error: {e}")


async def main():
    """Run all examples"""
    print("Prompt Management System Examples")
    print("=" * 60)
    
    await example_basic_prompt_rendering()
    await example_learning_agent_prompt()
    await example_custom_template()
    
    print("\n" + "=" * 60)
    print("Examples completed successfully!")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())