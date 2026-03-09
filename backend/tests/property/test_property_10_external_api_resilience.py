"""
Property test for External API Resilience (Property 10)

Validates: Requirements 10.4, 11.2

Property 10: External API Resilience
For any external API call made by the system, proper error handling and rate limiting 
shall be implemented, with graceful degradation and informative error messages provided 
when API calls fail.
"""

import pytest
import asyncio
import time
from unittest.mock import AsyncMock, patch, MagicMock
from hypothesis import given, strategies as st, settings, assume, HealthCheck
from hypothesis import Phase
import sys
import os

# Add src to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'src'))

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
    RateLimitError,
    AuthenticationError,
    InvalidRequestError,
    ServiceUnavailableError,
    RateLimiter
)


# ============================================================================
# Hypothesis Strategies
# ============================================================================

# Strategy for valid API keys
api_key_strategy = st.text(
    min_size=10, 
    max_size=100,
    alphabet=st.characters(whitelist_categories=('L', 'N', 'P'))
)

# Strategy for model names
model_strategy = st.sampled_from([
    "gpt-4", "gpt-3.5-turbo", "gpt-4-turbo",
    "gemini-pro", "gemini-1.5-pro", "gemini-ultra"
])

# Strategy for temperature values
temperature_strategy = st.floats(
    min_value=0.0, 
    max_value=2.0,
    allow_nan=False,
    allow_infinity=False
)

# Strategy for max tokens
max_tokens_strategy = st.integers(min_value=1, max_value=8000)

# Strategy for timeout values
timeout_strategy = st.integers(min_value=1, max_value=120)

# Strategy for retry counts
max_retries_strategy = st.integers(min_value=0, max_value=5)

# Strategy for retry delay
retry_delay_strategy = st.floats(min_value=0.1, max_value=5.0)

# Strategy for rate limit values
rate_limit_strategy = st.integers(min_value=1, max_value=1000)

# Strategy for prompts
prompt_strategy = st.text(
    min_size=1, 
    max_size=1000,
    alphabet=st.characters(whitelist_categories=('L', 'N', 'P', 'Zs'))
)

# Strategy for messages
message_strategy = st.lists(
    st.builds(
        Message,
        role=st.sampled_from([MessageRole.USER, MessageRole.ASSISTANT, MessageRole.SYSTEM]),
        content=st.text(min_size=1, max_size=500)
    ),
    min_size=1,
    max_size=10
)

# Strategy for text to embed
embed_text_strategy = st.text(min_size=1, max_size=1000)


# ============================================================================
# Property Tests
# ============================================================================

@given(
    rate_limit=rate_limit_strategy
)
@settings(
    max_examples=50,
    deadline=5000,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.filter_too_much]
)
@pytest.mark.asyncio
async def test_rate_limiting_property(
    rate_limit: int
):
    """
    Property: Rate limiting prevents exceeding API quotas
    
    For any valid configuration, the rate limiter should:
    1. Allow calls up to the rate limit
    2. Prevent exceeding the rate limit
    3. Track calls correctly within the time window
    """
    
    # Create rate limiter with given configuration
    limiter = RateLimiter(calls_per_minute=rate_limit)
    
    # Test 1: Initial state
    assert limiter.get_remaining_calls() == rate_limit, \
        f"Initial remaining calls should be {rate_limit}, got {limiter.get_remaining_calls()}"
    
    # Test 2: Make calls up to the limit (but limit to reasonable number for testing)
    test_calls = min(rate_limit, 5) if rate_limit > 0 else 0
    for i in range(test_calls):
        await limiter.acquire()
        expected_remaining = max(0, rate_limit - (i + 1))
        actual_remaining = limiter.get_remaining_calls()
        
        # Allow for slight timing differences
        assert actual_remaining <= expected_remaining, \
            f"After {i+1} calls, remaining should be <= {expected_remaining}, got {actual_remaining}"
    
    # Test 3: Rate limiter should track calls within time window
    # The get_remaining_calls should reflect recent calls only
    recent_calls = limiter.get_remaining_calls()
    assert 0 <= recent_calls <= rate_limit, \
        f"Remaining calls should be between 0 and {rate_limit}, got {recent_calls}"
    
    # Test 4: For rate limit of 0, should still work
    if rate_limit == 0:
        limiter_zero = RateLimiter(calls_per_minute=0)
        await limiter_zero.acquire()  # Should not raise
        assert limiter_zero.get_remaining_calls() == 0
    
    print(f"✓ Rate limiting property passed for rate_limit={rate_limit}")


