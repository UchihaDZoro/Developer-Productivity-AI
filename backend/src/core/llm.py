"""
LLM Provider Abstraction Layer for Super_DAD

This module provides a consistent interface to multiple LLM providers (OpenAI, Gemini)
with rate limiting, retry logic, and error handling.

Validates: Requirements 10.4, 11.2
"""

import asyncio
import logging
import time
from abc import ABC, abstractmethod
from typing import List, Optional, Dict, Any, Union
from enum import Enum
from dataclasses import dataclass, field
from datetime import datetime, timedelta

import aiohttp
from pydantic import BaseModel, Field, validator

# Try to import settings, but provide fallback for testing
try:
    from src.config import settings
except ImportError:
    # Create a mock settings object for testing
    class MockSettings:
        OPENAI_API_KEY = None
        GEMINI_API_KEY = None
        DEFAULT_LLM_PROVIDER = "openai"
        DEFAULT_OPENAI_MODEL = "gpt-4"
        DEFAULT_GEMINI_MODEL = "gemini-pro"
        RATE_LIMIT_PER_MINUTE = 60
    
    settings = MockSettings()

logger = logging.getLogger(__name__)


# ============================================================================
# Data Models
# ============================================================================

class MessageRole(str, Enum):
    """Role of a message in a chat conversation"""
    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"
    FUNCTION = "function"
    TOOL = "tool"


class Message(BaseModel):
    """A message in a chat conversation"""
    role: MessageRole
    content: str
    name: Optional[str] = None
    tool_calls: Optional[List[Dict[str, Any]]] = None
    tool_call_id: Optional[str] = None


class LLMProviderType(str, Enum):
    """Supported LLM providers"""
    OPENAI = "openai"
    GEMINI = "gemini"


@dataclass
class LLMConfig:
    """Configuration for LLM providers"""
    provider: LLMProviderType
    api_key: str
    model: str
    temperature: float = 0.7
    max_tokens: int = 2000
    timeout: int = 30
    max_retries: int = 3
    retry_delay: float = 1.0
    rate_limit_per_minute: int = 60


@dataclass
class RateLimiter:
    """Rate limiter for API calls"""
    calls_per_minute: int
    _calls: List[float] = field(default_factory=list)
    _lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    
    async def acquire(self) -> None:
        """Acquire permission to make an API call, waiting if necessary"""
        async with self._lock:
            # If rate limit is 0, don't record any calls
            if self.calls_per_minute == 0:
                return
            
            now = time.time()
            # Remove calls older than 1 minute
            cutoff = now - 60.0
            self._calls = [call_time for call_time in self._calls if call_time > cutoff]
            
            # If we're at the limit, wait until we can make another call
            if len(self._calls) >= self.calls_per_minute:
                oldest_call = self._calls[0]
                wait_time = 60.0 - (now - oldest_call)
                if wait_time > 0:
                    logger.debug(f"Rate limit reached, waiting {wait_time:.2f} seconds")
                    await asyncio.sleep(wait_time)
                    # Recalculate after waiting
                    now = time.time()
                    cutoff = now - 60.0
                    self._calls = [call_time for call_time in self._calls if call_time > cutoff]
            
            # Record this call
            self._calls.append(now)
    
    def get_remaining_calls(self) -> int:
        """Get number of remaining calls in the current minute"""
        now = time.time()
        cutoff = now - 60.0
        recent_calls = [call_time for call_time in self._calls if call_time > cutoff]
        return max(0, self.calls_per_minute - len(recent_calls))


# ============================================================================
# Base LLM Provider Interface
# ============================================================================

