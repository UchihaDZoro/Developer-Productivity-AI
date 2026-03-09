"""
Unit tests for LLM Provider abstraction layer

Validates: Requirements 10.4, 11.2
"""

import pytest
import asyncio
import sys
import os
from unittest.mock import AsyncMock, MagicMock, patch
from typing import List

# Add src to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../../src'))

from core.llm import (
    LLMProvider,
    OpenAIProvider,
    GeminiProvider,
    LLMProviderFactory,
    Message,
    MessageRole,
    LLMConfig,
    LLMProviderType,
    LLMError,
    RateLimiter
)


# ============================================================================
# Test Data
# ============================================================================

TEST_OPENAI_API_KEY = "test-openai-key-123"
TEST_GEMINI_API_KEY = "test-gemini-key-456"

TEST_CONFIG = LLMConfig(
    provider=LLMProviderType.OPENAI,
    api_key=TEST_OPENAI_API_KEY,
    model="gpt-4",
    temperature=0.7,
    max_tokens=1000,
    timeout=30,
    max_retries=3,
    retry_delay=0.1,  # Short delay for tests
    rate_limit_per_minute=10
)

TEST_MESSAGES = [
    Message(role=MessageRole.SYSTEM, content="You are a helpful assistant."),
    Message(role=MessageRole.USER, content="Hello, how are you?")
]

TEST_PROMPT = "Write a short poem about programming."


# ============================================================================
# RateLimiter Tests
# ============================================================================

@pytest.mark.asyncio
async def test_rate_limiter_acquire_within_limit():
    """Test rate limiter allows calls within limit"""
    limiter = RateLimiter(calls_per_minute=5)
    
    # Should acquire immediately when under limit
    await limiter.acquire()
    assert len(limiter._calls) == 1
    
    # Should allow multiple calls
    for _ in range(4):
        await limiter.acquire()
    
    assert len(limiter._calls) == 5


@pytest.mark.asyncio
async def test_rate_limiter_cleanup_old_calls():
    """Test rate limiter cleans up old calls"""
    limiter = RateLimiter(calls_per_minute=5)
    
    # Add a call from more than a minute ago
    import time
    old_time = time.time() - 70  # 70 seconds ago
    limiter._calls.append(old_time)
    
    # Add a recent call
    recent_time = time.time() - 10  # 10 seconds ago
    limiter._calls.append(recent_time)
    
    # Acquire should clean up old call
    await limiter.acquire()
    
    # Only recent call should remain
    assert len(limiter._calls) == 2  # recent + new
    assert old_time not in limiter._calls


# ============================================================================
# Message Model Tests
# ============================================================================

def test_message_model_creation():
    """Test Message model creation and validation"""
    # Test basic message
    message = Message(role=MessageRole.USER, content="Hello")
    assert message.role == MessageRole.USER
    assert message.content == "Hello"
    assert message.name is None
    
    # Test message with name
    message = Message(role=MessageRole.ASSISTANT, content="Hi there", name="Assistant1")
    assert message.name == "Assistant1"
    
    # Test system message
    message = Message(role=MessageRole.SYSTEM, content="You are a helpful assistant.")
    assert message.role == MessageRole.SYSTEM


def test_message_model_validation():
    """Test Message model validation"""
    # Should accept valid roles
    for role in MessageRole:
        message = Message(role=role, content="test")
        assert message.role == role
    
    # Should raise error for invalid content
    with pytest.raises(ValueError):
        Message(role=MessageRole.USER, content="")


# ============================================================================
# LLMConfig Tests
# ============================================================================

def test_llm_config_creation():
    """Test LLMConfig creation"""
    config = LLMConfig(
        provider=LLMProviderType.OPENAI,
        api_key="test-key",
        model="test-model",
        temperature=0.5,
        max_tokens=500,
        timeout=15,
        max_retries=2,
        retry_delay=0.5,
        rate_limit_per_minute=20
    )
    
    assert config.provider == LLMProviderType.OPENAI
    assert config.api_key == "test-key"
    assert config.model == "test-model"
    assert config.temperature == 0.5
    assert config.max_tokens == 500
    assert config.timeout == 15
    assert config.max_retries == 2
    assert config.retry_delay == 0.5
    assert config.rate_limit_per_minute == 20


