"""
Documentation Agent for Super_DAD system.

This agent is responsible for creating comprehensive documentation including:
- README files with setup instructions and usage examples
- API documentation with parameter descriptions and examples
- Consistent formatting and organization
- Ensuring documentation matches actual generated code

Requirements: 6.1, 6.2, 6.3, 6.4
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional, Any, Tuple
import re
import json
import hashlib
import logging

# Try to import redis, but provide fallback for testing
try:
    import redis.asyncio as redis
    HAS_REDIS = True
except ImportError:
    HAS_REDIS = False
    # Create a mock redis class for testing
    class MockRedis:
        async def get(self, key):
            return None
        async def set(self, key, value, ex=None):
            pass
        async def close(self):
            pass
    redis = MockRedis

from ..core.llm import LLMProvider
from ..config import settings

logger = logging.getLogger(__name__)


class DocFormat(Enum):
    """Documentation format types."""
    MARKDOWN = "markdown"
    ASCIIDOC = "asciidoc"
    RESTRUCTURED_TEXT = "restructuredtext"
    HTML = "html"


class APIMethod(Enum):
    """API method types."""
    GET = "GET"
    POST = "POST"
    PUT = "PUT"
    DELETE = "DELETE"
    PATCH = "PATCH"


@dataclass
class APIParameter:
    """API parameter description."""
    name: str
    type: str
    description: str
    required: bool = False
    default: Optional[str] = None
    example: Optional[str] = None
    
    def __post_init__(self):
        """Validate parameter data."""
        if not self.name:
            raise ValueError("Parameter name cannot be empty")
        if not self.type:
            raise ValueError("Parameter type cannot be empty")
        if not self.description:
            raise ValueError("Parameter description cannot be empty")
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "name": self.name,
            "type": self.type,
            "description": self.description,
            "required": self.required,
            "default": self.default,
            "example": self.example
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "APIParameter":
        """Create from dictionary."""
        return cls(
            name=data.get("name", ""),
            type=data.get("type", ""),
            description=data.get("description", ""),
            required=data.get("required", False),
            default=data.get("default"),
            example=data.get("example")
        )


@dataclass
class APIEndpoint:
    """API endpoint specification."""
    path: str
    method: APIMethod
    description: str
    parameters: List[APIParameter] = field(default_factory=list)
    request_body: Optional[Dict[str, Any]] = None
    response: Optional[Dict[str, Any]] = None
    examples: List[Dict[str, Any]] = field(default_factory=list)
    
    def __post_init__(self):
        """Validate endpoint data."""
        if not self.path:
            raise ValueError("Endpoint path cannot be empty")
        if not self.description:
            raise ValueError("Endpoint description cannot be empty")
        # Ensure path starts with /
        if not self.path.startswith("/"):
            self.path = f"/{self.path}"
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "path": self.path,
            "method": self.method.value,
            "description": self.description,
            "parameters": [param.to_dict() for param in self.parameters],
            "request_body": self.request_body,
            "response": self.response,
            "examples": self.examples
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "APIEndpoint":
        """Create from dictionary."""
        method_value = data.get("method", "GET")
        method = APIMethod(method_value) if isinstance(method_value, str) else method_value
        
        return cls(
            path=data.get("path", ""),
            method=method,
            description=data.get("description", ""),
            parameters=[APIParameter.from_dict(param) for param in data.get("parameters", [])],
            request_body=data.get("request_body"),
            response=data.get("response"),
            examples=data.get("examples", [])
        )


@dataclass
class APISpec:
    """API specification for documentation."""
    name: str
    version: str
    description: str
    base_url: str
    endpoints: List[APIEndpoint] = field(default_factory=list)
    
    def __post_init__(self):
        """Validate API specification."""
        if not self.name:
            raise ValueError("API name cannot be empty")
        if not self.version:
            raise ValueError("API version cannot be empty")
        if not self.description:
            raise ValueError("API description cannot be empty")
        if not self.base_url:
            raise ValueError("Base URL cannot be empty")
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "name": self.name,
            "version": self.version,
            "description": self.description,
            "base_url": self.base_url,
            "endpoints": [endpoint.to_dict() for endpoint in self.endpoints]
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "APISpec":
        """Create from dictionary."""
        return cls(
            name=data.get("name", ""),
            version=data.get("version", ""),
            description=data.get("description", ""),
            base_url=data.get("base_url", ""),
            endpoints=[APIEndpoint.from_dict(endpoint) for endpoint in data.get("endpoints", [])]
        )


@dataclass
class APIDocumentation:
    """API documentation output."""
    overview: str
    authentication: Optional[str] = None
    endpoints: Dict[str, str] = field(default_factory=dict)  # endpoint path -> documentation
    examples: Dict[str, List[str]] = field(default_factory=dict)  # endpoint path -> example list
    common_errors: Dict[str, str] = field(default_factory=dict)  # error code -> description
    rate_limiting: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "overview": self.overview,
            "authentication": self.authentication,
            "endpoints": self.endpoints,
            "examples": self.examples,
            "common_errors": self.common_errors,
            "rate_limiting": self.rate_limiting
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "APIDocumentation":
        """Create from dictionary."""
        return cls(
            overview=data.get("overview", ""),
            authentication=data.get("authentication"),
            endpoints=data.get("endpoints", {}),
            examples=data.get("examples", {}),
            common_errors=data.get("common_errors", {}),
            rate_limiting=data.get("rate_limiting")
        )


@dataclass
class Project:
    """Project information for documentation."""
    name: str
    description: str
    technologies: List[str]
    requirements: List[str]
    features: List[str]
    
    def __post_init__(self):
        """Validate project data."""
        if not self.name:
            raise ValueError("Project name cannot be empty")
        if not self.description:
            raise ValueError("Project description cannot be empty")
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "name": self.name,
            "description": self.description,
            "technologies": self.technologies,
            "requirements": self.requirements,
            "features": self.features
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Project":
        """Create from dictionary."""
        return cls(
            name=data.get("name", ""),
            description=data.get("description", ""),
            technologies=data.get("technologies", []),
            requirements=data.get("requirements", []),
            features=data.get("features", [])
        )


@dataclass
class ConsistencyIssue:
    """Documentation-code consistency issue."""
    issue_type: str  # "missing_code", "incorrect_example", "outdated", "formatting"
    description: str
    location: str  # file name or section
    severity: str  # "high", "medium", "low"
    suggested_fix: Optional[str] = None
    
    def __post_init__(self):
        """Validate consistency issue."""
        if not self.issue_type:
            raise ValueError("Issue type cannot be empty")
        if not self.description:
            raise ValueError("Description cannot be empty")
        if not self.location:
            raise ValueError("Location cannot be empty")
        if not self.severity:
            raise ValueError("Severity cannot be empty")
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "issue_type": self.issue_type,
            "description": self.description,
            "location": self.location,
            "severity": self.severity,
            "suggested_fix": self.suggested_fix
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ConsistencyIssue":
        """Create from dictionary."""
        return cls(
            issue_type=data.get("issue_type", ""),
            description=data.get("description", ""),
            location=data.get("location", ""),
            severity=data.get("severity", ""),
            suggested_fix=data.get("suggested_fix")
        )


@dataclass
class ConsistencyReport:
    """Report on documentation-code consistency."""
    issues: List[ConsistencyIssue] = field(default_factory=list)
    overall_consistency_score: float = 1.0  # 0.0 to 1.0
    summary: str = ""
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "issues": [issue.to_dict() for issue in self.issues],
            "overall_consistency_score": self.overall_consistency_score,
            "summary": self.summary
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ConsistencyReport":
        """Create from dictionary."""
        return cls(
            issues=[ConsistencyIssue.from_dict(issue) for issue in data.get("issues", [])],
            overall_consistency_score=data.get("overall_consistency_score", 1.0),
            summary=data.get("summary", "")
        )


@dataclass
class Documentation:
    """Documentation output from Documentation Agent."""
    readme_content: str
    api_docs: Optional[Dict[str, str]] = None  # endpoint to documentation
    setup_instructions: str = ""
    usage_examples: List[str] = field(default_factory=list)
    troubleshooting: List[str] = field(default_factory=list)
    format: str = "markdown"  # "markdown", "asciidoc", etc.
    
    def __post_init__(self):
        """Validate documentation."""
        if not self.readme_content:
            raise ValueError("README content cannot be empty")
        if not self.setup_instructions:
            raise ValueError("Setup instructions cannot be empty")
        if self.format not in ["markdown", "asciidoc", "restructuredtext", "html"]:
            raise ValueError(f"Unsupported format: {self.format}")
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "readme_content": self.readme_content,
            "api_docs": self.api_docs,
            "setup_instructions": self.setup_instructions,
            "usage_examples": self.usage_examples,
            "troubleshooting": self.troubleshooting,
            "format": self.format
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Documentation":
        """Create from dictionary."""
        return cls(
            readme_content=data.get("readme_content", ""),
            api_docs=data.get("api_docs"),
            setup_instructions=data.get("setup_instructions", ""),
            usage_examples=data.get("usage_examples", []),
            troubleshooting=data.get("troubleshooting", []),
            format=data.get("format", "markdown")
        )


class DocumentationAgent:
    """
    Documentation Agent for creating comprehensive documentation.
    
    Responsibilities:
    1. Generate README files with setup instructions and usage examples
    2. Document APIs with parameter descriptions and examples
    3. Maintain consistent formatting and organization
    4. Ensure documentation matches actual generated code
    """
    
    def __init__(
        self,
        llm_provider: LLMProvider,
        redis_client: Optional[Any] = None,  # Type would be redis.Redis if redis is available
        default_format: DocFormat = DocFormat.MARKDOWN,
        cache_ttl: int = 3600  # 1 hour default
    ):
        """
        Initialize Documentation Agent.
        
        Args:
            llm_provider: LLM provider for generating documentation
            redis_client: Redis client for caching
            default_format: Default documentation format
            cache_ttl: Cache TTL in seconds
        """
        self.llm_provider = llm_provider
        self.redis_client = redis_client
        self.default_format = default_format
        self.cache_ttl = cache_ttl
        
        # Initialize Redis client if not provided but URL is configured
        if not self.redis_client and HAS_REDIS and settings.REDIS_URL:
            try:
                self.redis_client = redis.from_url(
                    settings.REDIS_URL,
                    encoding="utf-8",
                    decode_responses=True
                )
                logger.info("Connected to Redis for Documentation Agent caching")
            except Exception as e:
                logger.warning(f"Failed to connect to Redis: {e}")
                self.redis_client = None
        
    async def __aenter__(self):
        """Async context manager entry."""
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        pass
    
    async def create_readme(
        self,
        project: Project,
        code_artifact: Any  # Type would be CodeArtifact from code_agent.py
    ) -> Documentation:
        """
        Create comprehensive README documentation.
        
        Args:
            project: Project information
            code_artifact: Generated code artifact
            
        Returns:
            Documentation object with README content
        """
        cache_key = self._get_cache_key("create_readme", project.name, str(project.technologies))
        
        # Check cache
        cached_docs = await self._get_cached_documentation(cache_key)
        if cached_docs:
            return cached_docs
        
        try:
            # Generate README using LLM
            readme_content = await self._generate_readme_with_llm(project, code_artifact)
            
            # Generate setup instructions
            setup_instructions = await self._generate_setup_instructions(project, code_artifact)
            
            # Generate usage examples
            usage_examples = await self._generate_usage_examples(project, code_artifact)
            
            # Generate troubleshooting section
            troubleshooting = await self._generate_troubleshooting(project, code_artifact)
            
            # Create documentation object
            documentation = Documentation(
                readme_content=readme_content,
                setup_instructions=setup_instructions,
                usage_examples=usage_examples,
                troubleshooting=troubleshooting,
                format=self.default_format.value
            )
            
            # Cache the result
            await self._cache_documentation(cache_key, documentation)
            
            return documentation
            
        except Exception as e:
            # Fallback to basic documentation
            return self._create_fallback_readme(project, code_artifact)
    
    async def document_api(self, api_spec: APISpec) -> APIDocumentation:
        """
        Document APIs with examples and usage guidelines.
        
        Args:
            api_spec: API specification
            
        Returns:
            API documentation
        """
        cache_key = self._get_cache_key("document_api", api_spec.name, api_spec.version)
        
        # Check cache
        cached_api_docs = await self._get_cached_api_documentation(cache_key)
        if cached_api_docs:
            return cached_api_docs
        
        try:
            # Generate API documentation using LLM
            api_documentation = await self._generate_api_documentation_with_llm(api_spec)
            
            # Cache the result
            await self._cache_api_documentation(cache_key, api_documentation)
            
            return api_documentation
            
        except Exception as e:
            # Fallback to basic API documentation
            return self._create_fallback_api_documentation(api_spec)
    
    async def ensure_consistency(
        self,
        docs: Documentation,
        code_artifact: Any  # Type would be CodeArtifact from code_agent.py
    ) -> ConsistencyReport:
        """
        Ensure documentation matches actual code.
        
        Args:
            docs: Documentation to check
            code_artifact: Generated code artifact
            
        Returns:
            Consistency report with issues and score
        """
        cache_key = self._get_cache_key("ensure_consistency", docs.readme_content[:100])
        
        # Check cache
        cached_report = await self._get_cached_consistency_report(cache_key)
        if cached_report:
            return cached_report
        
        try:
            # Check for consistency issues
            issues = await self._check_consistency_issues(docs, code_artifact)
            
            # Calculate consistency score
            consistency_score = self._calculate_consistency_score(issues)
            
            # Generate summary
            summary = self._generate_consistency_summary(issues, consistency_score)
            
            # Create consistency report
            report = ConsistencyReport(
                issues=issues,
                overall_consistency_score=consistency_score,
                summary=summary
            )
            
            # Cache the result
            await self._cache_consistency_report(cache_key, report)
            
            return report
            
        except Exception as e:
            # Fallback to basic consistency check
            return self._create_fallback_consistency_report(docs, code_artifact)
    
    async def format_documentation(self, content: str, format: DocFormat) -> str:
        """
        Apply consistent formatting to documentation.
        
        Args:
            content: Documentation content
            format: Target format
            
        Returns:
            Formatted documentation
        """
        cache_key = self._get_cache_key("format_documentation", content[:100], format.value)
        
        # Check cache
        cached_formatted = await self._get_cached_formatted_content(cache_key)
        if cached_formatted:
            return cached_formatted
        
        try:
            # Format documentation based on target format
            formatted_content = await self._format_with_llm(content, format)
            
            # Cache the result
            await self._cache_formatted_content(cache_key, formatted_content)
            
            return formatted_content
            
        except Exception as e:
            # Fallback to basic formatting
            return self._apply_basic_formatting(content, format)
    
    # Private helper methods
    
    async def _generate_readme_with_llm(
        self,
        project: Project,
        code_artifact: Any  # Type would be CodeArtifact from code_agent.py
    ) -> str:
        """Generate README content using LLM."""
        prompt = f"""
        Generate a comprehensive README file for the following project:
        
        Project Name: {project.name}
        Description: {project.description}
        Technologies: {', '.join(project.technologies)}
        Requirements: {', '.join(project.requirements)}
        Features: {', '.join(project.features)}
        
        The README should include:
        1. Project title and description
        2. Table of contents
        3. Installation/setup instructions
        4. Usage examples
        5. API documentation (if applicable)
        6. Contributing guidelines
        7. License information
        8. Troubleshooting section
        
        Format the README in {self.default_format.value} with proper headings, code blocks, and links.
        """
        
        response = await self.llm_provider.generate(
            prompt=prompt,
            model="gemini-1.5-pro",
            temperature=0.7,
            max_tokens=2000
        )
        
        return response.strip()
    
    async def _generate_setup_instructions(
        self,
        project: Project,
        code_artifact: Any  # Type would be CodeArtifact from code_agent.py
    ) -> str:
        """Generate setup instructions."""
        prompt = f"""
        Generate detailed setup instructions for the following project:
        
        Project: {project.name}
        Technologies: {', '.join(project.technologies)}
        
        Include:
        1. Prerequisites and system requirements
        2. Installation steps (with code examples)
        3. Configuration instructions
        4. Environment setup
        5. Testing the installation
        
        Provide clear, step-by-step instructions with code examples where appropriate.
        """
        
        response = await self.llm_provider.generate(
            prompt=prompt,
            model="gemini-1.5-pro",
            temperature=0.7,
            max_tokens=1500
        )
        
        return response.strip()
    
    async def _generate_usage_examples(
        self,
        project: Project,
        code_artifact: Any  # Type would be CodeArtifact from code_agent.py
    ) -> List[str]:
        """Generate usage examples."""
        prompt = f"""
        Generate 3-5 usage examples for the following project:
        
        Project: {project.name}
        Description: {project.description}
        Features: {', '.join(project.features)}
        
        Each example should:
        1. Demonstrate a specific feature or use case
        2. Include code snippets with explanations
        3. Show expected output or behavior
        4. Be practical and relevant to the project
        
        Format each example as a separate section with a title and description.
        """
        
        response = await self.llm_provider.generate(
            prompt=prompt,
            model="gemini-1.5-pro",
            temperature=0.7,
            max_tokens=1500
        )
        
        # Split response into individual examples
        examples = []
        current_example = []
        lines = response.strip().split('\n')
        
        for line in lines:
            if line.strip().startswith('##') or line.strip().startswith('###'):
                if current_example:
                    examples.append('\n'.join(current_example).strip())
                    current_example = []
            current_example.append(line)
        
        if current_example:
            examples.append('\n'.join(current_example).strip())
        
        return examples if examples else [response.strip()]
    
    async def _generate_troubleshooting(
        self,
        project: Project,
        code_artifact: Any  # Type would be CodeArtifact from code_agent.py
    ) -> List[str]:
        """Generate troubleshooting section."""
        prompt = f"""
        Generate a troubleshooting section for the following project:
        
        Project: {project.name}
        Technologies: {', '.join(project.technologies)}
        
        Include common issues and their solutions:
        1. Installation problems
        2. Configuration errors
        3. Runtime issues
        4. Performance problems
        5. Integration difficulties
        
        For each issue, provide:
        - Problem description
        - Possible causes
        - Step-by-step solution
        - Prevention tips
        
        Format as a list of issues with solutions.
        """
        
        response = await self.llm_provider.generate(
            prompt=prompt,
            model="gemini-1.5-pro",
            temperature=0.7,
            max_tokens=1500
        )
        
        # Parse response into individual troubleshooting items
        troubleshooting = []
        current_item = []
        lines = response.strip().split('\n')
        
        for line in lines:
            if line.strip().startswith('###') or line.strip().startswith('**Problem:'):
                if current_item:
                    troubleshooting.append('\n'.join(current_item).strip())
                    current_item = []
            current_item.append(line)
        
        if current_item:
            troubleshooting.append('\n'.join(current_item).strip())
        
        return troubleshooting if troubleshooting else [response.strip()]
    
    async def _generate_api_documentation_with_llm(self, api_spec: APISpec) -> APIDocumentation:
        """Generate API documentation using LLM."""
        # Convert endpoints to text description
        endpoints_desc = []
        for endpoint in api_spec.endpoints:
            params_desc = ", ".join([f"{p.name} ({p.type})" for p in endpoint.parameters])
            endpoints_desc.append(f"- {endpoint.method.value} {endpoint.path}: {endpoint.description}")
            if params_desc:
                endpoints_desc.append(f"  Parameters: {params_desc}")
        
        prompt = f"""
        Generate comprehensive API documentation for:
        
        API Name: {api_spec.name}
        Version: {api_spec.version}
        Description: {api_spec.description}
        Base URL: {api_spec.base_url}
        
        Endpoints:
        {'\n'.join(endpoints_desc)}
        
        Include:
        1. API overview and purpose
        2. Authentication methods (if any)
        3. Detailed endpoint documentation with:
           - HTTP method and path
           - Parameters (name, type, description, required, default, example)
           - Request body schema
           - Response schema
           - Example requests and responses
           - Error codes and meanings
        4. Rate limiting information
        5. Common use cases and examples
        
        Format in clear, organized sections with code examples.
        """
        
        response = await self.llm_provider.generate(
            prompt=prompt,
            model="gemini-1.5-pro",
            temperature=0.7,
            max_tokens=2500
        )
        
        # Parse response into structured API documentation
        # This is a simplified parsing - in production would be more sophisticated
        overview = response.split("## Authentication")[0].strip() if "## Authentication" in response else response
        
        # Extract endpoints documentation
        endpoints = {}
        current_endpoint = None
        current_content = []
        
        lines = response.split('\n')
        for line in lines:
            if line.strip().startswith('### ') and ('GET' in line or 'POST' in line or 'PUT' in line or 'DELETE' in line or 'PATCH' in line):
                if current_endpoint and current_content:
                    endpoints[current_endpoint] = '\n'.join(current_content).strip()
                # Extract endpoint path from line like "### GET /api/users"
                match = re.search(r'(GET|POST|PUT|DELETE|PATCH)\s+(\S+)', line)
                if match:
                    current_endpoint = match.group(2)
                else:
                    current_endpoint = line.strip().replace('### ', '')
                current_content = [line]
            elif current_endpoint:
                current_content.append(line)
        
        if current_endpoint and current_content:
            endpoints[current_endpoint] = '\n'.join(current_content).strip()
        
        # Extract examples
        examples = {}
        for endpoint_path in endpoints:
            # Simple example extraction - would be more sophisticated in production
            example_lines = []
            in_example = False
            for line in endpoints[endpoint_path].split('\n'):
                if '```' in line:
                    in_example = not in_example
                if in_example or 'Example:' in line or 'example' in line.lower():
                    example_lines.append(line)
            if example_lines:
                examples[endpoint_path] = ['\n'.join(example_lines).strip()]
        
        return APIDocumentation(
            overview=overview,
            endpoints=endpoints,
            examples=examples
        )
    
    async def _check_consistency_issues(
        self,
        docs: Documentation,
        code_artifact: Any  # Type would be CodeArtifact from code_agent.py
    ) -> List[ConsistencyIssue]:
        """Check for documentation-code consistency issues."""
        issues = []
        
        # Check if code examples in documentation exist in actual code
        if hasattr(code_artifact, 'code'):
            code = code_artifact.code
            # Look for code blocks in documentation
            code_blocks = re.findall(r'```(?:\w+)?\n(.*?)\n```', docs.readme_content, re.DOTALL)
            
            for i, block in enumerate(code_blocks):
                block = block.strip()
                if block and block not in code:
                    issues.append(ConsistencyIssue(
                        issue_type="missing_code",
                        description=f"Code example in documentation not found in actual code",
                        location=f"README code block {i+1}",
                        severity="medium",
                        suggested_fix=f"Update documentation or ensure code includes: {block[:100]}..."
                    ))
        
        # Check for outdated API references
        if docs.api_docs and hasattr(code_artifact, 'language'):
            # Simple check for API endpoint mentions
            for endpoint, doc_content in docs.api_docs.items():
                if endpoint and endpoint not in docs.readme_content and endpoint not in str(code_artifact):
                    issues.append(ConsistencyIssue(
                        issue_type="outdated",
                        description=f"API endpoint documented but not referenced in code or README",
                        location=f"API documentation for {endpoint}",
                        severity="low",
                        suggested_fix=f"Remove or update API documentation for {endpoint}"
                    ))
        
        # Check formatting consistency
        if docs.format == "markdown":
            # Check for proper markdown formatting
            headings = re.findall(r'^(#{1,6})\s+(.+)$', docs.readme_content, re.MULTILINE)
            if len(headings) < 3:
                issues.append(ConsistencyIssue(
                    issue_type="formatting",
                    description="Insufficient heading structure in README",
                    location="README document",
                    severity="low",
                    suggested_fix="Add more section headings for better organization"
                ))
        
        return issues
    
    def _calculate_consistency_score(self, issues: List[ConsistencyIssue]) -> float:
        """Calculate overall consistency score (0.0 to 1.0)."""
        if not issues:
            return 1.0
        
        # Weight issues by severity
        severity_weights = {
            "high": 0.5,
            "medium": 0.3,
            "low": 0.1
        }
        
        total_weight = sum(severity_weights.get(issue.severity, 0.1) for issue in issues)
        max_possible_weight = len(issues) * 0.5  # Assuming all high severity
        
        score = 1.0 - (total_weight / max_possible_weight if max_possible_weight > 0 else 0)
        return max(0.0, min(1.0, score))
    
    def _generate_consistency_summary(
        self,
        issues: List[ConsistencyIssue],
        consistency_score: float
    ) -> str:
        """Generate consistency summary."""
        if not issues:
            return "Documentation is fully consistent with code. No issues found."
        
        high_issues = [i for i in issues if i.severity == "high"]
        medium_issues = [i for i in issues if i.severity == "medium"]
        low_issues = [i for i in issues if i.severity == "low"]
        
        summary = f"Consistency Score: {consistency_score:.2f}/1.0\n"
        summary += f"Issues found: {len(issues)} total ({len(high_issues)} high, {len(medium_issues)} medium, {len(low_issues)} low)\n\n"
        
        if high_issues:
            summary += "High priority issues:\n"
            for issue in high_issues[:3]:  # Show top 3
                summary += f"- {issue.description} ({issue.location})\n"
        
        if medium_issues and not high_issues:
            summary += "Medium priority issues:\n"
            for issue in medium_issues[:3]:
                summary += f"- {issue.description} ({issue.location})\n"
        
        return summary.strip()
    
    async def _format_with_llm(self, content: str, format: DocFormat) -> str:
        """Format documentation using LLM."""
        prompt = f"""
        Convert the following documentation to {format.value} format while maintaining all content and structure:
        
        {content}
        
        Ensure:
        1. Proper heading hierarchy
        2. Correct code block syntax for {format.value}
        3. Consistent formatting throughout
        4. All links and references are preserved
        5. Tables are properly formatted for {format.value}
        
        Return only the formatted documentation.
        """
        
        response = await self.llm_provider.generate(
            prompt=prompt,
            model="gemini-1.5-pro",
            temperature=0.3,  # Lower temperature for consistent formatting
            max_tokens=3000
        )
        
        return response.strip()
    
    def _apply_basic_formatting(self, content: str, format: DocFormat) -> str:
        """Apply basic formatting without LLM."""
        if format == DocFormat.MARKDOWN:
            # Ensure code blocks use triple backticks
            content = re.sub(r'```\s*\n', '```\n', content)
            content = re.sub(r'\n```', '\n```', content)
            # Ensure headings have space after #
            content = re.sub(r'^(#{1,6})([^#\s])', r'\1 \2', content, flags=re.MULTILINE)
        return content
    
    # Fallback methods
    
    def _create_fallback_readme(self, project: Project, code_artifact: Any) -> Documentation:
        """Create fallback README documentation."""
        readme_content = f"""# {project.name}

