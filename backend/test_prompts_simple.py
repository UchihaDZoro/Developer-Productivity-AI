"""
Simple test for the prompt management system.
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from core.prompts import get_prompt_manager, AgentType, TemplateVariable, TemplateVariableType

def test_basic_functionality():
    """Test basic functionality of the prompt management system"""
    print("Testing Prompt Management System...")
    print("=" * 60)
    
    # Get the prompt manager
    pm = get_prompt_manager()
    
    # Test 1: Check that default templates are loaded
    print("\n1. Checking default templates...")
    templates = pm.list_all_templates()
    print(f"   Found {len(templates)} templates")
    
    required_templates = ["research_discovery", "learning_explanation", "code_generation", "documentation_readme"]
    for template_name in required_templates:
        template = pm.get_template(template_name)
        if template:
            print(f"   ✓ {template_name} - {template.agent_type.value} agent")
        else:
            print(f"   ✗ {template_name} - NOT FOUND")
    
    # Test 2: Test rendering a research prompt
    print("\n2. Testing research prompt rendering...")
    research_context = {
        "project_topic": "Test Project",
        "specific_aspects": ["test aspect 1", "test aspect 2"]
    }
    
    try:
        research_prompt = pm.render_prompt("research_discovery", research_context)
        print(f"   ✓ Research prompt rendered successfully ({len(research_prompt)} chars)")
    except Exception as e:
        print(f"   ✗ Research prompt failed: {e}")
    
    # Test 3: Test context validation
    print("\n3. Testing context validation...")
    errors = pm.validate_context("research_discovery", {})
    if errors:
        print(f"   ✓ Validation correctly found errors: {errors[:2]}...")
    else:
        print("   ✗ Validation should have found errors for empty context")
    
    # Test 4: Test creating a custom template
    print("\n4. Testing custom template creation...")
    custom_template = pm.create_custom_template(
        name="test_custom_template",
        agent_type=AgentType.RESEARCH,
        template="Test template for {{ name }}",
        variables={
            "name": TemplateVariable(
                name="name",
                type=TemplateVariableType.STRING,
                description="Test name",
                required=True
            )
        },
        description="Test custom template"
    )
    
    custom_template_retrieved = pm.get_template("test_custom_template")
    if custom_template_retrieved:
        print(f"   ✓ Custom template created successfully")
        
        # Test rendering the custom template
        test_context = {"name": "Test User"}
        try:
            rendered = pm.render_prompt("test_custom_template", test_context)
            if "Test User" in rendered:
                print(f"   ✓ Custom template rendered correctly")
            else:
                print(f"   ✗ Custom template rendering issue")
        except Exception as e:
            print(f"   ✗ Custom template rendering failed: {e}")
    else:
        print("   ✗ Custom template not found after creation")
    
    # Test 5: Test getting templates by agent type
    print("\n5. Testing templates by agent type...")
    for agent_type in AgentType:
        templates_for_agent = pm.get_templates_for_agent(agent_type)
        print(f"   {agent_type.value}: {len(templates_for_agent)} templates")
    
    print("\n" + "=" * 60)
    print("Test completed!")
    print("=" * 60)

if __name__ == "__main__":
    test_basic_functionality()