def test_llm_config_defaults():
    """Test LLMConfig default values"""
    config = LLMConfig(
        provider=LLMProviderType.GEMINI,
        api_key="test-key",
        model="test-model"
    )
    
    assert config.temperature == 0.7  # Default
    assert config.max_tokens == 2000  # Default
    assert config.timeout == 30  # Default
    assert config.max_retries == 3  # Default
    assert config.retry_delay == 1.0  # Default
    assert config.rate_limit_per_minute == 60  # Default


# ============================================================================
# LLMProviderFactory Tests
# ============================================================================

def test_provider_factory_create_openai():
    """Test creating OpenAI provider via factory"""
    provider = LLMProviderFactory.create_provider(
        provider_type=LLMProviderType.OPENAI,
        api_key=TEST_OPENAI_API_KEY,
        model="gpt-4"
    )
    
    assert isinstance(provider, OpenAIProvider)
    assert provider.config.provider == LLMProviderType.OPENAI
    assert provider.config.api_key == TEST_OPENAI_API_KEY
    assert provider.config.model == "gpt-4"


def test_provider_factory_create_gemini():
    """Test creating Gemini provider via factory"""
    provider = LLMProviderFactory.create_provider(
        provider_type=LLMProviderType.GEMINI,
        api_key=TEST_GEMINI_API_KEY,
        model="gemini-pro"
    )
    
    assert isinstance(provider, GeminiProvider)
    assert provider.config.provider == LLMProviderType.GEMINI
    assert provider.config.api_key == TEST_GEMINI_API_KEY
    assert provider.config.model == "gemini-pro"


def test_provider_factory_create_with_string():
    """Test creating provider with string type"""
    provider = LLMProviderFactory.create_provider(
        provider_type="openai",
        api_key=TEST_OPENAI_API_KEY,
        model="gpt-4"
    )
    
    assert isinstance(provider, OpenAIProvider)
    assert provider.config.provider == LLMProviderType.OPENAI


def test_provider_factory_invalid_type():
    """Test factory with invalid provider type"""
    with pytest.raises(ValueError, match="Invalid provider type"):
        LLMProviderFactory.create_provider(
            provider_type="invalid",
            api_key="test-key"
        )


def test_provider_factory_missing_api_key():
    """Test factory with missing API key"""
    with pytest.raises(ValueError, match="API key is required"):
        LLMProviderFactory.create_provider(
            provider_type=LLMProviderType.OPENAI,
            api_key=None
        )


# ============================================================================
# Mock Provider Tests
# ============================================================================

class MockLLMProvider(LLMProvider):
    """Mock LLM provider for testing base class functionality"""
    
    def __init__(self, config: LLMConfig):
        super().__init__(config)
        self.generate_called = False
        self.chat_called = False
        self.embed_called = False
        self.estimate_tokens_called = False
    
    async def generate(self, prompt: str, **kwargs) -> str:
        self.generate_called = True
        return f"Mock response to: {prompt}"
    
    async def chat(self, messages: List[Message], **kwargs) -> str:
        self.chat_called = True
        return "Mock chat response"
    
    async def embed(self, text: str, **kwargs) -> List[float]:
        self.embed_called = True
        return [0.1, 0.2, 0.3]
    
    def estimate_tokens(self, text: str) -> int:
        self.estimate_tokens_called = True
        return len(text) // 4


@pytest.mark.asyncio
async def test_llm_provider_base_methods():
    """Test base LLM provider methods are called correctly"""
    provider = MockLLMProvider(TEST_CONFIG)
    
    # Test generate
    response = await provider.generate(TEST_PROMPT)
    assert provider.generate_called
    assert "Mock response to:" in response
    
    # Test chat
    response = await provider.chat(TEST_MESSAGES)
    assert provider.chat_called
    assert response == "Mock chat response"
    
    # Test embed
    embeddings = await provider.embed("test text")
    assert provider.embed_called
    assert embeddings == [0.1, 0.2, 0.3]
    
    # Test estimate_tokens
    token_count = provider.estimate_tokens("test text")
    assert provider.estimate_tokens_called
    assert token_count == 2  # len("test text") = 9, // 4 = 2