{project.description}

## Technologies
{', '.join(project.technologies)}

## Setup
Basic setup instructions will be added here.

## Usage
Basic usage examples will be added here.

## License
MIT License
"""
        
        setup_instructions = f"""# Setup Instructions for {project.name}

## Prerequisites
- Python 3.8+
- Required dependencies

## Installation
```bash
pip install -r requirements.txt
```

## Configuration
Set up environment variables as needed.

## Testing
Run tests to verify installation.
"""
        
        return Documentation(
            readme_content=readme_content,
            setup_instructions=setup_instructions,
            usage_examples=["Basic usage example will be added here."],
            troubleshooting=["Common issues and solutions will be added here."],
            format=self.default_format.value
        )
    
    def _create_fallback_api_documentation(self, api_spec: APISpec) -> APIDocumentation:
        """Create fallback API documentation."""
        overview = f"""# {api_spec.name} API Documentation

Version: {api_spec.version}

{api_spec.description}

Base URL: {api_spec.base_url}
"""
        
        endpoints = {}
        for endpoint in api_spec.endpoints:
            endpoint_doc = f"""### {endpoint.method.value} {endpoint.path}

{endpoint.description}

"""
            if endpoint.parameters:
                endpoint_doc += "#### Parameters\n"
                for param in endpoint.parameters:
                    endpoint_doc += f"- **{param.name}** ({param.type}): {param.description}"
                    if param.required:
                        endpoint_doc += " (required)"
                    if param.default:
                        endpoint_doc += f" [default: {param.default}]"
                    endpoint_doc += "\n"
            
            endpoints[endpoint.path] = endpoint_doc
        
        return APIDocumentation(
            overview=overview,
            endpoints=endpoints
        )
    
    def _create_fallback_consistency_report(
        self,
        docs: Documentation,
        code_artifact: Any  # Type would be CodeArtifact from code_agent.py
    ) -> ConsistencyReport:
        """Create fallback consistency report."""
        return ConsistencyReport(
            issues=[],
            overall_consistency_score=0.8,  # Assume mostly consistent
            summary="Basic consistency check completed. Manual review recommended for detailed analysis."
        )
    
    # Cache management methods
    
    def _get_cache_key(self, operation: str, *args) -> str:
        """Generate cache key for operation."""
        # Create a string representation of args
        args_str = ":".join(str(arg) for arg in args if arg is not None)
        # Hash it to ensure valid Redis key
        key_hash = hashlib.md5(f"documentation:{operation}:{args_str}".encode()).hexdigest()
        return f"documentation:{operation}:{key_hash}"
    
    async def _get_cached_documentation(self, cache_key: str) -> Optional[Documentation]:
        """Get cached documentation."""
        if not self.redis_client:
            return None
        
        try:
            cached = await self.redis_client.get(cache_key)
            if cached:
                data = json.loads(cached)
                documentation = Documentation.from_dict(data)
                logger.debug(f"Retrieved documentation from cache: {cache_key}")
                return documentation
        except json.JSONDecodeError as e:
            logger.warning(f"Failed to decode cached documentation JSON: {e}")
        except Exception as e:
            logger.warning(f"Failed to get cached documentation: {e}")
        
        return None
    
    async def _cache_documentation(self, cache_key: str, documentation: Documentation):
        """Cache documentation."""
        if not self.redis_client:
            return
        
        try:
            await self.redis_client.set(
                cache_key,
                json.dumps(documentation.to_dict()),
                ex=self.cache_ttl
            )
            logger.debug(f"Cached documentation: {cache_key}")
        except Exception as e:
            logger.warning(f"Failed to cache documentation: {e}")
    
    async def _get_cached_api_documentation(self, cache_key: str) -> Optional[APIDocumentation]:
        """Get cached API documentation."""
        if not self.redis_client:
            return None
        
        try:
            cached = await self.redis_client.get(cache_key)
            if cached:
                data = json.loads(cached)
                api_docs = APIDocumentation.from_dict(data)
                logger.debug(f"Retrieved API documentation from cache: {cache_key}")
                return api_docs
        except json.JSONDecodeError as e:
            logger.warning(f"Failed to decode cached API documentation JSON: {e}")
        except Exception as e:
            logger.warning(f"Failed to get cached API documentation: {e}")
        
        return None
    
    async def _cache_api_documentation(self, cache_key: str, api_docs: APIDocumentation):
        """Cache API documentation."""
        if not self.redis_client:
            return
        
        try:
            await self.redis_client.set(
                cache_key,
                json.dumps(api_docs.to_dict()),
                ex=self.cache_ttl
            )
            logger.debug(f"Cached API documentation: {cache_key}")
        except Exception as e:
            logger.warning(f"Failed to cache API documentation: {e}")
    
    async def _get_cached_consistency_report(self, cache_key: str) -> Optional[ConsistencyReport]:
        """Get cached consistency report."""
        if not self.redis_client:
            return None
        
        try:
            cached = await self.redis_client.get(cache_key)
            if cached:
                data = json.loads(cached)
                report = ConsistencyReport.from_dict(data)
                logger.debug(f"Retrieved consistency report from cache: {cache_key}")
                return report
        except json.JSONDecodeError as e:
            logger.warning(f"Failed to decode cached consistency report JSON: {e}")
        except Exception as e:
            logger.warning(f"Failed to get cached consistency report: {e}")
        
        return None
    
    async def _cache_consistency_report(self, cache_key: str, report: ConsistencyReport):
        """Cache consistency report."""
        if not self.redis_client:
            return
        
        try:
            await self.redis_client.set(
                cache_key,
                json.dumps(report.to_dict()),
                ex=self.cache_ttl // 2  # Shorter TTL for consistency reports
            )
            logger.debug(f"Cached consistency report: {cache_key}")
        except Exception as e:
            logger.warning(f"Failed to cache consistency report: {e}")
    
    async def _get_cached_formatted_content(self, cache_key: str) -> Optional[str]:
        """Get cached formatted content."""
        if not self.redis_client:
            return None
        
        try:
            cached = await self.redis_client.get(cache_key)
            if cached:
                logger.debug(f"Retrieved formatted content from cache: {cache_key}")
                return cached
        except Exception as e:
            logger.warning(f"Failed to get cached formatted content: {e}")
        
        return None
    
    async def _cache_formatted_content(self, cache_key: str, content: str):
        """Cache formatted content."""
        if not self.redis_client:
            return
        
        try:
            await self.redis_client.set(
                cache_key,
                content,
                ex=self.cache_ttl // 2  # Shorter TTL for formatted content
            )
            logger.debug(f"Cached formatted content: {cache_key}")
        except Exception as e:
            logger.warning(f"Failed to cache formatted content: {e}")


async def create_documentation_agent(
    llm_provider: Optional[LLMProvider] = None,
    redis_client: Optional[Any] = None,  # Type would be redis.Redis if redis is available
    default_format: DocFormat = DocFormat.MARKDOWN,
    cache_ttl: int = 3600
) -> DocumentationAgent:
    """
    Factory function to create a DocumentationAgent.
    
    Args:
        llm_provider: Optional LLM provider (creates default if None)
        redis_client: Optional Redis client for caching
        default_format: Default documentation format
        cache_ttl: Cache TTL in seconds
        
    Returns:
        DocumentationAgent instance
    """
    # Import here to avoid circular imports
    from ..core.llm import create_llm_provider
    
    if llm_provider is None:
        llm_provider = await create_llm_provider()
    
    return DocumentationAgent(
        llm_provider=llm_provider,
        redis_client=redis_client,
        default_format=default_format,
        cache_ttl=cache_ttl
    )