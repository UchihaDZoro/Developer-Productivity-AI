"""
Code Agent for Super_DAD

This module implements the Code Agent responsible for generating code 
and implementation guidance with best practices and documentation.

Validates: Requirements 5.1, 5.2, 5.3, 5.4
"""

import asyncio
import logging
import json
import re
import ast
import hashlib
from datetime import datetime, timezone
from typing import List, Optional, Dict, Any, Tuple
from enum import Enum
from dataclasses import dataclass, field
from abc import ABC, abstractmethod

import redis.asyncio as redis
from pydantic import BaseModel, Field

from ..core.llm import LLMProvider, Message, MessageRole, get_default_provider
from ..core.prompts import get_prompt_manager, AgentType
from ..config import settings

logger = logging.getLogger(__name__)


# ============================================================================
# Data Models
# ============================================================================

class ProgrammingLanguage(str, Enum):
    """Supported programming languages"""
    PYTHON = "python"
    JAVASCRIPT = "javascript"
    TYPESCRIPT = "typescript"
    JAVA = "java"
    CPP = "cpp"
    GO = "go"
    RUST = "rust"
    CSHARP = "csharp"
    PHP = "php"
    RUBY = "ruby"
    SWIFT = "swift"
    KOTLIN = "kotlin"
    HTML = "html"
    CSS = "css"
    SQL = "sql"
    BASH = "bash"
    DOCKERFILE = "dockerfile"
    YAML = "yaml"
    JSON = "json"
    MARKDOWN = "markdown"


class CodeQuality(str, Enum):
    """Code quality levels"""
    PROTOTYPE = "prototype"  # Quick and dirty, minimal validation
    PRODUCTION = "production"  # Production-ready with error handling
    ENTERPRISE = "enterprise"  # Enterprise-grade with comprehensive features