class LLMProvider(ABC):
    """
    Abstract base class for LLM providers.
    
    Provides a consistent interface to multiple LLM providers with:
    - Rate limiting to prevent API quota exhaustion
    - Retry logic with exponential backoff for transient failures
    - Proper error handling and graceful degradation
    """
    
    def __init__(self, config: LLMConfig):
        self.config = config
        self.rate_limiter = RateLimiter(calls_per_minute=config.rate_limit_per_minute)
        self.session: Optional[aiohttp.ClientSession] = None
    
    async def __aenter__(self):
        """Async context manager entry"""
        self.session = aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=self.config.timeout)
        )
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit"""
        if self.session:
            await self.session.close()
            self.session = None
    
    @abstractmethod
    async def generate(self, prompt: str, **kwargs) -> str:
        """
        Generate text using specified model
        
        Args:
            prompt: The prompt to send to the model
            **kwargs: Additional provider-specific parameters
            
        Returns:
            Generated text response
            
        Raises:
            LLMError: If the API call fails after all retries
        """
        pass
    
    @abstractmethod
    async def chat(self, messages: List[Message], **kwargs) -> str:
        """
        Chat completion with message history
        
        Args:
            messages: List of messages in the conversation
            **kwargs: Additional provider-specific parameters
            
        Returns:
            Generated chat response
            
        Raises:
            LLMError: If the API call fails after all retries
        """
        pass
    
    @abstractmethod
    async def embed(self, text: str, **kwargs) -> List[float]:
        """
        Generate embeddings for text
        
        Args:
            text: Text to generate embeddings for
            **kwargs: Additional provider-specific parameters
            
        Returns:
            List of embedding floats
            
        Raises:
            LLMError: If the API call fails after all retries
        """
        pass
    
    @abstractmethod
    def estimate_tokens(self, text: str) -> int:
        """
        Estimate token count for text
        
        Args:
            text: Text to estimate tokens for
            
        Returns:
            Estimated token count
        """
        pass
    
    async def _make_request_with_retry(self, request_func, *args, **kwargs) -> Any:
        """
        Make an API request with retry logic and rate limiting
        
        Args:
            request_func: Function that makes the API request
            *args: Arguments to pass to request_func
            **kwargs: Keyword arguments to pass to request_func
            
        Returns:
            Response from the API
            
        Raises:
            LLMError: If the API call fails after all retries
        """
        last_error = None
        
        for attempt in range(self.config.max_retries + 1):
            try:
                # Apply rate limiting
                await self.rate_limiter.acquire()
                
                # Make the request
                return await request_func(*args, **kwargs)
                
            except (aiohttp.ClientError, asyncio.TimeoutError) as e:
                last_error = e
                
                # Check if we should retry
                if attempt < self.config.max_retries:
                    # Calculate exponential backoff delay
                    delay = self.config.retry_delay * (2 ** attempt)
                    logger.warning(
                        f"API request failed (attempt {attempt + 1}/{self.config.max_retries + 1}): "
                        f"{str(e)}. Retrying in {delay:.2f} seconds..."
                    )
                    await asyncio.sleep(delay)
                else:
                    logger.error(f"API request failed after {self.config.max_retries + 1} attempts: {str(e)}")
                    raise LLMError(f"API request failed after {self.config.max_retries + 1} attempts: {str(e)}") from e
        
        # This should never be reached, but just in case
        raise LLMError(f"API request failed: {str(last_error)}") from last_error
    
    def _validate_messages(self, messages: List[Message]) -> None:
        """Validate message list structure"""
        if not messages:
            raise ValueError("Messages list cannot be empty")
        
        for i, message in enumerate(messages):
            if not isinstance(message, Message):
                raise TypeError(f"Message at index {i} must be a Message instance, got {type(message)}")
            
            if not message.content.strip():
                raise ValueError(f"Message at index {i} has empty content")


# ============================================================================
# OpenAI Provider Implementation
# ============================================================================

class OpenAIProvider(LLMProvider):
    """OpenAI API provider implementation"""
    
    def __init__(self, config: LLMConfig):
        super().__init__(config)
        if not config.api_key:
            raise ValueError("OpenAI API key is required")
        
        self.base_url = "https://api.openai.com/v1"
        self.headers = {
            "Authorization": f"Bearer {config.api_key}",
            "Content-Type": "application/json"
        }
    
    async def generate(self, prompt: str, **kwargs) -> str:
        """Generate text using OpenAI's completion API"""
        async def _make_request():
            url = f"{self.base_url}/completions"
            data = {
                "model": self.config.model,
                "prompt": prompt,
                "temperature": kwargs.get("temperature", self.config.temperature),
                "max_tokens": kwargs.get("max_tokens", self.config.max_tokens),
                **{k: v for k, v in kwargs.items() if k not in ["temperature", "max_tokens"]}
            }
            
            async with self.session.post(url, headers=self.headers, json=data) as response:
                response.raise_for_status()
                result = await response.json()
                return result["choices"][0]["text"].strip()
        
        return await self._make_request_with_retry(_make_request)
    
    async def chat(self, messages: List[Message], **kwargs) -> str:
        """Chat completion using OpenAI's chat API"""
        self._validate_messages(messages)
        
        async def _make_request():
            url = f"{self.base_url}/chat/completions"
            data = {
                "model": self.config.model,
                "messages": [
                    {
                        "role": msg.role.value,
                        "content": msg.content,
                        **({"name": msg.name} if msg.name else {}),
                        **({"tool_calls": msg.tool_calls} if msg.tool_calls else {}),
                        **({"tool_call_id": msg.tool_call_id} if msg.tool_call_id else {})
                    }
                    for msg in messages
                ],
                "temperature": kwargs.get("temperature", self.config.temperature),
                "max_tokens": kwargs.get("max_tokens", self.config.max_tokens),
                **{k: v for k, v in kwargs.items() if k not in ["temperature", "max_tokens"]}
            }
            
            async with self.session.post(url, headers=self.headers, json=data) as response:
                response.raise_for_status()
                result = await response.json()
                return result["choices"][0]["message"]["content"].strip()
        
        return await self._make_request_with_retry(_make_request)
    
    async def embed(self, text: str, **kwargs) -> List[float]:
        """Generate embeddings using OpenAI's embeddings API"""
        async def _make_request():
            url = f"{self.base_url}/embeddings"
            data = {
                "model": kwargs.get("model", "text-embedding-ada-002"),
                "input": text,
                **{k: v for k, v in kwargs.items() if k != "model"}
            }
            
            async with self.session.post(url, headers=self.headers, json=data) as response:
                response.raise_for_status()
                result = await response.json()
                return result["data"][0]["embedding"]
        
        return await self._make_request_with_retry(_make_request)
    
    def estimate_tokens(self, text: str) -> int:
        """
        Estimate token count for text using OpenAI's tokenizer approximation.
        This is a rough estimate - for exact counts, use tiktoken.
        """
        # Rough approximation: 1 token ≈ 4 characters for English text
        # This is conservative to avoid exceeding token limits
        return len(text) // 4