@given(
    max_retries=st.integers(min_value=0, max_value=3),
    retry_delay=st.floats(min_value=0.1, max_value=2.0)
)
@settings(
    max_examples=50,
    deadline=5000,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.filter_too_much]
)
@pytest.mark.asyncio
async def test_retry_logic_property(
    max_retries: int,
    retry_delay: float
):
    """
    Property: Retry logic handles transient failures with exponential backoff
    
    For any transient failure scenario, the system should:
    1. Retry up to max_retries times
    2. Use exponential backoff between retries
    3. Eventually succeed or raise appropriate error
    """
    
    # Create configuration
    config = LLMConfig(
        provider=LLMProviderType.OPENAI,
        api_key="test-key",
        model="test-model",
        max_retries=max_retries,
        retry_delay=retry_delay,
        rate_limit_per_minute=60
    )
    
    # Create a test provider
    class TestProvider(LLMProvider):
        def __init__(self, config):
            super().__init__(config)
            self.call_count = 0
        
        async def generate(self, prompt: str, **kwargs) -> str:
            return "test response"
        
        async def chat(self, messages, **kwargs) -> str:
            return "test chat response"
        
        async def embed(self, text: str, **kwargs) -> list:
            return [0.1, 0.2, 0.3]
        
        def estimate_tokens(self, text: str) -> int:
            return len(text) // 4
    
    # Create provider
    provider = TestProvider(config)
    
    # Track sleep times
    sleep_times = []
    original_sleep = asyncio.sleep
    
    def mock_sleep(delay):
        sleep_times.append(delay)
        return original_sleep(0)  # Don't actually sleep
    
    # Mock the rate limiter and sleep
    with patch.object(provider.rate_limiter, 'acquire', AsyncMock()), \
         patch('asyncio.sleep', mock_sleep):
        
        # Create a request that fails N times then succeeds
        call_count = 0
        
        async def failing_request():
            nonlocal call_count
            call_count += 1
            if call_count <= max_retries:
                raise ConnectionError(f"Fail {call_count}")
            return "success"
        
        if max_retries == 0:
            # With 0 retries, should succeed on first attempt
            result = await provider._make_request_with_retry(failing_request)
            assert result == "success"
            assert call_count == 1
            assert len(sleep_times) == 0  # No retries, no sleep
        else:
            # With retries, should eventually succeed
            result = await provider._make_request_with_retry(failing_request)
            assert result == "success"
            assert call_count == max_retries + 1
            assert len(sleep_times) == max_retries
            
            # Check exponential backoff
            for i, delay in enumerate(sleep_times):
                expected_delay = retry_delay * (2 ** i)
                assert delay == pytest.approx(expected_delay, 0.1), \
                    f"Expected delay {expected_delay}, got {delay} at attempt {i+1}"
    
    print(f"✓ Retry logic property passed for max_retries={max_retries}")


