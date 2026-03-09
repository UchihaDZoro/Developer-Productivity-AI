"""
Prompt Management System for Super_DAD

This module provides a comprehensive prompt management system with:
- Template system for different agent types (Research, Learning, Code, Documentation)
- Context injection and variable substitution with validation
- Jinja2-style template syntax support
- Template inheritance and composition
- Integration with LLM providers

Validates: Requirements 3.1, 4.1, 5.1, 6.1
"""

import re
import json
from abc import ABC, abstractmethod
from typing import Dict, List, Optional, Any, Union, Set, Callable
from enum import Enum
from dataclasses import dataclass, field
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


# ============================================================================
# Data Models
# ============================================================================

class AgentType(str, Enum):
    """Types of agents in the Super_DAD system"""
    RESEARCH = "research"
    LEARNING = "learning"
    CODE = "code"
    DOCUMENTATION = "documentation"


class DifficultyLevel(str, Enum):
    """Difficulty levels for Learning Agent explanations"""
    BEGINNER = "beginner"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"


class TemplateVariableType(str, Enum):
    """Types of template variables"""
    STRING = "string"
    INTEGER = "integer"
    FLOAT = "float"
    BOOLEAN = "boolean"
    LIST = "list"
    DICT = "dict"
    ANY = "any"


@dataclass
class TemplateVariable:
    """Definition of a template variable"""
    name: str
    type: TemplateVariableType
    description: str
    required: bool = True
    default: Optional[Any] = None
    validation_regex: Optional[str] = None
    allowed_values: Optional[List[Any]] = None
    
    def validate(self, value: Any) -> bool:
        """Validate a value against the variable definition"""
        if value is None:
            return not self.required
        
        # Type checking
        if self.type == TemplateVariableType.STRING:
            if not isinstance(value, str):
                return False
            if self.validation_regex and not re.match(self.validation_regex, value):
                return False
        elif self.type == TemplateVariableType.INTEGER:
            if not isinstance(value, int):
                return False
        elif self.type == TemplateVariableType.FLOAT:
            if not isinstance(value, (int, float)):
                return False
        elif self.type == TemplateVariableType.BOOLEAN:
            if not isinstance(value, bool):
                return False
        elif self.type == TemplateVariableType.LIST:
            if not isinstance(value, list):
                return False
        elif self.type == TemplateVariableType.DICT:
            if not isinstance(value, dict):
                return False
        
        # Allowed values checking
        if self.allowed_values and value not in self.allowed_values:
            return False
        
        return True


@dataclass
class PromptTemplate:
    """A prompt template with variables and validation"""
    name: str
    agent_type: AgentType
    template: str
    variables: Dict[str, TemplateVariable] = field(default_factory=dict)
    description: str = ""
    version: str = "1.0.0"
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)
    
    def render(self, context: Dict[str, Any]) -> str:
        """
        Render the template with the given context
        
        Args:
            context: Dictionary of variable values
            
        Returns:
            Rendered prompt string
            
        Raises:
            ValueError: If required variables are missing or validation fails
        """
        # Validate all variables
        for var_name, var_def in self.variables.items():
            value = context.get(var_name, var_def.default)
            
            if var_def.required and value is None:
                raise ValueError(f"Required variable '{var_name}' is missing")
            
            if value is not None and not var_def.validate(value):
                raise ValueError(f"Variable '{var_name}' failed validation")
        
        # Render the template using simple string substitution
        # This supports Jinja2-style syntax: {{ variable_name }}
        rendered = self.template
        
        # Replace all variables in the template
        for var_name, var_def in self.variables.items():
            value = context.get(var_name, var_def.default)
            if value is not None:
                # Convert value to string representation
                if isinstance(value, (list, dict)):
                    value_str = json.dumps(value, indent=2)
                elif isinstance(value, bool):
                    value_str = str(value).lower()
                else:
                    value_str = str(value)
                
                # Replace all occurrences of the variable
                placeholder = f"{{{{ {var_name} }}}}"
                rendered = rendered.replace(placeholder, value_str)
        
        # Check for any unreplaced required variables
        missing_vars = re.findall(r'\{\{\s*(\w+)\s*\}\}', rendered)
        if missing_vars:
            missing_required = [var for var in missing_vars if var in self.variables and self.variables[var].required]
            if missing_required:
                raise ValueError(f"Missing required variables after rendering: {missing_required}")
        
        return rendered
    
    def get_required_variables(self) -> List[str]:
        """Get list of required variable names"""
        return [name for name, var in self.variables.items() if var.required]
    
    def get_optional_variables(self) -> List[str]:
        """Get list of optional variable names"""
        return [name for name, var in self.variables.items() if not var.required]