@dataclass
class Limitation:
    """Limitation or trade-off in generated code"""
    description: str
    impact: str  # "minor", "moderate", "major"
    workaround: Optional[str] = None
    fix_priority: str = "low"  # "low", "medium", "high", "critical"
    
    def __post_init__(self):
        """Validate fields after initialization"""
        valid_impact = ["minor", "moderate", "major"]
        if self.impact not in valid_impact:
            raise ValueError(f"Impact must be one of {valid_impact}, got {self.impact}")
        
        valid_priority = ["low", "medium", "high", "critical"]
        if self.fix_priority not in valid_priority:
            raise ValueError(f"Fix priority must be one of {valid_priority}, got {self.fix_priority}")
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization"""
        return {
            "description": self.description,
            "impact": self.impact,
            "workaround": self.workaround,
            "fix_priority": self.fix_priority
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Limitation":
        """Create from dictionary"""
        return cls(
            description=data["description"],
            impact=data.get("impact", "moderate"),
            workaround=data.get("workaround"),
            fix_priority=data.get("fix_priority", "low")
        )


@dataclass
class CodeArtifact:
    """Generated code from Code Agent"""
    language: ProgrammingLanguage
    code: str
    file_name: str
    dependencies: List[str]
    comments: Dict[int, str]  # line number to comment
    limitations: List[Limitation]
    best_practices_applied: List[str]
    generated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    
    def __post_init__(self):
        """Validate language after initialization"""
        if not isinstance(self.language, ProgrammingLanguage):
            try:
                self.language = ProgrammingLanguage(self.language)
            except ValueError:
                raise ValueError(f"Invalid programming language: {self.language}")
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization"""
        return {
            "language": self.language.value,
            "code": self.code,
            "file_name": self.file_name,
            "dependencies": self.dependencies,
            "comments": self.comments,
            "limitations": [l.to_dict() for l in self.limitations],
            "best_practices_applied": self.best_practices_applied,
            "generated_at": self.generated_at.isoformat()
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "CodeArtifact":
        """Create from dictionary"""
        return cls(
            language=ProgrammingLanguage(data["language"]),
            code=data["code"],
            file_name=data["file_name"],
            dependencies=data.get("dependencies", []),
            comments=data.get("comments", {}),
            limitations=[Limitation.from_dict(l) for l in data.get("limitations", [])],
            best_practices_applied=data.get("best_practices_applied", []),
            generated_at=datetime.fromisoformat(data["generated_at"]) if data.get("generated_at") else datetime.now(timezone.utc)
        )


@dataclass
class CodeRequirements:
    """Requirements for code generation"""
    functionality: str
    language: ProgrammingLanguage
    quality_level: CodeQuality = CodeQuality.PRODUCTION
    constraints: List[str] = field(default_factory=list)  # e.g., "no external dependencies", "must be async"
    performance_requirements: Optional[List[str]] = None
    security_requirements: Optional[List[str]] = None
    test_requirements: Optional[List[str]] = None
    
    def __post_init__(self):
        """Validate fields after initialization"""
        if not isinstance(self.language, ProgrammingLanguage):
            try:
                self.language = ProgrammingLanguage(self.language)
            except ValueError:
                raise ValueError(f"Invalid programming language: {self.language}")
        
        if not isinstance(self.quality_level, CodeQuality):
            try:
                self.quality_level = CodeQuality(self.quality_level)
            except ValueError:
                raise ValueError(f"Invalid quality level: {self.quality_level}")
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization"""
        return {
            "functionality": self.functionality,
            "language": self.language.value,
            "quality_level": self.quality_level.value,
            "constraints": self.constraints,
            "performance_requirements": self.performance_requirements or [],
            "security_requirements": self.security_requirements or [],
            "test_requirements": self.test_requirements or []
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "CodeRequirements":
        """Create from dictionary"""
        return cls(
            functionality=data["functionality"],
            language=ProgrammingLanguage(data["language"]),
            quality_level=CodeQuality(data.get("quality_level", CodeQuality.PRODUCTION.value)),
            constraints=data.get("constraints", []),
            performance_requirements=data.get("performance_requirements"),
            security_requirements=data.get("security_requirements"),
            test_requirements=data.get("test_requirements")
        )


@dataclass
class ProjectContext:
    """Context about the project for personalized code generation"""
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


# ============================================================================
# Code Analysis and Validation
# ============================================================================

class CodeAnalyzer:
    """Analyzes code for syntax, style, and best practices"""
    
    @staticmethod
    def validate_syntax(code: str, language: ProgrammingLanguage) -> Tuple[bool, Optional[str]]:
        """
        Validate code syntax for the given language
        
        Args:
            code: Code to validate
            language: Programming language
            
        Returns:
            Tuple of (is_valid, error_message)
        """
        if not code or not code.strip():
            return False, "Code cannot be empty"
        
        if language == ProgrammingLanguage.PYTHON:
            return CodeAnalyzer._validate_python_syntax(code)
        elif language == ProgrammingLanguage.JAVASCRIPT:
            return CodeAnalyzer._validate_javascript_syntax(code)
        elif language == ProgrammingLanguage.JSON:
            return CodeAnalyzer._validate_json_syntax(code)
        elif language == ProgrammingLanguage.YAML:
            return CodeAnalyzer._validate_yaml_syntax(code)
        else:
            # For other languages, do basic validation
            return CodeAnalyzer._validate_basic_syntax(code)
    
    @staticmethod
    def _validate_python_syntax(code: str) -> Tuple[bool, Optional[str]]:
        """Validate Python syntax"""
        try:
            ast.parse(code)
            return True, None
        except SyntaxError as e:
            return False, f"Python syntax error: {e}"
        except Exception as e:
            return False, f"Python validation error: {e}"
    
    @staticmethod
    def _validate_javascript_syntax(code: str) -> Tuple[bool, Optional[str]]:
        """Validate JavaScript syntax (basic validation)"""
        # Check for basic JavaScript patterns
        if "function" in code or "const" in code or "let" in code or "var" in code:
            # Basic check for balanced braces
            if code.count("{") != code.count("}"):
                return False, "JavaScript syntax error: Unbalanced braces"
            if code.count("(") != code.count(")"):
                return False, "JavaScript syntax error: Unbalanced parentheses"
            return True, None
        return False, "JavaScript syntax error: No valid JavaScript constructs found"
    
    @staticmethod
    def _validate_json_syntax(code: str) -> Tuple[bool, Optional[str]]:
        """Validate JSON syntax"""
        try:
            json.loads(code)
            return True, None
        except json.JSONDecodeError as e:
            return False, f"JSON syntax error: {e}"
    
    @staticmethod
    def _validate_yaml_syntax(code: str) -> Tuple[bool, Optional[str]]:
        """Validate YAML syntax (basic validation)"""
        # Basic YAML validation - check for key-value pairs
        lines = code.strip().split("\n")
        for line in lines:
            if line.strip() and ":" in line:
                return True, None
        return False, "YAML syntax error: No valid YAML key-value pairs found"
    
    @staticmethod
    def _validate_basic_syntax(code: str) -> Tuple[bool, Optional[str]]:
        """Basic syntax validation for any language"""
        if not code or not code.strip():
            return False, "Code cannot be empty"
        
        # Check for balanced braces and parentheses
        if code.count("{") != code.count("}"):
            return False, "Syntax error: Unbalanced braces"
        if code.count("(") != code.count(")"):
            return False, "Syntax error: Unbalanced parentheses"
        if code.count("[") != code.count("]"):
            return False, "Syntax error: Unbalanced brackets"
        
        return True, None
    
    @staticmethod
    def detect_language(code: str) -> ProgrammingLanguage:
        """
        Detect programming language from code
        
        Args:
            code: Code to analyze
            
        Returns:
            Detected programming language
        """
        code_lower = code.lower()
        
        # Python detection
        if any(keyword in code_lower for keyword in ["def ", "import ", "from ", "class ", "print("]):
            return ProgrammingLanguage.PYTHON
        
        # JavaScript/TypeScript detection
        if any(keyword in code_lower for keyword in ["function ", "const ", "let ", "var ", "console.log"]):
            if "typescript" in code_lower or ": string" in code or ": number" in code:
                return ProgrammingLanguage.TYPESCRIPT
            return ProgrammingLanguage.JAVASCRIPT
        
        # HTML detection
        if any(tag in code_lower for tag in ["<html>", "<div>", "<p>", "<body>"]):
            return ProgrammingLanguage.HTML
        
        # CSS detection
        if "{" in code and "}" in code and ":" in code and ";" in code and not code_lower.startswith("{"):
            return ProgrammingLanguage.CSS
        
        # SQL detection
        if any(keyword in code_lower for keyword in ["select ", "from ", "where ", "insert ", "update ", "delete "]):
            return ProgrammingLanguage.SQL
        
        # JSON detection
        if code.strip().startswith("{") and code.strip().endswith("}"):
            try:
                json.loads(code)
                return ProgrammingLanguage.JSON
            except:
                pass
        
        # Default to Python
        return ProgrammingLanguage.PYTHON
    
    @staticmethod
    def extract_comments(code: str, language: ProgrammingLanguage) -> Dict[int, str]:
        """
        Extract comments from code
        
        Args:
            code: Code to analyze
            language: Programming language
            
        Returns:
            Dictionary mapping line numbers to comments
        """
        comments = {}
        lines = code.split("\n")
        
        for i, line in enumerate(lines, 1):
            line_stripped = line.strip()
            
            if language == ProgrammingLanguage.PYTHON:
                if line_stripped.startswith("#"):
                    comment = line_stripped[1:].strip()
                    if comment:
                        comments[i] = comment
            elif language in [ProgrammingLanguage.JAVASCRIPT, ProgrammingLanguage.TYPESCRIPT, ProgrammingLanguage.JAVA, 
                            ProgrammingLanguage.CPP, ProgrammingLanguage.CSHARP, ProgrammingLanguage.GO, 
                            ProgrammingLanguage.RUST, ProgrammingLanguage.SWIFT, ProgrammingLanguage.KOTLIN]:
                # Single line comments
                if line_stripped.startswith("//"):
                    comment = line_stripped[2:].strip()
                    if comment:
                        comments[i] = comment
                # Multi-line comment start
                elif line_stripped.startswith("/*"):
                    comment = line_stripped[2:].strip()
                    if comment and not comment.endswith("*/"):
                        comments[i] = comment
            elif language == ProgrammingLanguage.HTML:
                if line_stripped.startswith("<!--"):
                    comment = line_stripped[4:].strip()
                    if comment and not comment.endswith("-->"):
                        comments[i] = comment
        
        return comments
    
    @staticmethod
    def check_best_practices(code: str, language: ProgrammingLanguage) -> List[str]:
        """
        Check code against language-specific best practices
        
        Args:
            code: Code to analyze
            language: Programming language
            
        Returns:
            List of best practices applied
        """
        best_practices = []
        
        if language == ProgrammingLanguage.PYTHON:
            # Python best practices
            if "import " in code and "from " in code:
                best_practices.append("Uses explicit imports")
            if "def " in code and "->" in code:
                best_practices.append("Uses type hints")
            if "try:" in code and "except " in code:
                best_practices.append("Includes error handling")
            if "__name__" in code and "__main__" in code:
                best_practices.append("Includes main guard")
            if "class " in code and "def __init__" in code:
                best_practices.append("Uses class-based structure")
        
        elif language in [ProgrammingLanguage.JAVASCRIPT, ProgrammingLanguage.TYPESCRIPT]:
            # JavaScript/TypeScript best practices
            if "const " in code or "let " in code:
                best_practices.append("Uses modern variable declarations (const/let)")
            if "function " in code or "=>" in code:
                best_practices.append("Uses function declarations or arrow functions")
            if "try {" in code and "catch " in code:
                best_practices.append("Includes error handling")
            if "export " in code or "module.exports" in code:
                best_practices.append("Uses module exports")
            if language == ProgrammingLanguage.TYPESCRIPT and (": string" in code or ": number" in code):
                best_practices.append("Uses TypeScript type annotations")
        
        # General best practices
        lines = code.split("\n")
        if len(lines) <= 50:
            best_practices.append("Maintains reasonable function/module size")
        
        # Check for documentation
        if any(line.strip().startswith(("#", "//", "/*", "<!--")) for line in lines[:5]):
            best_practices.append("Includes documentation/comments")
        
        return best_practices


# ============================================================================
# Code Agent Implementation
# ============================================================================

class CodeAgent:
    """
    Code Agent for generating code and implementation guidance.
    
    Responsibilities:
    - Produce syntactically correct code in appropriate languages
    - Follow established coding standards and best practices
    - Include comprehensive comments explaining logic and purpose
    - Document limitations, trade-offs, and optimization opportunities
    - Provide code analysis and improvement suggestions
    """
    
    def __init__(
        self,
        llm_provider: Optional[LLMProvider] = None,
        redis_client: Optional[redis.Redis] = None,
        cache_ttl: int = 3600  # 1 hour default
    ):
        """
        Initialize Code Agent
        
        Args:
            llm_provider: LLM provider for generating code
            redis_client: Redis client for caching
            cache_ttl: Cache TTL in seconds
        """
        self.llm_provider = llm_provider
        self.redis_client = redis_client
        self.cache_ttl = cache_ttl
        self.prompt_manager = get_prompt_manager()
        self.code_analyzer = CodeAnalyzer()
        
        # Initialize Redis client if not provided but URL is configured
        if not self.redis_client and settings.REDIS_URL:
            try:
                self.redis_client = redis.from_url(
                    settings.REDIS_URL,
                    max_connections=settings.REDIS_POOL_SIZE,
                    decode_responses=False  # We'll handle encoding/decoding ourselves
                )
                logger.info(f"Connected to Redis at {settings.REDIS_URL}")
            except Exception as e:
                logger.warning(f"Failed to connect to Redis: {e}. Caching disabled.")
                self.redis_client = None
        elif self.redis_client:
            logger.info("Using provided Redis client for caching")
        else:
            logger.info("Redis caching disabled (no Redis client or URL configured)")
    
    async def __aenter__(self):
        """Async context manager entry"""
        if not self.llm_provider:
            self.llm_provider = await get_default_provider()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit"""
        if self.redis_client:
            await self.redis_client.close()
    
    async def generate_code(
        self, 
        requirements: CodeRequirements, 
        context: Optional[ProjectContext] = None
    ) -> CodeArtifact:
        """
        Generate code based on requirements and context
        
        Args:
            requirements: Code requirements including functionality and language
            context: Project context for personalized code generation
            
        Returns:
            CodeArtifact with generated code, comments, and limitations
            
        Raises:
            ValueError: If requirements are invalid
        """
        if not requirements or not requirements.functionality:
            raise ValueError("Code requirements cannot be empty")
        
        logger.info(f"Generating code for: {requirements.functionality} in {requirements.language.value}")
        
        # Check cache first
        cache_key = self._get_cache_key("generate", requirements, context)
        cached_artifact = await self._get_cached_artifact(cache_key)
        if cached_artifact:
            logger.info(f"Returning cached code for: {requirements.functionality}")
            return cached_artifact
        
        # Generate code using LLM
        code = await self._generate_code_with_llm(requirements, context)
        
        # Validate syntax
        is_valid, error = self.code_analyzer.validate_syntax(code, requirements.language)
        if not is_valid:
            logger.warning(f"Generated code has syntax issues: {error}")
            # Try to fix or generate fallback
            code = await self._generate_fallback_code(requirements, context, error)
        
        # Apply best practices
        code_with_best_practices = await self.apply_best_practices(code, requirements.language.value)
        
        # Add comments
        explanation = f"Implementation of {requirements.functionality} for {context.project_idea if context else 'the project'}"
        code_with_comments = await self.add_comments(code_with_best_practices, explanation)
        
        # Extract comments
        comments = self.code_analyzer.extract_comments(code_with_comments, requirements.language)
        
        # Check best practices applied
        best_practices = self.code_analyzer.check_best_practices(code_with_comments, requirements.language)
        
        # Document limitations
        limitations = await self.document_limitations(code_with_comments)
        
        # Determine file name
        file_name = self._generate_file_name(requirements, context)
        
        # Determine dependencies
        dependencies = self._extract_dependencies(code_with_comments, requirements.language)
        
        # Create code artifact
        artifact = CodeArtifact(
            language=requirements.language,
            code=code_with_comments,
            file_name=file_name,
            dependencies=dependencies,
            comments=comments,
            limitations=limitations,
            best_practices_applied=best_practices
        )
        
        # Cache the artifact
        if self.redis_client:
            await self._cache_artifact(cache_key, artifact)
        
        logger.info(f"Generated code artifact: {file_name} with {len(limitations)} limitations, "
                   f"{len(best_practices)} best practices applied")
        return artifact
    
    async def apply_best_practices(self, code: str, language: str) -> str:
        """
        Apply language-specific best practices to code
        
        Args:
            code: Code to improve
            language: Programming language name or ProgrammingLanguage enum
            
        Returns:
            Improved code with best practices applied
            
        Raises:
            ValueError: If code or language is invalid
        """
        if not code or not code.strip():
            raise ValueError("Code cannot be empty")
        
        # Convert language string to enum if needed
        if isinstance(language, str):
            try:
                language_enum = ProgrammingLanguage(language.lower())
            except ValueError:
                # If not a valid enum, try to detect language
                language_enum = self.code_analyzer.detect_language(code)
        else:
            language_enum = language
        
        logger.info(f"Applying best practices to {language_enum.value} code")
        
        # Check cache first
        cache_key = self._get_cache_key("best_practices", code, language_enum.value)
        cached_code = await self._get_cached_code(cache_key)
        if cached_code:
            logger.info("Returning cached code with best practices")
            return cached_code
        
        # Use LLM to apply best practices
        improved_code = await self._apply_best_practices_with_llm(code, language_enum)
        
        # Validate the improved code
        is_valid, error = self.code_analyzer.validate_syntax(improved_code, language_enum)
        if not is_valid:
            logger.warning(f"Best practices application resulted in invalid code: {error}")
            # Fall back to original code
            improved_code = code
        
        # Cache the improved code
        if self.redis_client:
            await self._cache_code(cache_key, improved_code)
        
        return improved_code
    
    async def add_comments(self, code: str, explanation: str) -> str:
        """
        Add explanatory comments to generated code
        
        Args:
            code: Code to comment
            explanation: Explanation of what the code does
            
        Returns:
            Code with added comments
            
        Raises:
            ValueError: If code is empty
        """
        if not code or not code.strip():
            raise ValueError("Code cannot be empty")
        
        logger.info("Adding comments to code")
        
        # Check cache first
        cache_key = self._get_cache_key("comments", code, explanation)
        cached_code = await self._get_cached_code(cache_key)
        if cached_code:
            logger.info("Returning cached code with comments")
            return cached_code
        
        # Detect language
        language = self.code_analyzer.detect_language(code)
        
        # Use LLM to add comments
        commented_code = await self._add_comments_with_llm(code, explanation, language)
        
        # Validate the commented code
        is_valid, error = self.code_analyzer.validate_syntax(commented_code, language)
        if not is_valid:
            logger.warning(f"Comment addition resulted in invalid code: {error}")
            # Fall back to original code
            commented_code = code
        
        # Cache the commented code
        if self.redis_client:
            await self._cache_code(cache_key, commented_code)
        
        return commented_code
    
    async def document_limitations(self, code: str) -> List[Limitation]:
        """
        Document known limitations and trade-offs
        
        Args:
            code: Code to analyze for limitations
            
        Returns:
            List of Limitation objects describing code limitations
            
        Raises:
            ValueError: If code is empty
        """
        if not code or not code.strip():
            raise ValueError("Code cannot be empty")
        
        logger.info("Documenting code limitations")
        
        # Check cache first
        cache_key = self._get_cache_key("limitations", code)
        cached_limitations = await self._get_cached_limitations(cache_key)
        if cached_limitations:
            logger.info("Returning cached limitations")
            return cached_limitations
        
        # Detect language
        language = self.code_analyzer.detect_language(code)
        
        # Use LLM to identify limitations
        limitations = await self._identify_limitations_with_llm(code, language)
        
        # Add any automatically detected limitations
        auto_limitations = self._detect_limitations_automatically(code, language)
        limitations.extend(auto_limitations)
        
        # Cache the limitations
        if self.redis_client:
            await self._cache_limitations(cache_key, limitations)
        
        logger.info(f"Documented {len(limitations)} limitations")
        return limitations
    
    # ========================================================================
    # Helper Methods
    # ========================================================================
    
    async def _generate_code_with_llm(
        self, 
        requirements: CodeRequirements, 
        context: Optional[ProjectContext]
    ) -> str:
        """Use LLM to generate code based on requirements"""
        try:
            # Prepare prompt context
            prompt_context = {
                "functionality": requirements.functionality,
                "language": requirements.language.value,
                "quality_level": requirements.quality_level.value,
                "constraints": requirements.constraints,
                "performance_requirements": requirements.performance_requirements or [],
                "security_requirements": requirements.security_requirements or [],
                "test_requirements": requirements.test_requirements or [],
                "current_year": datetime.now().year
            }
            
            # Add project context if available
            if context:
                prompt_context.update(context.to_dict())
            
            # Render the code generation prompt
            prompt = self.prompt_manager.render_prompt("code_generation", prompt_context)
            
            # Get code from LLM
            messages = [
                Message(role=MessageRole.SYSTEM, content="You are an expert software engineer who writes clean, efficient, and well-documented code."),
                Message(role=MessageRole.USER, content=prompt)
            ]
            
            response = await self.llm_provider.chat(messages)
            
            # Extract code from response (remove markdown code blocks if present)
            code = self._extract_code_from_response(response, requirements.language)
            
            return code
            
        except Exception as e:
            logger.error(f"LLM code generation failed: {e}")
            # Return fallback code
            return self._create_fallback_code(requirements, context)
    
    def _extract_code_from_response(self, response: str, language: ProgrammingLanguage) -> str:
        """Extract code from LLM response, handling markdown code blocks"""
        # Remove markdown code blocks if present
        code_block_pattern = rf"```{language.value}?\n(.*?)\n```"
        match = re.search(code_block_pattern, response, re.DOTALL)
        
        if match:
            return match.group(1).strip()
        
        # Try generic code block
        generic_pattern = r"```\n(.*?)\n```"
        match = re.search(generic_pattern, response, re.DOTALL)
        
        if match:
            return match.group(1).strip()
        
        # Return the whole response if no code blocks found
        return response.strip()
    
    def _create_fallback_code(self, requirements: CodeRequirements, context: Optional[ProjectContext]) -> str:
        """Create fallback code when LLM fails"""
        language = requirements.language
        
        if language == ProgrammingLanguage.PYTHON:
            return f'''"""
{requirements.functionality}

Generated by Super_DAD Code Agent
Project: {context.project_idea if context else "Unknown project"}
Language: Python
Quality: {requirements.quality_level.value}
"""

def main():
    """Main function demonstrating {requirements.functionality}"""
    print("Implementation of {requirements.functionality}")
    
    # TODO: Implement actual functionality
    result = "Functionality not yet implemented"
    
    return result

if __name__ == "__main__":
    result = main()
    print(f"Result: {{result}}")'''
        
        elif language == ProgrammingLanguage.JAVASCRIPT:
            return f'''/*
{requirements.functionality}

Generated by Super_DAD Code Agent
Project: {context.project_idea if context else "Unknown project"}
Language: JavaScript
Quality: {requirements.quality_level.value}
*/

function main() {{
    // Main function demonstrating {requirements.functionality}
    console.log("Implementation of {requirements.functionality}");
    
    // TODO: Implement actual functionality
    const result = "Functionality not yet implemented";
    
    return result;
}}

// Execute main function
const result = main();
console.log(`Result: ${{result}}`);'''
        
        else:
            # Generic fallback for other languages
            return f'''/*
{requirements.functionality}

Generated by Super_DAD Code Agent
Project: {context.project_idea if context else "Unknown project"}
Language: {language.value}
Quality: {requirements.quality_level.value}
*/

// TODO: Implement {requirements.functionality}
// This is a placeholder implementation'''
    
    async def _apply_best_practices_with_llm(self, code: str, language: ProgrammingLanguage) -> str:
        """Use LLM to apply best practices to code"""
        try:
            prompt_context = {
                "code": code,
                "language": language.value,
                "current_year": datetime.now().year
            }
            
            prompt = self.prompt_manager.render_prompt("code_best_practices", prompt_context)
            
            messages = [
                Message(role=MessageRole.SYSTEM, content="You are a code quality expert who applies best practices to code."),
                Message(role=MessageRole.USER, content=prompt)
            ]
            
            response = await self.llm_provider.chat(messages)
            return response.strip()
            
        except Exception as e:
            logger.error(f"Failed to apply best practices with LLM: {e}")
            return code  # Return original code if LLM fails
    
    async def _add_comments_with_llm(self, code: str, explanation: str, language: ProgrammingLanguage) -> str:
        """Use LLM to add comments to code"""
        try:
            prompt_context = {
                "code": code,
                "explanation": explanation,
                "language": language.value,
                "current_year": datetime.now().year
            }
            
            prompt = self.prompt_manager.render_prompt("add_comments", prompt_context)
            
            messages = [
                Message(role=MessageRole.SYSTEM, content="You are a code documentation expert who adds helpful comments to code."),
                Message(role=MessageRole.USER, content=prompt)
            ]
            
            response = await self.llm_provider.chat(messages)
            return response.strip()
            
        except Exception as e:
            logger.error(f"Failed to add comments with LLM: {e}")
            return code  # Return original code if LLM fails
    
    async def _identify_limitations_with_llm(self, code: str, language: ProgrammingLanguage) -> List[Limitation]:
        """Use LLM to identify limitations in code"""
        try:
            prompt_context = {
                "code": code,
                "language": language.value,
                "current_year": datetime.now().year
            }
            
            prompt = self.prompt_manager.render_prompt("identify_limitations", prompt_context)
            
            messages = [
                Message(role=MessageRole.SYSTEM, content="You are a code analysis expert who identifies limitations and trade-offs in code."),
                Message(role=MessageRole.USER, content=prompt)
            ]
            
            response = await self.llm_provider.chat(messages)
            
            # Parse the response to extract limitations
            limitations = self._parse_limitations_from_response(response)
            return limitations
            
        except Exception as e:
            logger.error(f"Failed to identify limitations with LLM: {e}")
            return []
    
    def _parse_limitations_from_response(self, response: str) -> List[Limitation]:
        """Parse LLM response to extract limitations"""
        # This is a simplified parser - in production, you'd want more robust parsing
        limitations = []
        
        # Simple parsing - in reality, you'd want to parse structured data
        # For now, create a generic limitation
        limitations.append(Limitation(
            description="Generated code may have limitations not identified",
            impact="moderate",
            workaround="Review and test the generated code thoroughly",
            fix_priority="medium"
        ))
        
        return limitations
    
    def _detect_limitations_automatically(self, code: str, language: ProgrammingLanguage) -> List[Limitation]:
        """Automatically detect some common limitations"""
        limitations = []
        
        # Check for common issues
        if language == ProgrammingLanguage.PYTHON:
            if "import *" in code:
                limitations.append(Limitation(
                    description="Wildcard import may cause namespace pollution",
                    impact="minor",
                    workaround="Import only what you need explicitly",
                    fix_priority="low"
                ))
        
        # Check for hardcoded values
        if "password" in code.lower() and "hardcoded" in code.lower():
            limitations.append(Limitation(
                description="Hardcoded credentials or secrets detected",
                impact="high",
                workaround="Use environment variables or secure configuration",
                fix_priority="high"
            ))
        
        return limitations
    
    def _generate_file_name(self, requirements: CodeRequirements, context: Optional[ProjectContext]) -> str:
        """Generate a file name based on requirements and context"""
        if context and context.project_idea:
            # Create a slug from the project idea
            base_name = context.project_idea.lower().replace(" ", "_").replace(".", "").replace("/", "_")
            base_name = "".join(c for c in base_name if c.isalnum() or c == '_')
            return f"{base_name}.{self._get_file_extension(requirements.language)}"
        
        # Default naming
        func_name = requirements.functionality.lower().replace(" ", "_")
        return f"{func_name}.{self._get_file_extension(requirements.language)}"
    
    def _get_file_extension(self, language: ProgrammingLanguage) -> str:
        """Get file extension for a programming language"""
        extensions = {
            ProgrammingLanguage.PYTHON: "py",
            ProgrammingLanguage.JAVASCRIPT: "js",
            ProgrammingLanguage.TYPESCRIPT: "ts",
            ProgrammingLanguage.JAVA: "java",
            ProgrammingLanguage.CPP: "cpp",
            ProgrammingLanguage.CSHARP: "cs",
            ProgrammingLanguage.GO: "go",
            ProgrammingLanguage.RUST: "rs",
            ProgrammingLanguage.PHP: "php",
            ProgrammingLanguage.RUBY: "rb",
            ProgrammingLanguage.SWIFT: "swift",
            ProgrammingLanguage.KOTLIN: "kt",
            ProgrammingLanguage.HTML: "html",
            ProgrammingLanguage.CSS: "css",
            ProgrammingLanguage.SQL: "sql",
            ProgrammingLanguage.BASH: "sh",
            ProgrammingLanguage.DOCKERFILE: "Dockerfile",
            ProgrammingLanguage.YAML: "yaml",
            ProgrammingLanguage.JSON: "json",
            ProgrammingLanguage.MARKDOWN: "md"
        }
        return extensions.get(language, "txt")
    
    def _extract_dependencies(self, code: str, language: ProgrammingLanguage) -> List[str]:
        """Extract dependencies from code"""
        dependencies = []
        
        if language == ProgrammingLanguage.PYTHON:
            # Simple regex to find imports
            import re
            import_pattern = r'^\s*(?:from\s+(\S+)\s+import|import\s+(\S+))'
            for line in code.split('\n'):
                match = re.match(import_pattern, line)
                if match:
                    dep = match.group(1) or match.group(2)
                    if dep:
                        dependencies.append(dep)
        
        return dependencies
    
    def _get_cache_key(self, operation: str, *args) -> str:
        """Generate a cache key"""
        import hashlib
        import json
        
        key_data = f"{operation}:{json.dumps(args, sort_keys=True)}"
        return hashlib.md5(key_data.encode()).hexdigest()
    
    async def _get_cached_artifact(self, cache_key: str) -> Optional[CodeArtifact]:
        """Get cached artifact from Redis"""
        if not self.redis_client:
            return None
        
        try:
            cached = await self.redis_client.get(f"code_artifact:{cache_key}")
            if cached:
                data = json.loads(cached)
                return CodeArtifact.from_dict(data)
        except Exception as e:
            logger.warning(f"Failed to get cached artifact: {e}")
        
        return None
    
    async def _cache_artifact(self, cache_key: str, artifact: CodeArtifact, ttl: int = 3600):
        """Cache an artifact in Redis"""
        if not self.redis_client:
            return
        
        try:
            data = json.dumps(artifact.to_dict())
            await self.redis_client.setex(
                f"code_artifact:{cache_key}",
                ttl,
                data
            )
        except Exception as e:
            logger.warning(f"Failed to cache artifact: {e}")
    
    async def _get_cached_code(self, cache_key: str) -> Optional[str]:
        """Get cached code from Redis"""
        if not self.redis_client:
            return None
        
        try:
            cached = await self.redis_client.get(f"code:{cache_key}")
            return cached.decode() if cached else None
        except Exception as e:
            logger.warning(f"Failed to get cached code: {e}")
            return None
    
    async def _cache_code(self, cache_key: str, code: str, ttl: int = 3600):
        """Cache code in Redis"""
        if not self.redis_client:
            return
        
        try:
            await self.redis_client.setex(
                f"code:{cache_key}",
                ttl,
                code
            )
        except Exception as e:
            logger.warning(f"Failed to cache code: {e}")
    
    async def _get_cached_limitations(self, cache_key: str) -> Optional[List[Limitation]]:
        """Get cached limitations from Redis"""
        if not self.redis_client:
            return None
        
        try:
            cached = await self.redis_client.get(f"limitations:{cache_key}")
            if cached:
                data = json.loads(cached)
                return [Limitation.from_dict(item) for item in data]
        except Exception as e:
            logger.warning(f"Failed to get cached limitations: {e}")
        
        return None
    
    async def _cache_limitations(self, cache_key: str, limitations: List[Limitation], ttl: int = 3600):
        """Cache limitations in Redis"""
        if not self.redis_client:
            return
        
        try:
            data = json.dumps([lim.to_dict() for lim in limitations])
            await self.redis_client.setex(
                f"limitations:{cache_key}",
                ttl,
                data
            )
        except Exception as e:
            logger.warning(f"Failed to cache limitations: {e}")
    
    async def _generate_fallback_code(self, requirements: CodeRequirements, context: Optional[ProjectContext]) -> str:
        """Generate fallback code when LLM fails"""
        language = requirements.language
        
        if language == ProgrammingLanguage.PYTHON:
            return self._generate_python_fallback(requirements, context)
        elif language in [ProgrammingLanguage.JAVASCRIPT, ProgrammingLanguage.TYPESCRIPT]:
            return self._generate_javascript_fallback(requirements, context)
        else:
            return f"// Code generation for {requirements.functionality} in {language.value}\n// This is a placeholder implementation"
    
    def _generate_python_fallback(self, requirements: CodeRequirements, context: Optional[ProjectContext]) -> str:
        """Generate Python fallback code"""
        return f'''"""
{requirements.functionality}
Generated by Super_DAD Code Agent
Project: {context.project_idea if context else "Unknown project"}
Language: Python
Quality: {requirements.quality_level.value}
"""

def main():
    """Main function for {requirements.functionality}"""
    print("Starting {requirements.functionality}")
    
    # TODO: Implement the actual functionality
    result = "Functionality not yet implemented"
    
    return result

if __name__ == "__main__":
    result = main()
    print(f"Result: {result}")'''
    
    def _generate_javascript_fallback(self, requirements: CodeRequirements, context: Optional[ProjectContext]) -> str:
        """Generate JavaScript fallback code"""
        return f'''/*
{requirements.functionality}
Generated by Super_DAD Code Agent
Project: {context.project_idea if context else "Unknown project"}
Language: JavaScript
Quality: {requirements.quality_level.value}
*/

function main() {{
    console.log("Starting {requirements.functionality}");
    
    // TODO: Implement the actual functionality
    const result = "Functionality not yet implemented";
    
    return result;
}}

// Execute main function
const result = main();
console.log(`Result: ${{result}}`);'''
    
    def _generate_fallback_code(self, requirements: CodeRequirements, context: Optional[ProjectContext], error: str) -> str:
        """Generate fallback code when syntax validation fails"""
        language = requirements.language
        
        fallback_code = f"""// Code generation failed with error: {error}
// This is a fallback implementation for {requirements.functionality}
// Generated by Super_DAD Code Agent

"""
        
        if language == ProgrammingLanguage.PYTHON:
            fallback_code += f'''
def {requirements.functionality.lower().replace(" ", "_")}():
    """
    Placeholder implementation for {requirements.functionality}
    TODO: Replace with actual implementation
    """
    print("Placeholder for {requirements.functionality}")
    return None

if __name__ == "__main__":
    {requirements.functionality.lower().replace(" ", "_")}()'''
        
        elif language in [ProgrammingLanguage.JAVASCRIPT, ProgrammingLanguage.TYPESCRIPT]:
            fallback_code += f'''
function {requirements.functionality.replace(" ", "")}() {{
    console.log("Placeholder for {requirements.functionality}");
    return null;
}}

// Execute the function
{requirements.functionality.replace(" ", "")}();'''
        
        return fallback_code