@pytest.mark.asyncio
async def test_llm_provider_validate_messages():
    """Test message validation in base class"""
    provider = MockLLMProvider(TEST_CONFIG)
    
    # Valid messages should pass
    valid_messages = [Message(role=MessageRole.USER, content="Hello")]
    provider._validate_messages(valid_messages)
    
    # Empty messages should fail
    with pytest.raises(ValueError, match="cannot be empty"):
        provider._validate_messages([])
    
    # Non-Message objects should fail
    with pytest.raises(TypeError, match="must be a Message instance"):
        provider._validate_messages(["not a message"])
    
    # Messages with empty content should fail
    with pytest.raises(ValueError, match="has empty content"):
        provider._validate_messages([Message(role=MessageRole.USER, content="")])


@pytest.mark.asyncio
async def test_llm_provider_context_manager():
    """Test LLM provider as async context manager"""
    config = LLMConfig(
        provider=LLMProviderType.OPENAI,
        api_key=TEST_OPENAI_API_KEY,
        model="test-model"
    )
    
    async with MockLLMProvider(config) as provider:
        assert provider.session is not None
        # Should be able to call methods
        response = await provider.generate("test")
        assert "Mock response to:" in response
    
    # Session should be closed after context manager
    assert provider.session is None


# ============================================================================
# Error Handling Tests
# ============================================================================

@pytest.mark.asyncio
async def test_llm_provider_retry_logic():
    """Test retry logic with exponential backoff"""
    config = LLMConfig(
        provider=LLMProviderType.OPENAI,
        api_key=TEST_OPENAI_API_KEY,
        model="test-model",
        max_retries=2,
        retry_delay=0.01  # Very short for testing
    )
    
    provider = MockLLMProvider(config)
    
    # Mock a failing request function
    call_count = 0
    async def failing_request():
        nonlocal call_count
        call_count += 1
        if call_count < 3:  # Fail first two times
            raise ConnectionError(f"Failed attempt {call_count}")
        return "Success on third try"
    
    # Should retry and eventually succeed
    with patch.object(provider, 'rate_limiter') as mock_limiter:
        mock_limiter.acquire = AsyncMock()
        result = await provider._make_request_with_retry(failing_request)
    
    assert result == "Success on third try"
    assert call_count == 3


@pytest.mark.asyncio
async def test_llm_provider_retry_exhausted():
    """Test retry logic when all retries are exhausted"""
    config = LLMConfig(
        provider=LLMProviderType.OPENAI,
        api_key=TEST_OPENAI_API_KEY,
        model="test-model",
        max_retries=2,
        retry_delay=0.01
    )
    
    provider = MockLLMProvider(config)
    
    # Mock a request that always fails
    async def always_failing_request():
        raise ConnectionError("Always fails")
    
    # Should raise LLMError after all retries
    with patch.object(provider, 'rate_limiter') as mock_limiter:
        mock_limiter.acquire = AsyncMock()
        with pytest.raises(LLMError, match="API request failed after 3 attempts"):
            await provider._make_request_with_retry(always_failing_request)


# ============================================================================
# Integration Tests (with mocks)
# ============================================================================

@pytest.mark.asyncio
async def test_openai_provider_mocked():
    """Test OpenAI provider with mocked HTTP requests"""
    config = LLMConfig(
        provider=LLMProviderType.OPENAI,
        api_key=TEST_OPENAI_API_KEY,
        model="gpt-4",
        max_retries=0  # No retries for this test
    )
    
    # Mock response data
    mock_response_data = {
        "choices": [
            {
                "text": "This is a mocked OpenAI response."
            }
        ]
    }
    
    async with OpenAIProvider(config) as provider:
        # Mock the session post method
        mock_response = MagicMock()
        mock_response.raise_for_status = MagicMock()
        mock_response.json = AsyncMock(return_value=mock_response_data)
        
        with patch.object(provider.session, 'post', return_value=AsyncMock(__aenter__=AsyncMock(return_value=mock_response), __aexit__=AsyncMock())) as mock_post:
            # Mock rate limiter to avoid actual waiting
            with patch.object(provider.rate_limiter, 'acquire', AsyncMock()):
                response = await provider.generate(TEST_PROMPT)
                
                # Verify the request was made
                mock_post.assert_called_once()
                call_args = mock_post.call_args
                assert call_args[0][0] == "https://api.openai.com/v1/completions"
                
                # Verify response
                assert response == "This is a mocked OpenAI response."


