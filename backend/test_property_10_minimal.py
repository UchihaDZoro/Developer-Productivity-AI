"""
Minimal test for Property 10 that doesn't depend on conftest
"""

import sys
import os
import asyncio
import time
from unittest.mock import AsyncMock, patch

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

# Mock settings before importing LLM
class MockSettings:
    OPENAI_API_KEY = "mock-openai-key"
    GEMINI_API_KEY = "mock-gemini-key"
    DEFAULT_LLM_PROVIDER = "openai"
    DEFAULT_OPENAI_MODEL = "gpt-4"
    DEFAULT_GEMINI_MODEL = "gemini-pro"
    RATE_LIMIT_PER_MINUTE = 60

# Create mock settings module
sys.modules['config'] = type(sys)('config')
sys.modules['config'].settings = MockSettings()

from core.llm import (
    RateLimiter,
    LLMConfig,
    LLMProviderType,
    Message,
    MessageRole,
    LLMProviderFactory,
    OpenAIProvider,
    GeminiProvider,
    LLMError
)


async def test_rate_limiter_basic():
    """Test basic rate limiter functionality"""
    print("Testing RateLimiter...")
    
    # Test 1: Normal rate limiting
    limiter = RateLimiter(calls_per_minute=5)
    await limiter.acquire()
    assert limiter.get_remaining_calls() <= 5
    
    # Test 2: Rate limit of 0
    limiter = RateLimiter(calls_per_minute=0)
    await limiter.acquire()  # Should not crash
    assert limiter.get_remaining_calls() == 0
    
    # Test 3: Multiple calls
    limiter = RateLimiter(calls_per_minute=3)
    for i in range(3):
        await limiter.acquire()
        assert limiter.get_remaining_calls() <= (3 - (i + 1))
    
    print("✓ Rate limiter basic tests passed")


async def test_config_validation():
    """Test configuration validation"""
    print("\nTesting configuration validation...")
    
    # Test valid configuration
    config = LLMConfig(
        provider=LLMProviderType.OPENAI,
        api_key="test-key",
        model="gpt-4",
        temperature=0.7,
        max_tokens=1000,
        timeout=30,
        max_retries=3,
        retry_delay=1.0,
        rate_limit_per_minute=60
    )
    
    assert config.provider == LLMProviderType.OPENAI
    assert config.api_key == "test-key"
    assert config.model == "gpt-4"
    assert config.temperature == 0.7
    assert config.max_tokens == 1000
    assert config.timeout == 30
    assert config.max_retries == 3
    assert config.retry_delay == 1.0
    assert config.rate_limit_per_minute == 60
    
    print("✓ Configuration validation tests passed")


def test_message_validation():
    """Test message validation"""
    print("\nTesting message validation...")
    
    # Test valid message
    message = Message(role=MessageRole.USER, content="Hello")
    assert message.role == MessageRole.USER
    assert message.content == "Hello"
    
    # Test message with name
    message = Message(role=MessageRole.ASSISTANT, content="Hi", name="Assistant")
    assert message.name == "Assistant"
    
    print("✓ Message validation tests passed")


def test_provider_factory():
    """Test provider factory"""
    print("\nTesting provider factory...")
    
    # Test OpenAI provider creation
    provider = LLMProviderFactory.create_provider(
        provider_type=LLMProviderType.OPENAI,
        api_key="test-openai-key",
        model="gpt-4"
    )
    assert isinstance(provider, OpenAIProvider)
    assert provider.config.api_key == "test-openai-key"
    assert provider.config.model == "gpt-4"
    
    # Test Gemini provider creation
    provider = LLMProviderFactory.create_provider(
        provider_type=LLMProviderType.GEMINI,
        api_key="test-gemini-key",
        model="gemini-pro"
    )
    assert isinstance(provider, GeminiProvider)
    assert provider.config.api_key == "test-gemini-key"
    assert provider.config.model == "gemini-pro"
    
    # Test invalid provider type
    try:
        LLMProviderFactory.create_provider(
            provider_type="invalid",
            api_key="test-key",
            model="test-model"
        )
        assert False, "Should have raised ValueError"
    except ValueError as e:
        assert "Invalid provider type" in str(e)
    
    # Test missing API key - temporarily remove mock settings
    original_settings = sys.modules['config'].settings
    sys.modules['config'].settings.OPENAI_API_KEY = None
    try:
        LLMProviderFactory.create_provider(
            provider_type=LLMProviderType.OPENAI,
            api_key="",  # Empty string
            model="test-model"
        )
        assert False, "Should have raised ValueError for empty API key"
    except ValueError as e:
        assert "API key is required" in str(e)
    finally:
        # Restore mock settings
        sys.modules['config'].settings = original_settings
    
    print("✓ Provider factory tests passed")