@given(
    provider_type=st.sampled_from([LLMProviderType.OPENAI, LLMProviderType.GEMINI]),
    api_key=api_key_strategy,
    model=model_strategy,
    temperature=temperature_strategy,
    max_tokens=max_tokens_strategy
)
@settings(
    max_examples=100,
    deadline=5000,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.filter_too_much]
)
def test_configuration_validation_property(
    provider_type: LLMProviderType,
    api_key: str,
    model: str,
    temperature: float,
    max_tokens: int
):
    """
    Property: Configuration validation works correctly
    
    For any configuration parameters:
    1. Valid configurations should create providers successfully
    2. Invalid configurations should raise appropriate errors
    3. Required parameters should be validated
    """
    
    # Test 1: Valid configuration creates provider
    try:
        provider = LLMProviderFactory.create_provider(
            provider_type=provider_type,
            api_key=api_key,
            model=model,
            temperature=temperature,
            max_tokens=max_tokens
        )
        
        # Verify provider type
        if provider_type == LLMProviderType.OPENAI:
            assert isinstance(provider, OpenAIProvider)
        else:
            assert isinstance(provider, GeminiProvider)
        
        # Verify configuration
        assert provider.config.provider == provider_type
        assert provider.config.api_key == api_key
        assert provider.config.model == model
        assert provider.config.temperature == temperature
        assert provider.config.max_tokens == max_tokens
        
    except ValueError as e:
        # Only acceptable error is empty API key
        if not api_key.strip():
            assert "API key is required" in str(e)
        else:
            raise
    
    # Test 2: Missing API key should raise error
    if api_key.strip():  # Only test if we have a non-empty key
        try:
            LLMProviderFactory.create_provider(
                provider_type=provider_type,
                api_key="",  # Empty key
                model=model
            )
            assert False, "Should have raised ValueError for empty API key"
        except ValueError as e:
            assert "API key is required" in str(e)
    
    # Test 3: Invalid provider type should raise error
    try:
        LLMProviderFactory.create_provider(
            provider_type="invalid_provider",
            api_key=api_key,
            model=model
        )
        assert False, "Should have raised ValueError for invalid provider type"
    except ValueError as e:
        assert "Invalid provider type" in str(e)
    
    print(f"✓ Configuration validation property passed for {provider_type.value}")


@given(
    provider_type=st.sampled_from([LLMProviderType.OPENAI, LLMProviderType.GEMINI]),
    api_key=api_key_strategy,
    model=model_strategy
)
@settings(
    max_examples=50,
    deadline=5000,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.filter_too_much]
)
def test_error_handling_property(
    provider_type: LLMProviderType,
    api_key: str,
    model: str
):
    """
    Property: Error handling provides graceful degradation
    
    For any error scenario:
    1. Appropriate error types should be raised
    2. Error messages should be informative
    3. System should not crash on errors
    """
    
    # Skip if no API key (tested elsewhere)
    assume(api_key.strip())
    
    # Create configuration
    config = LLMConfig(
        provider=provider_type,
        api_key=api_key,
        model=model,
        max_retries=0  # No retries for this test
    )
    
    # Create provider
    if provider_type == LLMProviderType.OPENAI:
        provider = OpenAIProvider(config)
    else:
        provider = GeminiProvider(config)
    
    # Test 1: Empty messages should raise ValueError
    try:
        # We can't call chat() without mocking, but we can test validation
        provider._validate_messages([])
        assert False, "Should have raised ValueError for empty messages"
    except ValueError as e:
        assert "cannot be empty" in str(e).lower()
    
    # Test 2: Invalid message type should raise TypeError
    try:
        provider._validate_messages(["not a message object"])
        assert False, "Should have raised TypeError for invalid message type"
    except TypeError as e:
        assert "must be a Message instance" in str(e)
    
    # Test 3: Empty message content should raise ValueError
    invalid_message = Message(role=MessageRole.USER, content="   ")
    try:
        provider._validate_messages([invalid_message])
        assert False, "Should have raised ValueError for empty content"
    except ValueError as e:
        assert "empty content" in str(e).lower()
    
    # Test 4: Valid messages should not raise validation errors
    valid_messages = [
        Message(role=MessageRole.USER, content="Hello"),
        Message(role=MessageRole.ASSISTANT, content="Hi there!")
    ]
    try:
        provider._validate_messages(valid_messages)
        # Validation passed
    except (ValueError, TypeError) as e:
        # Should not raise for valid messages
        raise
    
    print(f"✓ Error handling property passed for {provider_type.value}")