@pytest.mark.asyncio
async def test_gemini_provider_mocked():
    """Test Gemini provider with mocked HTTP requests"""
    config = LLMConfig(
        provider=LLMProviderType.GEMINI,
        api_key=TEST_GEMINI_API_KEY,
        model="gemini-pro",
        max_retries=0  # No retries for this test
    )
    
    # Mock response data
    mock_response_data = {
        "candidates": [
            {
                "content": {
                    "parts": [
                        {"text": "This is a mocked Gemini response."}
                    ]
                }
            }
        ]
    }
    
    async with GeminiProvider(config) as provider:
        # Mock the session post method
        mock_response = MagicMock()
        mock_response.raise_for_status = MagicMock()
        mock_response.json = AsyncMock(return_value=mock_response_data)
        
        with patch.object(provider.session, 'post', return_value=AsyncMock(__aenter__=AsyncMock(return_value=mock_response), __aexit__=AsyncMock())) as mock_post:
            # Mock rate limiter to avoid actual waiting
            with patch.object(provider.rate_limiter, 'acquire', AsyncMock()):
                response = await provider.generate(TEST_PROMPT)
                
                # Verify the request was made
                mock_post.assert_called_once()
                call_args = mock_post.call_args
                assert "generativelanguage.googleapis.com" in call_args[0][0]
                
                # Verify response
                assert response == "This is a mocked Gemini response."


# ============================================================================
# Edge Case Tests
# ============================================================================

def test_token_estimation_edge_cases():
    """Test token estimation edge cases"""
    config = LLMConfig(
        provider=LLMProviderType.OPENAI,
        api_key=TEST_OPENAI_API_KEY,
        model="test-model"
    )
    
    # Test OpenAI provider token estimation
    openai_provider = OpenAIProvider(config)
    
    # Empty string
    assert openai_provider.estimate_tokens("") == 0
    
    # Short string
    assert openai_provider.estimate_tokens("hi") == 0  # 2 chars // 4 = 0
    
    # Longer string
    assert openai_provider.estimate_tokens("hello world") == 2  # 11 chars // 4 = 2
    
    # Test Gemini provider token estimation
    gemini_config = LLMConfig(
        provider=LLMProviderType.GEMINI,
        api_key=TEST_GEMINI_API_KEY,
        model="test-model"
    )
    gemini_provider = GeminiProvider(gemini_config)
    
    # Gemini uses different estimation
    assert gemini_provider.estimate_tokens("hello world") == 3  # 11 chars // 3 = 3


@pytest.mark.asyncio
async def test_chat_with_system_message():
    """Test chat with system message handling"""
    config = LLMConfig(
        provider=LLMProviderType.GEMINI,
        api_key=TEST_GEMINI_API_KEY,
        model="gemini-pro"
    )
    
    # Messages with system message
    messages_with_system = [
        Message(role=MessageRole.SYSTEM, content="You are a helpful assistant."),
        Message(role=MessageRole.USER, content="What is Python?"),
        Message(role=MessageRole.ASSISTANT, content="Python is a programming language."),
        Message(role=MessageRole.USER, content="Tell me more.")
    ]
    
    provider = GeminiProvider(config)
    
    # Should not raise error for system messages
    # (Gemini doesn't support system messages directly, but our implementation handles them)
    try:
        # We can't easily test the actual HTTP call without mocking,
        # but we can test that validation passes
        provider._validate_messages(messages_with_system)
    except Exception as e:
        pytest.fail(f"Should not raise error for system messages: {e}")


if __name__ == "__main__":
    # Run tests
    pytest.main([__file__, "-v"])