# ============================================================================
# Gemini Provider Implementation
# ============================================================================

class GeminiProvider(LLMProvider):
    """Google Gemini API provider implementation"""
    
    def __init__(self, config: LLMConfig):
        super().__init__(config)
        if not config.api_key:
            raise ValueError("Gemini API key is required")
        
        self.base_url = "https://generativelanguage.googleapis.com/v1beta"
        self.headers = {
            "Content-Type": "application/json"
        }
    
    async def generate(self, prompt: str, **kwargs) -> str:
        """Generate text using Gemini's generateContent API"""
        async def _make_request():
            url = f"{self.base_url}/models/{self.config.model}:generateContent?key={self.config.api_key}"
            data = {
                "contents": [
                    {
                        "parts": [
                            {"text": prompt}
                        ]
                    }
                ],
                "generationConfig": {
                    "temperature": kwargs.get("temperature", self.config.temperature),
                    "maxOutputTokens": kwargs.get("max_tokens", self.config.max_tokens),
                    **{k: v for k, v in kwargs.items() 
                       if k not in ["temperature", "max_tokens", "model"] and k.startswith("generationConfig.")}
                }
            }
            
            async with self.session.post(url, headers=self.headers, json=data) as response:
                response.raise_for_status()
                result = await response.json()
                return result["candidates"][0]["content"]["parts"][0]["text"].strip()
        
        return await self._make_request_with_retry(_make_request)
    
    async def chat(self, messages: List[Message], **kwargs) -> str:
        """Chat completion using Gemini's chat API"""
        self._validate_messages(messages)
        
        async def _make_request():
            url = f"{self.base_url}/models/{self.config.model}:generateContent?key={self.config.api_key}"
            
            # Convert messages to Gemini format
            contents = []
            for msg in messages:
                if msg.role == MessageRole.SYSTEM:
                    # Gemini doesn't have system messages, prepend to first user message
                    if contents and contents[-1]["role"] == "user":
                        contents[-1]["parts"][0]["text"] = f"System: {msg.content}\n\n{contents[-1]['parts'][0]['text']}"
                    continue
                
                role = "user" if msg.role in [MessageRole.USER, MessageRole.FUNCTION, MessageRole.TOOL] else "model"
                contents.append({
                    "role": role,
                    "parts": [{"text": msg.content}]
                })
            
            data = {
                "contents": contents,
                "generationConfig": {
                    "temperature": kwargs.get("temperature", self.config.temperature),
                    "maxOutputTokens": kwargs.get("max_tokens", self.config.max_tokens),
                    **{k: v for k, v in kwargs.items() 
                       if k not in ["temperature", "max_tokens", "model"] and k.startswith("generationConfig.")}
                }
            }
            
            async with self.session.post(url, headers=self.headers, json=data) as response:
                response.raise_for_status()
                result = await response.json()
                return result["candidates"][0]["content"]["parts"][0]["text"].strip()
        
        return await self._make_request_with_retry(_make_request)
    
    async def embed(self, text: str, **kwargs) -> List[float]:
        """Generate embeddings using Gemini's embeddings API"""
        async def _make_request():
            model = kwargs.get("model", "models/embedding-001")
            url = f"{self.base_url}/{model}:embedContent?key={self.config.api_key}"
            data = {
                "content": {
                    "parts": [
                        {"text": text}
                    ]
                }
            }
            
            async with self.session.post(url, headers=self.headers, json=data) as response:
                response.raise_for_status()
                result = await response.json()
                return result["embedding"]["values"]
        
        return await self._make_request_with_retry(_make_request)
    
    def estimate_tokens(self, text: str) -> int:
        """
        Estimate token count for text using Gemini's tokenizer approximation.
        Gemini uses a different tokenizer than OpenAI.
        """
        # Rough approximation for Gemini: 1 token ≈ 3.5 characters
        # This is conservative to avoid exceeding token limits
        return len(text) // 3