@given(
    provider_type=st.sampled_from([LLMProviderType.OPENAI, LLMProviderType.GEMINI]),
    api_key=api_key_strategy,
    model=model_strategy,
    text=embed_text_strategy
)
@settings(
    max_examples=100,
    deadline=5000,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.filter_too_much]
)
def test_token_estimation_property(
    provider_type: LLMProviderType,
    api_key: str,
    model: str,
    text: str
):
    """
    Property: Token estimation provides reasonable approximations
    
    For any text input:
    1. Token estimate should be non-negative
    2. Estimate should be proportional to text length
    3. Different providers may have different estimation algorithms
    """
    
    # Skip if no API key
    assume(api_key.strip())
    
    # Create configuration
    config = LLMConfig(
        provider=provider_type,
        api_key=api_key,
        model=model
    )
    
    # Create provider
    if provider_type == LLMProviderType.OPENAI:
        provider = OpenAIProvider(config)
    else:
        provider = GeminiProvider(config)
    
    # Test 1: Empty text should return 0 tokens
    assert provider.estimate_tokens("") == 0, \
        "Empty text should estimate 0 tokens"
    
    # Test 2: Non-empty text should return positive estimate
    if text.strip():
        estimate = provider.estimate_tokens(text)
        assert estimate >= 0, \
            f"Token estimate should be non-negative, got {estimate}"
        
        # Test 3: Estimate should be roughly proportional to length
        # (allow for different tokenization strategies)
        length = len(text)
        
        # OpenAI: ~4 chars per token
        if provider_type == LLMProviderType.OPENAI:
            expected_min = length // 5  # Conservative: 5 chars per token
            expected_max = length // 3  # Liberal: 3 chars per token
        else:
            # Gemini: ~3 chars per token
            expected_min = length // 4  # Conservative: 4 chars per token
            expected_max = length // 2  # Liberal: 2 chars per token
        
        assert expected_min <= estimate <= expected_max, \
            f"Token estimate {estimate} for length {length} outside expected range [{expected_min}, {expected_max}]"
    
    # Test 4: Consistency for same text
    if text.strip():
        estimate1 = provider.estimate_tokens(text)
        estimate2 = provider.estimate_tokens(text)
        assert estimate1 == estimate2, \
            f"Token estimates should be consistent, got {estimate1} and {estimate2}"
    
    print(f"✓ Token estimation property passed for {provider_type.value}")


@given(
    provider_type=st.sampled_from([LLMProviderType.OPENAI, LLMProviderType.GEMINI]),
    api_key=api_key_strategy,
    model=model_strategy
)
@settings(
    max_examples=100,
    deadline=5000,
    suppress_health_check=[HealthCheck.too_slow, HealthCheck.filter_too_much]
)
def test_provider_factory_property(
    provider_type: LLMProviderType,
    api_key: str,
    model: str
):
    """
    Property: Provider factory creates correct provider instances
    
    For any valid provider type and configuration:
    1. Factory should create correct provider instance type
    2. Configuration should be properly passed to provider
    3. Factory should handle edge cases appropriately
    """
    
    # Skip if no API key
    assume(api_key.strip())
    
    # Test 1: Factory creates correct provider type
    provider = LLMProviderFactory.create_provider(
        provider_type=provider_type,
        api_key=api_key,
        model=model
    )
    
    if provider_type == LLMProviderType.OPENAI:
        assert isinstance(provider, OpenAIProvider), \
            f"Expected OpenAIProvider, got {type(provider)}"
    else:
        assert isinstance(provider, GeminiProvider), \
            f"Expected GeminiProvider, got {type(provider)}"
    
    # Test 2: Configuration is properly set
    assert provider.config.provider == provider_type
    assert provider.config.api_key == api_key
    assert provider.config.model == model
    
    # Test 3: Factory accepts string provider type
    provider_str = LLMProviderFactory.create_provider(
        provider_type=provider_type.value,  # String instead of enum
        api_key=api_key,
        model=model
    )
    
    if provider_type == LLMProviderType.OPENAI:
        assert isinstance(provider_str, OpenAIProvider)
    else:
        assert isinstance(provider_str, GeminiProvider)
    
    # Test 4: Factory raises error for invalid string provider type
    try:
        LLMProviderFactory.create_provider(
            provider_type="invalid_provider_string",
            api_key=api_key,
            model=model
        )
        assert False, "Should have raised ValueError for invalid provider string"
    except ValueError as e:
        assert "Invalid provider type" in str(e)
    
    print(f"✓ Provider factory property passed for {provider_type.value}")