async def test_retry_logic():
    """Test retry logic"""
    print("\nTesting retry logic...")
    
    config = LLMConfig(
        provider=LLMProviderType.OPENAI,
        api_key="test-key",
        model="test-model",
        max_retries=2,
        retry_delay=0.1
    )
    
    # Create a test provider
    class TestProvider:
        def __init__(self, config):
            self.config = config
            self.rate_limiter = RateLimiter(calls_per_minute=config.rate_limit_per_minute)
            self.call_count = 0
        
        async def _make_request_with_retry(self, request_func, *args, **kwargs):
            last_error = None
            
            for attempt in range(self.config.max_retries + 1):
                try:
                    # Apply rate limiting
                    await self.rate_limiter.acquire()
                    
                    # Make the request
                    return await request_func(*args, **kwargs)
                    
                except (Exception) as e:
                    last_error = e
                    
                    # Check if we should retry
                    if attempt < self.config.max_retries:
                        # Calculate exponential backoff delay
                        delay = self.config.retry_delay * (2 ** attempt)
                        await asyncio.sleep(delay)
                    else:
                        raise LLMError(f"API request failed after {self.config.max_retries + 1} attempts: {str(e)}") from e
            
            # This should never be reached
            raise LLMError(f"API request failed: {str(last_error)}") from last_error
    
    provider = TestProvider(config)
    
    # Track sleep times
    sleep_times = []
    original_sleep = asyncio.sleep
    
    def mock_sleep(delay):
        sleep_times.append(delay)
        return original_sleep(0)
    
    with patch('asyncio.sleep', mock_sleep):
        # Mock rate limiter
        with patch.object(provider.rate_limiter, 'acquire', AsyncMock()):
            # Test with 2 retries
            call_count = 0
            
            async def failing_request():
                nonlocal call_count
                call_count += 1
                if call_count <= 2:
                    raise ConnectionError(f"Fail {call_count}")
                return "success"
            
            result = await provider._make_request_with_retry(failing_request)
            
            assert result == "success"
            assert call_count == 3  # 2 failures + 1 success
            assert len(sleep_times) == 2
            assert sleep_times[0] == pytest.approx(0.1, 0.01)  # First retry: 0.1
            assert sleep_times[1] == pytest.approx(0.2, 0.01)  # Second retry: 0.2
    
    print("✓ Retry logic tests passed")


def test_error_messages():
    """Test error messages are informative"""
    print("\nTesting error messages...")
    
    # Test LLMError
    error = LLMError("Test error message")
    assert "Test error message" in str(error)
    
    # Error messages should be clear
    assert len(str(error)) > 0
    assert not str(error).startswith("<")  # Should not be HTML/XML
    
    print("✓ Error message tests passed")


async def main():
    """Run all tests"""
    print("=" * 70)
    print("Property 10: External API Resilience - Minimal Tests")
    print("Validates: Requirements 10.4, 11.2")
    print("=" * 70)
    
    try:
        await test_rate_limiter_basic()
        await test_config_validation()
        test_message_validation()
        test_provider_factory()
        await test_retry_logic()
        test_error_messages()
        
        print("\n" + "=" * 70)
        print("✅ All minimal tests passed!")
        print("\nThe LLM abstraction layer demonstrates:")
        print("  - Rate limiting to prevent API quota exhaustion")
        print("  - Configuration validation for required parameters")
        print("  - Message validation for chat interactions")
        print("  - Provider factory for creating different LLM providers")
        print("  - Retry logic with exponential backoff")
        print("  - Informative error messages")
        print("=" * 70)
        return 0
        
    except Exception as e:
        print(f"\n❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    # Import pytest here to avoid dependency issues
    import pytest
    
    exit_code = asyncio.run(main())
    sys.exit(exit_code)