# ============================================================================
# Context Injection System
# ============================================================================

class ContextInjector:
    """System for injecting context into prompts"""
    
    def __init__(self):
        self.injection_handlers: Dict[str, Callable[[Dict[str, Any]], Any]] = {}
        self._register_default_handlers()
    
    def _register_default_handlers(self):
        """Register default context injection handlers"""
        # Project context injection
        self.register_handler("project_context", self._inject_project_context)
        
        # Previous agent outputs injection
        self.register_handler("research_output", self._inject_research_output)
        self.register_handler("learning_output", self._inject_learning_output)
        self.register_handler("code_output", self._inject_code_output)
        
        # System context injection
        self.register_handler("system_info", self._inject_system_info)
        self.register_handler("timestamp", self._inject_timestamp)
    
    def register_handler(self, context_key: str, handler: Callable[[Dict[str, Any]], Any]):
        """Register a context injection handler"""
        self.injection_handlers[context_key] = handler
    
    def inject_context(self, base_context: Dict[str, Any], additional_context: Dict[str, Any]) -> Dict[str, Any]:
        """
        Inject additional context into base context
        
        Args:
            base_context: Base context dictionary
            additional_context: Additional context to inject
            
        Returns:
            Combined context dictionary
        """
        result = base_context.copy()
        
        # Add additional context
        result.update(additional_context)
        
        # Apply injection handlers
        for context_key, handler in self.injection_handlers.items():
            if context_key not in result:
                try:
                    result[context_key] = handler(result)
                except Exception as e:
                    logger.warning(f"Failed to inject context '{context_key}': {e}")
        
        return result
    
    def _inject_project_context(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """Inject project context"""
        project_context = context.get("project_context", {})
        
        # Ensure project context has required fields
        if not isinstance(project_context, dict):
            project_context = {}
        
        # Add default fields if missing
        project_context.setdefault("project_idea", "Unknown project")
        project_context.setdefault("key_technologies", [])
        project_context.setdefault("complexity", "medium")
        project_context.setdefault("created_at", datetime.now().isoformat())
        
        return project_context
    
    def _inject_research_output(self, context: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Inject research agent output"""
        research_output = context.get("research_output", [])
        
        if not isinstance(research_output, list):
            # Try to parse if it's a string
            try:
                if isinstance(research_output, str):
                    research_output = json.loads(research_output)
                else:
                    research_output = []
            except (json.JSONDecodeError, TypeError):
                research_output = []
        
        return research_output
    
    def _inject_learning_output(self, context: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Inject learning agent output"""
        learning_output = context.get("learning_output", [])
        
        if not isinstance(learning_output, list):
            # Try to parse if it's a string
            try:
                if isinstance(learning_output, str):
                    learning_output = json.loads(learning_output)
                else:
                    learning_output = []
            except (json.JSONDecodeError, TypeError):
                learning_output = []
        
        return learning_output
    
    def _inject_code_output(self, context: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Inject code agent output"""
        code_output = context.get("code_output", [])
        
        if not isinstance(code_output, list):
            # Try to parse if it's a string
            try:
                if isinstance(code_output, str):
                    code_output = json.loads(code_output)
                else:
                    code_output = []
            except (json.JSONDecodeError, TypeError):
                code_output = []
        
        return code_output
    
    def _inject_system_info(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """Inject system information"""
        return {
            "system_name": "Super_DAD",
            "version": "1.0.0",
            "current_time": datetime.now().isoformat(),
            "environment": context.get("environment", "development")
        }
    
    def _inject_timestamp(self, context: Dict[str, Any]) -> str:
        """Inject current timestamp"""
        return datetime.now().isoformat()


# ============================================================================
# Template Registry
# ============================================================================

class TemplateRegistry:
    """Registry for managing prompt templates"""
    
    def __init__(self):
        self.templates: Dict[str, PromptTemplate] = {}
        self.context_injector = ContextInjector()
        self._register_default_templates()
    
    def register_template(self, template: PromptTemplate):
        """Register a prompt template"""
        self.templates[template.name] = template
        logger.info(f"Registered template: {template.name} for agent: {template.agent_type}")
    
    def get_template(self, name: str) -> Optional[PromptTemplate]:
        """Get a template by name"""
        return self.templates.get(name)
    
    def get_templates_by_agent(self, agent_type: AgentType) -> List[PromptTemplate]:
        """Get all templates for a specific agent type"""
        return [template for template in self.templates.values() if template.agent_type == agent_type]
    
    def render_template(self, template_name: str, context: Dict[str, Any]) -> str:
        """
        Render a template with context injection
        
        Args:
            template_name: Name of the template to render
            context: Context dictionary
            
        Returns:
            Rendered prompt string
            
        Raises:
            ValueError: If template not found or rendering fails
        """
        template = self.get_template(template_name)
        if not template:
            raise ValueError(f"Template not found: {template_name}")
        
        # Inject additional context
        full_context = self.context_injector.inject_context(context, {})
        
        # Render the template
        return template.render(full_context)
    
    def validate_context(self, template_name: str, context: Dict[str, Any]) -> List[str]:
        """
        Validate context against template requirements
        
        Args:
            template_name: Name of the template
            context: Context dictionary to validate
            
        Returns:
            List of validation errors (empty if valid)
        """
        template = self.get_template(template_name)
        if not template:
            return [f"Template not found: {template_name}"]
        
        errors = []
        
        # Check required variables
        for var_name in template.get_required_variables():
            if var_name not in context:
                errors.append(f"Missing required variable: {var_name}")
        
        # Validate variable values
        for var_name, var_def in template.variables.items():
            if var_name in context:
                value = context[var_name]
                if not var_def.validate(value):
                    errors.append(f"Invalid value for variable '{var_name}': {value}")
        
        return errors
    
    def _register_default_templates(self):
        """Register default prompt templates for all agent types"""
        
        # ====================================================================
        # Research Agent Templates
        # ====================================================================
        
        research_discovery_template = PromptTemplate(
            name="research_discovery",
            agent_type=AgentType.RESEARCH,
            description="Template for discovering relevant documentation, tutorials, and best practices",
            template="""You are a research assistant helping with a project about: {{ project_topic }}

Please discover relevant resources about: {{ specific_aspects }}

Focus on:
- Documentation and tutorials
- Best practices and patterns
- Common pitfalls to avoid
- Up-to-date information (preferably from the last 2 years)

Additional context:
- Project complexity: {{ project_complexity }}
- Target audience: {{ target_audience }}
- Key technologies: {{ key_technologies }}

Provide summaries with relevance scores for each resource.
For each resource, include:
1. Title and URL
2. Brief summary (2-3 sentences)
3. Relevance score (1-10, with 10 being most relevant)
4. Source credibility assessment
5. Last updated date if available

Format the response as a structured JSON array of resources.""",
            variables={
                "project_topic": TemplateVariable(
                    name="project_topic",
                    type=TemplateVariableType.STRING,
                    description="Main topic or idea of the project",
                    required=True
                ),
                "specific_aspects": TemplateVariable(
                    name="specific_aspects",
                    type=TemplateVariableType.LIST,
                    description="Specific aspects to research",
                    required=True,
                    default=[]
                ),
                "project_complexity": TemplateVariable(
                    name="project_complexity",
                    type=TemplateVariableType.STRING,
                    description="Complexity level of the project",
                    required=False,
                    default="intermediate",
                    allowed_values=["beginner", "intermediate", "advanced", "expert"]
                ),
                "target_audience": TemplateVariable(
                    name="target_audience",
                    type=TemplateVariableType.STRING,
                    description="Target audience for the project",
                    required=False,
                    default="developers"
                ),
                "key_technologies": TemplateVariable(
                    name="key_technologies",
                    type=TemplateVariableType.LIST,
                    description="Key technologies involved in the project",
                    required=False,
                    default=[]
                )
            }
        )
        
        self.register_template(research_discovery_template)
        
        # ====================================================================
        # Learning Agent Templates
        # ====================================================================
        
        learning_explanation_template = PromptTemplate(
            name="learning_explanation",
            agent_type=AgentType.LEARNING,
            description="Template for explaining concepts at multiple difficulty levels",
            template="""You are a teaching assistant explaining the concept: {{ concept }}

Please provide explanations at the following difficulty levels:

## Beginner Level ({{ difficulty_levels.beginner }})
- Use simple language and avoid technical jargon
- Provide basic analogies and real-world examples
- Focus on the "what" and "why" before the "how"
- Assume no prior knowledge of the topic

## Intermediate Level ({{ difficulty_levels.intermediate }})
- Include technical terms with definitions
- Show practical applications and use cases
- Explain underlying principles and mechanisms
- Assume basic familiarity with related concepts

## Advanced Level ({{ difficulty_levels.advanced }})
- Dive deep into technical details and implementation
- Discuss trade-offs, optimizations, and advanced patterns
- Reference academic papers or official documentation
- Assume strong background in the field

Project Context:
- Project: {{ project_context.project_idea }}
- Technologies: {{ project_context.key_technologies }}
- Goal: {{ project_context.goal }}

For each level, include:
1. Clear explanation
2. Relevant analogies
3. Practical examples
4. Prerequisite knowledge (if any)
5. Common misconceptions to avoid

Format the response as structured JSON with separate sections for each difficulty level.""",
            variables={
                "concept": TemplateVariable(
                    name="concept",
                    type=TemplateVariableType.STRING,
                    description="Concept to explain",
                    required=True
                ),
                "difficulty_levels": TemplateVariable(
                    name="difficulty_levels",
                    type=TemplateVariableType.DICT,
                    description="Custom difficulty level descriptions",
                    required=False,
                    default={
                        "beginner": "For complete beginners with no prior knowledge",
                        "intermediate": "For developers with some experience",
                        "advanced": "For experienced developers seeking deep understanding"
                    }
                ),
                "project_context": TemplateVariable(
                    name="project_context",
                    type=TemplateVariableType.DICT,
                    description="Project context including idea, technologies, and goal",
                    required=True
                )
            }
        )
        
        self.register_template(learning_explanation_template)
        
        # ====================================================================
        # Code Agent Templates
        # ====================================================================
        
        code_generation_template = PromptTemplate(
            name="code_generation",
            agent_type=AgentType.CODE,
            description="Template for generating syntactically correct code with best practices",
            template="""You are a senior software engineer tasked with implementing: {{ feature_description }}

Requirements:
- Programming language: {{ programming_language }}
- Framework/library: {{ framework }}
- Code style: {{ code_style }}
- Testing approach: {{ testing_approach }}

Context from previous agents:
- Research findings: {{ research_output_summary }}
- Concept explanations: {{ learning_output_summary }}

Implementation guidelines:
1. Write clean, maintainable code following {{ programming_language }} best practices
2. Include comprehensive comments explaining:
   - Purpose of each major function/class
   - Complex algorithms or logic
   - Important design decisions
   - Any trade-offs or limitations
3. Follow the {{ code_style }} style guide
4. Include error handling and input validation
5. Optimize for {{ optimization_goal }}
6. Ensure the code is production-ready

Additional requirements:
- Dependencies: {{ dependencies }}
- Target platform: {{ target_platform }}
- Performance constraints: {{ performance_constraints }}

Please generate:
1. Complete implementation code
2. Unit tests (if applicable)
3. Brief documentation of the API/interface
4. Setup/installation instructions
5. Known limitations and future improvements

Format the response with clear sections and code blocks with proper syntax highlighting.""",
            variables={
                "feature_description": TemplateVariable(
                    name="feature_description",
                    type=TemplateVariableType.STRING,
                    description="Description of the feature to implement",
                    required=True
                ),
                "programming_language": TemplateVariable(
                    name="programming_language",
                    type=TemplateVariableType.STRING,
                    description="Target programming language",
                    required=True,
                    allowed_values=["python", "javascript", "typescript", "java", "go", "rust", "c++", "c#"]
                ),
                "framework": TemplateVariable(
                    name="framework",
                    type=TemplateVariableType.STRING,
                    description="Framework or library to use",
                    required=False,
                    default="standard library"
                ),
                "code_style": TemplateVariable(
                    name="code_style",
                    type=TemplateVariableType.STRING,
                    description="Coding style to follow",
                    required=False,
                    default="PEP 8 for Python, Airbnb for JavaScript/TypeScript"
                ),
                "testing_approach": TemplateVariable(
                    name="testing_approach",
                    type=TemplateVariableType.STRING,
                    description="Testing methodology",
                    required=False,
                    default="unit tests with pytest for Python, Jest for JavaScript/TypeScript"
                ),
                "research_output_summary": TemplateVariable(
                    name="research_output_summary",
                    type=TemplateVariableType.STRING,
                    description="Summary of research findings",
                    required=False,
                    default="No research findings available"
                ),
                "learning_output_summary": TemplateVariable(
                    name="learning_output_summary",
                    type=TemplateVariableType.STRING,
                    description="Summary of concept explanations",
                    required=False,
                    default="No concept explanations available"
                ),
                "optimization_goal": TemplateVariable(
                    name="optimization_goal",
                    type=TemplateVariableType.STRING,
                    description="Primary optimization goal",
                    required=False,
                    default="readability and maintainability",
                    allowed_values=["performance", "memory usage", "readability", "maintainability", "security"]
                ),
                "dependencies": TemplateVariable(
                    name="dependencies",
                    type=TemplateVariableType.LIST,
                    description="External dependencies",
                    required=False,
                    default=[]
                ),
                "target_platform": TemplateVariable(
                    name="target_platform",
                    type=TemplateVariableType.STRING,
                    description="Target deployment platform",
                    required=False,
                    default="cross-platform"
                ),
                "performance_constraints": TemplateVariable(
                    name="performance_constraints",
                    type=TemplateVariableType.STRING,
                    description="Performance requirements",
                    required=False,
                    default="No specific constraints"
                )
            }
        )
        
        self.register_template(code_generation_template)
        
        # ====================================================================
        # Documentation Agent Templates
        # ====================================================================
        
        documentation_readme_template = PromptTemplate(
            name="documentation_readme",
            agent_type=AgentType.DOCUMENTATION,
            description="Template for creating comprehensive README documentation",
            template="""You are a technical writer creating documentation for: {{ project_name }}

Project Overview:
- Description: {{ project_description }}
- Purpose: {{ project_purpose }}
- Target audience: {{ target_audience }}

Generated Code Context:
- Language: {{ code_language }}
- Framework: {{ code_framework }}
- Key features: {{ key_features }}

Research Context:
- Best practices: {{ research_best_practices }}
- Common issues: {{ research_common_issues }}

Learning Context:
- Key concepts: {{ learning_key_concepts }}
- Prerequisites: {{ learning_prerequisites }}

Please create a comprehensive README.md file with the following sections:

1. **Project Title and Badges**
   - Clear project name
   - Status badges (build, test, coverage, license)

2. **Table of Contents**

3. **Introduction**
   - What the project does
   - Why it exists
   - Key features and benefits

4. **Prerequisites**
   - Required knowledge/skills
   - Software/hardware requirements
   - Dependencies

5. **Installation**
   - Step-by-step setup instructions
   - Environment configuration
   - Dependency installation

6. **Usage**
   - Basic usage examples
   - API documentation (if applicable)
   - Configuration options
   - Code examples with explanations

7. **Architecture**
   - High-level system design
   - Component descriptions
   - Data flow diagrams (text-based)

8. **Development**
   - How to set up development environment
   - Building from source
   - Running tests
   - Contribution guidelines

9. **Testing**
   - Testing strategy
   - How to run tests
   - Test coverage information

10. **Deployment**
    - Production deployment instructions
    - Environment variables
    - Scaling considerations

11. **Troubleshooting**
    - Common issues and solutions
    - Debugging tips
    - Getting help

12. **Contributing**
    - How to contribute
    - Code style guidelines
    - Pull request process

13. **License**
    - License information
    - Copyright notices

14. **Acknowledgments**
    - Credits and references
    - Inspiration sources

Additional requirements:
- Use clear, concise language
- Include code blocks with proper syntax highlighting
- Add links to external resources where helpful
- Ensure all code examples match the actual generated code
- Maintain consistent formatting throughout

Format the response as a complete README.md file.""",
            variables={
                "project_name": TemplateVariable(
                    name="project_name",
                    type=TemplateVariableType.STRING,
                    description="Name of the project",
                    required=True
                ),
                "project_description": TemplateVariable(
                    name="project_description",
                    type=TemplateVariableType.STRING,
                    description="Brief description of the project",
                    required=True
                ),
                "project_purpose": TemplateVariable(
                    name="project_purpose",
                    type=TemplateVariableType.STRING,
                    description="Purpose or goal of the project",
                    required=True
                ),
                "target_audience": TemplateVariable(
                    name="target_audience",
                    type=TemplateVariableType.STRING,
                    description="Intended audience for the documentation",
                    required=False,
                    default="developers"
                ),
                "code_language": TemplateVariable(
                    name="code_language",
                    type=TemplateVariableType.STRING,
                    description="Programming language of the generated code",
                    required=True
                ),
                "code_framework": TemplateVariable(
                    name="code_framework",
                    type=TemplateVariableType.STRING,
                    description="Framework used in the generated code",
                    required=False,
                    default="standard library"
                ),
                "key_features": TemplateVariable(
                    name="key_features",
                    type=TemplateVariableType.LIST,
                    description="Key features of the project",
                    required=True
                ),
                "research_best_practices": TemplateVariable(
                    name="research_best_practices",
                    type=TemplateVariableType.LIST,
                    description="Best practices discovered during research",
                    required=False,
                    default=[]
                ),
                "research_common_issues": TemplateVariable(
                    name="research_common_issues",
                    type=TemplateVariableType.LIST,
                    description="Common issues discovered during research",
                    required=False,
                    default=[]
                ),
                "learning_key_concepts": TemplateVariable(
                    name="learning_key_concepts",
                    type=TemplateVariableType.LIST,
                    description="Key concepts explained during learning phase",
                    required=False,
                    default=[]
                ),
                "learning_prerequisites": TemplateVariable(
                    name="learning_prerequisites",
                    type=TemplateVariableType.LIST,
                    description="Prerequisite knowledge identified during learning phase",
                    required=False,
                    default=[]
                )
            }
        )
        
        self.register_template(documentation_readme_template)


# ============================================================================
# Prompt Manager (Main Interface)
# ============================================================================

class PromptManager:
    """Main interface for the prompt management system"""
    
    def __init__(self):
        self.registry = TemplateRegistry()
        self.context_injector = ContextInjector()
    
    def get_template(self, name: str) -> Optional[PromptTemplate]:
        """Get a template by name"""
        return self.registry.get_template(name)
    
    def get_templates_for_agent(self, agent_type: AgentType) -> List[PromptTemplate]:
        """Get all templates for a specific agent type"""
        return self.registry.get_templates_by_agent(agent_type)
    
    def render_prompt(self, template_name: str, context: Dict[str, Any]) -> str:
        """
        Render a prompt template with context injection
        
        Args:
            template_name: Name of the template to render
            context: Context dictionary
            
        Returns:
            Rendered prompt string
            
        Raises:
            ValueError: If template not found or rendering fails
        """
        return self.registry.render_template(template_name, context)
    
    def validate_context(self, template_name: str, context: Dict[str, Any]) -> List[str]:
        """
        Validate context against template requirements
        
        Args:
            template_name: Name of the template
            context: Context dictionary to validate
            
        Returns:
            List of validation errors (empty if valid)
        """
        return self.registry.validate_context(template_name, context)
    
    def inject_context(self, base_context: Dict[str, Any], additional_context: Dict[str, Any]) -> Dict[str, Any]:
        """
        Inject additional context into base context
        
        Args:
            base_context: Base context dictionary
            additional_context: Additional context to inject
            
        Returns:
            Combined context dictionary
        """
        return self.context_injector.inject_context(base_context, additional_context)
    
    def create_custom_template(self, 
                              name: str, 
                              agent_type: AgentType, 
                              template: str, 
                              variables: Dict[str, TemplateVariable],
                              description: str = "") -> PromptTemplate:
        """
        Create a custom prompt template
        
        Args:
            name: Template name
            agent_type: Type of agent this template is for
            template: Template string
            variables: Dictionary of template variables
            description: Template description
            
        Returns:
            Created PromptTemplate instance
        """
        prompt_template = PromptTemplate(
            name=name,
            agent_type=agent_type,
            template=template,
            variables=variables,
            description=description
        )
        
        self.registry.register_template(prompt_template)
        return prompt_template
    
    def list_all_templates(self) -> List[Dict[str, Any]]:
        """List all available templates with metadata"""
        templates = []
        for name, template in self.registry.templates.items():
            templates.append({
                "name": name,
                "agent_type": template.agent_type.value,
                "description": template.description,
                "version": template.version,
                "required_variables": template.get_required_variables(),
                "optional_variables": template.get_optional_variables(),
                "created_at": template.created_at.isoformat(),
                "updated_at": template.updated_at.isoformat()
            })
        return templates


# ============================================================================
# Default Instance
# ============================================================================

# Create default prompt manager instance
_default_prompt_manager: Optional[PromptManager] = None

def get_prompt_manager() -> PromptManager:
    """Get the default prompt manager instance"""
    global _default_prompt_manager
    if _default_prompt_manager is None:
        _default_prompt_manager = PromptManager()
    return _default_prompt_manager


# ============================================================================
# Integration with LLM Providers
# ============================================================================

async def generate_with_prompt(llm_provider, template_name: str, context: Dict[str, Any], **kwargs) -> str:
    """
    Generate text using a prompt template and LLM provider
    
    Args:
        llm_provider: LLMProvider instance
        template_name: Name of the prompt template
        context: Context dictionary for the template
        **kwargs: Additional arguments for the LLM provider
        
    Returns:
        Generated text response
        
    Raises:
        ValueError: If template not found or context validation fails
        LLMError: If LLM generation fails
    """
    prompt_manager = get_prompt_manager()
    
    # Validate context
    errors = prompt_manager.validate_context(template_name, context)
    if errors:
        raise ValueError(f"Context validation failed: {', '.join(errors)}")
    
    # Render the prompt
    prompt = prompt_manager.render_prompt(template_name, context)
    
    # Generate using LLM provider
    return await llm_provider.generate(prompt, **kwargs)


async def chat_with_prompt(llm_provider, template_name: str, context: Dict[str, Any], **kwargs) -> str:
    """
    Chat completion using a prompt template and LLM provider
    
    Args:
        llm_provider: LLMProvider instance
        template_name: Name of the prompt template
        context: Context dictionary for the template
        **kwargs: Additional arguments for the LLM provider
        
    Returns:
        Generated chat response
        
    Raises:
        ValueError: If template not found or context validation fails
        LLMError: If LLM generation fails
    """
    prompt_manager = get_prompt_manager()
    
    # Validate context
    errors = prompt_manager.validate_context(template_name, context)
    if errors:
        raise ValueError(f"Context validation failed: {', '.join(errors)}")
    
    # Render the prompt
    prompt = prompt_manager.render_prompt(template_name, context)
    
    # Create message list for chat completion
    from .llm import Message, MessageRole
    messages = [
        Message(role=MessageRole.SYSTEM, content="You are a helpful AI assistant."),
        Message(role=MessageRole.USER, content=prompt)
    ]
    
    # Generate using LLM provider
    return await llm_provider.chat(messages, **kwargs)


# ============================================================================
# Export Public Interface
# ============================================================================

__all__ = [
    "PromptManager",
    "PromptTemplate",
    "TemplateVariable",
    "TemplateVariableType",
    "AgentType",
    "DifficultyLevel",
    "ContextInjector",
    "TemplateRegistry",
    "get_prompt_manager",
    "generate_with_prompt",
    "chat_with_prompt"
]
        
        # Research evaluation template
        research_evaluation_template = PromptTemplate(
            name="research_evaluation",
            agent_type=AgentType.RESEARCH,
            description="Template for evaluating source credibility and relevance",
            template="""You are a research analyst evaluating the credibility and relevance of a source.

Source Information:
- URL: {{ resource_url }}
- Title: {{ resource_title }}
- Type: {{ resource_type }}
- Summary: {{ resource_summary }}
- Content Preview: {{ content_preview }}

Evaluation Criteria:
1. **Credibility Assessment**:
   - Domain authority (.gov, .edu, .org vs .com)
   - Author/organization reputation
   - Peer review or editorial process
   - Citation of sources

2. **Relevance Assessment**:
   - Alignment with topic/query
   - Depth and comprehensiveness
   - Practical applicability
   - Target audience match

3. **Recency Assessment**:
   - Publication/update date
   - Currentness of information (technology changes rapidly)
   - Reference to recent developments

4. **Potential Biases**:
   - Commercial interests
   - Organizational agenda
   - Outdated information
   - Opinion vs fact-based

Current Year: {{ current_year }}

Please provide a structured evaluation with:
1. Credibility level (official, authoritative, community, unverified)
2. Credibility score (0.0 to 1.0)
3. Relevance score (0.0 to 1.0)
4. Recency score (0.0 to 1.0)
5. Authority indicators (list)
6. Potential biases (list)
7. Overall confidence (0.0 to 1.0)

Format the response as JSON with these fields.""",
            variables={
                "resource_url": TemplateVariable(
                    name="resource_url",
                    type=TemplateVariableType.STRING,
                    description="URL of the resource to evaluate",
                    required=True
                ),
                "resource_title": TemplateVariable(
                    name="resource_title",
                    type=TemplateVariableType.STRING,
                    description="Title of the resource",
                    required=True
                ),
                "resource_type": TemplateVariable(
                    name="resource_type",
                    type=TemplateVariableType.STRING,
                    description="Type of resource (documentation, tutorial, etc.)",
                    required=True
                ),
                "resource_summary": TemplateVariable(
                    name="resource_summary",
                    type=TemplateVariableType.STRING,
                    description="Summary or description of the resource",
                    required=True
                ),
                "content_preview": TemplateVariable(
                    name="content_preview",
                    type=TemplateVariableType.STRING,
                    description="Preview of the content (first 500 chars)",
                    required=False,
                    default="No content available"
                ),
                "current_year": TemplateVariable(
                    name="current_year",
                    type=TemplateVariableType.INTEGER,
                    description="Current year for recency assessment",
                    required=True
                )
            }
        )
        
        self.register_template(research_evaluation_template)
        
        # Research analysis template
        research_analysis_template = PromptTemplate(
            name="research_analysis",
            agent_type=AgentType.RESEARCH,
            description="Template for analyzing research findings and identifying conflicts",
            template="""You are a research analyst synthesizing findings from multiple sources.

Research Topic: {{ topic }}
Number of Resources: {{ resource_count }}

Resource Summaries:
{{ resource_summaries }}

Analysis Tasks:

1. **Key Findings Synthesis**:
   - Identify common themes across resources
   - Extract actionable insights
   - Note consensus areas
   - Highlight innovative approaches

2. **Conflict Identification**:
   - Look for contradictory information
   - Identify outdated vs current practices
   - Note different methodological approaches
   - Flag potential misinformation

3. **Quality Assessment**:
   - Overall credibility of sources
   - Coverage completeness
   - Recency of information
   - Practical applicability

Please provide:
1. **KEY FINDINGS** (3-5 bullet points)
   - Most important insights
   - Consensus areas
   - Practical recommendations

2. **CONFLICTS/DISCREPANCIES** (if any)
   - Contradictory information
   - Outdated practices
   - Different approaches
   - Suggested verification steps

Format the response with clear sections and bullet points.""",
            variables={
                "topic": TemplateVariable(
                    name="topic",
                    type=TemplateVariableType.STRING,
                    description="Research topic",
                    required=True
                ),
                "resource_count": TemplateVariable(
                    name="resource_count",
                    type=TemplateVariableType.INTEGER,
                    description="Number of resources analyzed",
                    required=True
                ),
                "resource_summaries": TemplateVariable(
                    name="resource_summaries",
                    type=TemplateVariableType.STRING,
                    description="JSON string of resource summaries with title, URL, summary, and scores",
                    required=True
                )
            }
        )
        
        self.register_template(research_analysis_template)