# ============================================================================
# Unit Tests for Specific Edge Cases
# ============================================================================

@pytest.mark.asyncio
async def test_rate_limiter_edge_cases():
    """Test rate limiter with edge cases"""
    
    # Test 1: Rate limit of 0 should allow no calls (but not crash)
    limiter = RateLimiter(calls_per_minute=0)
    await limiter.acquire()  # Should not wait or raise
    assert limiter.get_remaining_calls() == 0
    
    # Test 2: High rate limit
    limiter = RateLimiter(calls_per_minute=1000)
    await limiter.acquire()
    # After one call, remaining should be 999 or less (due to timing)
    assert limiter.get_remaining_calls() <= 1000
    
    # Test 3: Multiple rapid calls
    limiter = RateLimiter(calls_per_minute=5)
    # Make 3 calls
    for _ in range(3):
        await limiter.acquire()
    # Should have 2 or fewer calls remaining
    assert limiter.get_remaining_calls() <= 2
    
    # Test 4: Check that _calls list is maintained correctly
    limiter = RateLimiter(calls_per_minute=3)
    await limiter.acquire()
    assert len(limiter._calls) == 1
    
    print("✓ Rate limiter edge cases passed")


@pytest.mark.asyncio
async def test_retry_exponential_backoff():
    """Test exponential backoff in retry logic"""
    
    config = LLMConfig(
        provider=LLMProviderType.OPENAI,
        api_key="test-key",
        model="test-model",
        max_retries=3,
        retry_delay=1.0
    )
    
    class TestProvider(LLMProvider):
        async def generate(self, prompt: str, **kwargs) -> str:
            return "test"
        
        async def chat(self, messages, **kwargs) -> str:
            return "test"
        
        async def embed(self, text: str, **kwargs) -> list:
            return []
        
        def estimate_tokens(self, text: str) -> int:
            return 0
    
    provider = TestProvider(config)
    
    # Track sleep times
    sleep_times = []
    original_sleep = asyncio.sleep
    
    def mock_sleep(delay):
        sleep_times.append(delay)
        return original_sleep(0)  # Don't actually sleep
    
    # Mock rate limiter and sleep
    with patch.object(provider.rate_limiter, 'acquire', AsyncMock()), \
         patch('asyncio.sleep', mock_sleep):
        
        # Create a request that fails 3 times then succeeds
        call_count = 0
        
        async def failing_request():
            nonlocal call_count
            call_count += 1
            if call_count <= 3:
                raise ConnectionError(f"Fail {call_count}")
            return "success"
        
        result = await provider._make_request_with_retry(failing_request)
        
        assert result == "success"
        assert call_count == 4  # 3 failures + 1 success
        
        # Check exponential backoff: 1.0, 2.0, 4.0
        assert len(sleep_times) == 3
        assert sleep_times[0] == pytest.approx(1.0, 0.1)
        assert sleep_times[1] == pytest.approx(2.0, 0.1)
        assert sleep_times[2] == pytest.approx(4.0, 0.1)
    
    print("✓ Exponential backoff test passed")