# ============================================================================
# Error Classes
# ============================================================================

class LLMError(Exception):
    """Base exception for LLM provider errors"""
    pass


class RateLimitError(LLMError):
    """Raised when rate limit is exceeded"""
    pass


class AuthenticationError(LLMError):
    """Raised when authentication fails"""
    pass


class InvalidRequestError(LLMError):
    """Raised when the request is invalid"""
    pass


class ServiceUnavailableError(LLMError):
    """Raised when the service is unavailable"""
    pass


# ============================================================================
# Provider Factory
# ============================================================================

class LLMProviderFactory:
    """Factory for creating LLM provider instances"""
    
    @staticmethod
    def create_provider(
        provider_type: Union[LLMProviderType, str],
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        **kwargs
    ) -> LLMProvider:
        """
        Create an LLM provider instance
        
        Args:
            provider_type: Type of provider (openai or gemini)
            api_key: API key for the provider
            model: Model to use
            **kwargs: Additional configuration parameters
            
        Returns:
            LLMProvider instance
            
        Raises:
            ValueError: If provider_type is invalid or required parameters are missing
        """
        if isinstance(provider_type, str):
            try:
                provider_type = LLMProviderType(provider_type.lower())
            except ValueError:
                raise ValueError(f"Invalid provider type: {provider_type}. Must be one of: {[p.value for p in LLMProviderType]}")
        
        # Get API key from settings if not provided
        if not api_key:
            if provider_type == LLMProviderType.OPENAI:
                api_key = settings.OPENAI_API_KEY
            elif provider_type == LLMProviderType.GEMINI:
                api_key = settings.GEMINI_API_KEY
        
        if not api_key:
            raise ValueError(f"{provider_type.value.upper()} API key is required")
        
        # Get default model from settings if not provided
        if not model:
            if provider_type == LLMProviderType.OPENAI:
                model = settings.DEFAULT_OPENAI_MODEL
            elif provider_type == LLMProviderType.GEMINI:
                model = settings.DEFAULT_GEMINI_MODEL
        
        # Create configuration
        config = LLMConfig(
            provider=provider_type,
            api_key=api_key,
            model=model,
            temperature=kwargs.get("temperature", 0.7),
            max_tokens=kwargs.get("max_tokens", 2000),
            timeout=kwargs.get("timeout", 30),
            max_retries=kwargs.get("max_retries", 3),
            retry_delay=kwargs.get("retry_delay", 1.0),
            rate_limit_per_minute=kwargs.get("rate_limit_per_minute", settings.RATE_LIMIT_PER_MINUTE)
        )
        
        # Create provider instance
        if provider_type == LLMProviderType.OPENAI:
            return OpenAIProvider(config)
        elif provider_type == LLMProviderType.GEMINI:
            return GeminiProvider(config)
        else:
            raise ValueError(f"Unsupported provider type: {provider_type}")


# ============================================================================
# Default Provider
# ============================================================================

async def get_default_provider() -> LLMProvider:
    """
    Get the default LLM provider based on settings
    
    Returns:
        Default LLMProvider instance
        
    Raises:
        ValueError: If no valid provider can be created
    """
    provider_type = settings.DEFAULT_LLM_PROVIDER
    
    try:
        return LLMProviderFactory.create_provider(provider_type)
    except ValueError as e:
        logger.error(f"Failed to create default provider: {e}")
        
        # Try to fall back to the other provider if available
        fallback_type = (
            LLMProviderType.GEMINI 
            if provider_type == LLMProviderType.OPENAI.value 
            else LLMProviderType.OPENAI
        )
        
        try:
            logger.info(f"Trying fallback provider: {fallback_type}")
            return LLMProviderFactory.create_provider(fallback_type)
        except ValueError:
            raise ValueError(f"No valid LLM provider available. Please check your API keys.")


# Export public interface
__all__ = [
    "LLMProvider",
    "OpenAIProvider", 
    "GeminiProvider",
    "LLMProviderFactory",
    "get_default_provider",
    "Message",
    "MessageRole",
    "LLMConfig",
    "LLMError",
    "RateLimitError",
    "AuthenticationError",
    "InvalidRequestError",
    "ServiceUnavailableError"
]