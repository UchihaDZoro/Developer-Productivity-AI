"""
Simple runner for Property 10 tests that doesn't depend on conftest.py
"""

import sys
import os
import asyncio
import pytest

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

# Mock the settings module before importing LLM
class MockSettings:
    OPENAI_API_KEY = "mock-openai-key"
    GEMINI_API_KEY = "mock-gemini-key"
    DEFAULT_LLM_PROVIDER = "openai"
    DEFAULT_OPENAI_MODEL = "gpt-4"
    DEFAULT_GEMINI_MODEL = "gemini-pro"
    RATE_LIMIT_PER_MINUTE = 60

# Create a mock settings module
sys.modules['config'] = type(sys)('config')
sys.modules['config'].settings = MockSettings()

# Now import the LLM module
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

# Import the property test module
from tests.property.test_property_10_external_api_resilience import (
    test_rate_limiting_property,
    test_retry_logic_property,
    test_configuration_validation_property,
    test_error_handling_property,
    test_token_estimation_property,
    test_provider_factory_property,
    test_rate_limiter_edge_cases,
    test_retry_exponential_backoff,
    test_error_message_clarity,
    test_graceful_degradation
)

async def run_async_test(test_func, *args, **kwargs):
    """Run an async test function"""
    try:
        if asyncio.iscoroutinefunction(test_func):
            await test_func(*args, **kwargs)
        else:
            test_func(*args, **kwargs)
        return True, None
    except Exception as e:
        return False, str(e)

async def main():
    """Run all property tests"""
    print("=" * 70)
    print("Property 10: External API Resilience Tests")
    print("Validates: Requirements 10.4, 11.2")
    print("=" * 70)
    
    test_results = []
    
    # Run property tests
    print("\n1. Testing rate limiting property...")
    success, error = await run_async_test(test_rate_limiting_property)
    test_results.append(("Rate Limiting Property", success, error))
    if success:
        print("   ✓ Passed")
    else:
        print(f"   ✗ Failed: {error}")
    
    print("\n2. Testing retry logic property...")
    success, error = await run_async_test(test_retry_logic_property)
    test_results.append(("Retry Logic Property", success, error))
    if success:
        print("   ✓ Passed")
    else:
        print(f"   ✗ Failed: {error}")
    
    print("\n3. Testing configuration validation property...")
    success, error = await run_async_test(test_configuration_validation_property)
    test_results.append(("Configuration Validation Property", success, error))
    if success:
        print("   ✓ Passed")
    else:
        print(f"   ✗ Failed: {error}")
    
    print("\n4. Testing error handling property...")
    success, error = await run_async_test(test_error_handling_property)
    test_results.append(("Error Handling Property", success, error))
    if success:
        print("   ✓ Passed")
    else:
        print(f"   ✗ Failed: {error}")
    
    print("\n5. Testing token estimation property...")
    success, error = await run_async_test(test_token_estimation_property)
    test_results.append(("Token Estimation Property", success, error))
    if success:
        print("   ✓ Passed")
    else:
        print(f"   ✗ Failed: {error}")
    
    print("\n6. Testing provider factory property...")
    success, error = await run_async_test(test_provider_factory_property)
    test_results.append(("Provider Factory Property", success, error))
    if success:
        print("   ✓ Passed")
    else:
        print(f"   ✗ Failed: {error}")
    
    # Run unit tests
    print("\n7. Testing rate limiter edge cases...")
    success, error = await run_async_test(test_rate_limiter_edge_cases)
    test_results.append(("Rate Limiter Edge Cases", success, error))
    if success:
        print("   ✓ Passed")
    else:
        print(f"   ✗ Failed: {error}")
    
    print("\n8. Testing exponential backoff...")
    success, error = await run_async_test(test_retry_exponential_backoff)
    test_results.append(("Exponential Backoff", success, error))
    if success:
        print("   ✓ Passed")
    else:
        print(f"   ✗ Failed: {error}")
    
    print("\n9. Testing error message clarity...")
    success, error = await run_async_test(test_error_message_clarity)
    test_results.append(("Error Message Clarity", success, error))
    if success:
        print("   ✓ Passed")
    else:
        print(f"   ✗ Failed: {error}")
    
    print("\n10. Testing graceful degradation...")
    success, error = await run_async_test(test_graceful_degradation)
    test_results.append(("Graceful Degradation", success, error))
    if success:
        print("   ✓ Passed")
    else:
        print(f"   ✗ Failed: {error}")
    
    # Summary
    print("\n" + "=" * 70)
    print("TEST SUMMARY")
    print("=" * 70)
    
    passed = sum(1 for _, success, _ in test_results if success)
    total = len(test_results)
    
    for name, success, error in test_results:
        status = "✓ PASS" if success else "✗ FAIL"
        print(f"{status}: {name}")
        if not success and error:
            print(f"     Error: {error}")
    
    print(f"\nTotal: {passed}/{total} tests passed")
    
    if passed == total:
        print("\n✅ All Property 10 tests completed successfully!")
        print("The LLM abstraction layer demonstrates:")
        print("  - Proper rate limiting to prevent API quota exhaustion")
        print("  - Retry logic with exponential backoff for transient failures")
        print("  - Comprehensive error handling with informative messages")
        print("  - Graceful degradation when services are unavailable")
        print("  - Configuration validation and provider factory correctness")
        print("=" * 70)
        return 0
    else:
        print(f"\n❌ {total - passed} tests failed")
        print("=" * 70)
        return 1

if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)