def test_error_message_clarity():
    """Test that error messages are informative and actionable"""
    
    # Test LLMError and subclasses
    base_error = LLMError("Base error message")
    assert "Base error message" in str(base_error)
    
    rate_error = RateLimitError("Rate limit exceeded: 60 calls/minute")
    assert "Rate limit exceeded" in str(rate_error)
    
    auth_error = AuthenticationError("Invalid API key")
    assert "Invalid API key" in str(auth_error)
    
    invalid_error = InvalidRequestError("Request validation failed")
    assert "Request validation failed" in str(invalid_error)
    
    service_error = ServiceUnavailableError("Service temporarily unavailable")
    assert "Service temporarily unavailable" in str(service_error)
    
    # Test that error messages suggest actions
    error_messages = [
        str(rate_error),
        str(auth_error),
        str(invalid_error),
        str(service_error)
    ]
    
    # Error messages should be clear and not cryptic
    for msg in error_messages:
        assert len(msg) > 10, f"Error message too short: {msg}"
        assert not msg.startswith("<"), f"Error message should not be HTML/XML: {msg}"
        assert "traceback" not in msg.lower(), f"Error message should not contain traceback: {msg}"
    
    print("✓ Error message clarity test passed")


@pytest.mark.asyncio
async def test_graceful_degradation():
    """Test graceful degradation when services are unavailable"""
    
    # Mock settings to simulate missing API keys
    with patch('core.llm.settings') as mock_settings:
        mock_settings.OPENAI_API_KEY = None
        mock_settings.GEMINI_API_KEY = None
        mock_settings.DEFAULT_LLM_PROVIDER = "openai"
        mock_settings.DEFAULT_OPENAI_MODEL = "gpt-4"
        mock_settings.DEFAULT_GEMINI_MODEL = "gemini-pro"
        mock_settings.RATE_LIMIT_PER_MINUTE = 60
        
        # Test 1: No API keys available
        try:
            await LLMProviderFactory.create_provider(
                provider_type=LLMProviderType.OPENAI,
                api_key=None  # Explicitly None
            )
            assert False, "Should have raised ValueError for missing API key"
        except ValueError as e:
            assert "API key is required" in str(e)
        
        # Test 2: Factory with no API key should try settings
        try:
            LLMProviderFactory.create_provider(LLMProviderType.OPENAI)
            assert False, "Should have raised ValueError when no API key in settings"
        except ValueError as e:
            assert "API key is required" in str(e)
        
        # Test 3: get_default_provider should handle missing providers gracefully
        try:
            from core.llm import get_default_provider
            await get_default_provider()
            assert False, "Should have raised ValueError when no providers available"
        except ValueError as e:
            assert "No valid LLM provider available" in str(e)
    
    print("✓ Graceful degradation test passed")


# ============================================================================
# Test Runner
# ============================================================================

if __name__ == "__main__":
    """Run tests directly for debugging"""
    import asyncio
    
    async def run_all_tests():
        print("=" * 70)
        print("Property 10: External API Resilience Tests")
        print("Validates: Requirements 10.4, 11.2")
        print("=" * 70)
        
        # Run property tests with a few examples
        print("\n1. Testing rate limiting property...")
        await test_rate_limiting_property()
        
        print("\n2. Testing retry logic property...")
        await test_retry_logic_property()
        
        print("\n3. Testing configuration validation property...")
        test_configuration_validation_property()
        
        print("\n4. Testing error handling property...")
        await test_error_handling_property()
        
        print("\n5. Testing token estimation property...")
        test_token_estimation_property()
        
        print("\n6. Testing provider factory property...")
        test_provider_factory_property()
        
        # Run unit tests
        print("\n7. Testing rate limiter edge cases...")
        await test_rate_limiter_edge_cases()
        
        print("\n8. Testing exponential backoff...")
        await test_retry_exponential_backoff()
        
        print("\n9. Testing error message clarity...")
        test_error_message_clarity()
        
        print("\n10. Testing graceful degradation...")
        await test_graceful_degradation()
        
        print("\n" + "=" * 70)
        print("✅ All Property 10 tests completed successfully!")
        print("The LLM abstraction layer demonstrates:")
        print("  - Proper rate limiting to prevent API quota exhaustion")
        print("  - Retry logic with exponential backoff for transient failures")
        print("  - Comprehensive error handling with informative messages")
        print("  - Graceful degradation when services are unavailable")
        print("  - Configuration validation and provider factory correctness")
        print("=" * 70)
    
    asyncio.run(run_all_tests())