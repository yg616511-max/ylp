"""
Retry Logic and Idempotency Tests
"""

import pytest
import time
from unittest.mock import AsyncMock, MagicMock, patch

from app.core.retry import (
    RetryConfig,
    RetryPolicy,
    RetryExecutor,
    InMemoryIdempotencyStore,
    RedisIdempotencyStore,
    CircuitBreaker,
    CircuitBreakerState,
    CircuitBreakerOpenError,
    retryable,
)
from app.core.utils.crypto import generate_idempotency_key


class TestRetryConfig:
    """Test RetryConfig."""

    def test_default_config(self):
        """Test default retry configuration."""
        config = RetryConfig()
        assert config.max_attempts == 3
        assert config.base_delay == 1.0
        assert config.max_delay == 60.0
        assert config.policy == RetryPolicy.EXPONENTIAL
        assert config.jitter is True

    def test_custom_config(self):
        """Test custom retry configuration."""
        config = RetryConfig(
            max_attempts=5,
            base_delay=2.0,
            max_delay=120.0,
            policy=RetryPolicy.LINEAR,
            jitter=False,
        )
        assert config.max_attempts == 5
        assert config.base_delay == 2.0
        assert config.policy == RetryPolicy.LINEAR
        assert config.jitter is False


class TestRetryPolicy:
    """Test retry delay calculation for different policies."""

    def test_exponential_backoff(self):
        """Test exponential backoff delays."""
        config = RetryConfig(policy=RetryPolicy.EXPONENTIAL, base_delay=1.0, jitter=False)
        executor = RetryExecutor(config)

        delays = [executor._calculate_delay(attempt) for attempt in range(5)]
        # 1, 2, 4, 8, 16
        assert delays == [1.0, 2.0, 4.0, 8.0, 16.0]

    def test_linear_backoff(self):
        """Test linear backoff delays."""
        config = RetryConfig(policy=RetryPolicy.LINEAR, base_delay=2.0, jitter=False)
        executor = RetryExecutor(config)

        delays = [executor._calculate_delay(attempt) for attempt in range(5)]
        # 2, 4, 6, 8, 10
        assert delays == [2.0, 4.0, 6.0, 8.0, 10.0]

    def test_fibonacci_backoff(self):
        """Test Fibonacci backoff delays."""
        config = RetryConfig(policy=RetryPolicy.FIBONACCI, base_delay=1.0, jitter=False)
        executor = RetryExecutor(config)

        delays = [executor._calculate_delay(attempt) for attempt in range(6)]
        # 1, 1, 2, 3, 5, 8
        assert delays == [1.0, 1.0, 2.0, 3.0, 5.0, 8.0]

    def test_fixed_backoff(self):
        """Test fixed delay."""
        config = RetryConfig(policy=RetryPolicy.FIXED, base_delay=5.0, jitter=False)
        executor = RetryExecutor(config)

        delays = [executor._calculate_delay(attempt) for attempt in range(4)]
        assert all(d == 5.0 for d in delays)

    def test_max_delay_cap(self):
        """Test max delay cap."""
        config = RetryConfig(policy=RetryPolicy.EXPONENTIAL, base_delay=10.0, max_delay=30.0, jitter=False)
        executor = RetryExecutor(config)

        delays = [executor._calculate_delay(attempt) for attempt in range(5)]
        # 10, 20, 30, 30, 30 (capped at max_delay)
        assert delays[:2] == [10.0, 20.0]
        assert all(d == 30.0 for d in delays[2:])

    def test_jitter_adds_randomness(self):
        """Test jitter adds randomness to delays."""
        config = RetryConfig(policy=RetryPolicy.FIXED, base_delay=10.0, jitter=True)
        executor = RetryExecutor(config)

        delays = [executor._calculate_delay(0) for _ in range(100)]
        # With jitter, delays should be around 5-10 (±50%)
        assert all(5.0 <= d <= 10.0 for d in delays)


class TestRetryExecutor:
    """Test RetryExecutor execution."""

    @pytest.mark.asyncio
    async def test_successful_execution(self):
        """Test successful execution without retries."""
        config = RetryConfig(max_attempts=3)
        executor = RetryExecutor(config)

        mock_func = AsyncMock(return_value="success")
        result = await executor.execute(mock_func, "arg1", kwarg1="value")

        assert result == "success"
        assert mock_func.call_count == 1

    @pytest.mark.asyncio
    async def test_retry_on_exception(self):
        """Test retry on exception."""
        config = RetryConfig(max_attempts=3, base_delay=0.01, jitter=False)
        executor = RetryExecutor(config)

        mock_func = AsyncMock(side_effect=[ValueError("fail"), ValueError("fail"), "success"])
        result = await executor.execute(mock_func)

        assert result == "success"
        assert mock_func.call_count == 3

    @pytest.mark.asyncio
    async def test_max_attempts_exceeded(self):
        """Test max attempts exceeded."""
        config = RetryConfig(max_attempts=3, base_delay=0.01, jitter=False)
        executor = RetryExecutor(config)

        mock_func = AsyncMock(side_effect=ValueError("always fails"))

        with pytest.raises(ValueError, match="always fails"):
            await executor.execute(mock_func)

        assert mock_func.call_count == 3

    @pytest.mark.asyncio
    async def test_non_retryable_exception(self):
        """Test non-retryable exception stops retries."""
        config = RetryConfig(max_attempts=3, base_delay=0.01)
        executor = RetryExecutor(config)

        class NonRetryableError(Exception):
            pass

        mock_func = AsyncMock(side_effect=NonRetryableError("non-retryable"))

        with pytest.raises(NonRetryableError):
            await executor.execute(mock_func, retryable_exceptions=(ValueError,))

        assert mock_func.call_count == 1

    @pytest.mark.asyncio
    async def test_retryable_exceptions_tuple(self):
        """Test specifying retryable exceptions."""
        config = RetryConfig(max_attempts=3, base_delay=0.01, jitter=False)
        executor = RetryExecutor(config)

        mock_func = AsyncMock(side_effect=[ValueError("retryable"), "success"])
        result = await executor.execute(mock_func, retryable_exceptions=(ValueError, TypeError))

        assert result == "success"
        assert mock_func.call_count == 2

    @pytest.mark.asyncio
    async def test_sync_function(self):
        """Test executing synchronous function."""
        config = RetryConfig(max_attempts=3, base_delay=0.01, jitter=False)
        executor = RetryExecutor(config)

        call_count = 0

        def sync_func():
            nonlocal call_count
            call_count += 1
            if call_count < 2:
                raise ValueError("fail")
            return "success"

        result = await executor.execute(sync_func)
        assert result == "success"
        assert call_count == 2


class TestInMemoryIdempotencyStore:
    """Test in-memory idempotency store."""

    @pytest.fixture
    def store(self):
        return InMemoryIdempotencyStore()

    @pytest.mark.asyncio
    async def test_acquire_new_key(self, store):
        """Test acquiring new idempotency key."""
        key = "test_key_123"
        result = await store.acquire(key, ttl=300)
        assert result is True

    @pytest.mark.asyncio
    async def test_acquire_duplicate_key(self, store):
        """Test acquiring duplicate key fails."""
        key = "test_key_123"
        await store.acquire(key)
        result = await store.acquire(key)
        assert result is False

    @pytest.mark.asyncio
    async def test_release_key(self, store):
        """Test releasing key."""
        key = "test_key_123"
        await store.acquire(key)
        await store.release(key)
        # Should be able to acquire again
        result = await store.acquire(key)
        assert result is True

    @pytest.mark.asyncio
    async def test_ttl_expiration(self, store):
        """Test TTL expiration."""
        key = "test_key_ttl"
        await store.acquire(key, ttl=1)  # 1 second TTL
        await store.acquire(key)  # Should fail
        # Wait for expiration
        import asyncio
        await asyncio.sleep(1.1)
        result = await store.acquire(key)
        assert result is True


class TestRedisIdempotencyStore:
    """Test Redis idempotency store (mocked)."""

    @pytest.fixture
    def mock_redis(self):
        return AsyncMock()

    @pytest.fixture
    def store(self, mock_redis):
        return RedisIdempotencyStore(redis_client=mock_redis)

    @pytest.mark.asyncio
    async def test_acquire_success(self, store, mock_redis):
        """Test successful acquire."""
        mock_redis.set.return_value = True  # SET NX EX returns True
        result = await store.acquire("test_key", ttl=300)
        assert result is True
        mock_redis.set.assert_called_once()

    @pytest.mark.asyncio
    async def test_acquire_failure(self, store, mock_redis):
        """Test acquire failure when key exists."""
        mock_redis.set.return_value = False  # SET NX EX returns False
        result = await store.acquire("test_key", ttl=300)
        assert result is False

    @pytest.mark.asyncio
    async def test_release(self, store, mock_redis):
        """Test releasing key."""
        mock_redis.delete.return_value = 1
        await store.release("test_key")
        mock_redis.delete.assert_called_once_with("test_key")


class TestCircuitBreaker:
    """Test circuit breaker."""

    @pytest.fixture
    def breaker(self):
        return CircuitBreaker(failure_threshold=3, recovery_timeout=60)

    def test_initial_state(self, breaker):
        """Test initial state is closed."""
        assert breaker.state == CircuitBreakerState.CLOSED
        assert breaker.failure_count == 0

    def test_failure_threshold(self, breaker):
        """Test opening after failure threshold."""
        for _ in range(3):
            breaker.record_failure()
        assert breaker.state == CircuitBreakerState.OPEN

    def test_success_resets_failures(self, breaker):
        """Test success resets failure count."""
        breaker.record_failure()
        breaker.record_failure()
        breaker.record_success()
        assert breaker.failure_count == 0
        assert breaker.state == CircuitBreakerState.CLOSED

    def test_open_state_blocks_calls(self, breaker):
        """Test open state blocks calls."""
        for _ in range(3):
            breaker.record_failure()

        with pytest.raises(Exception, match="Circuit breaker is OPEN"):
            breaker.call(lambda: "success")

    def test_half_open_after_timeout(self, breaker):
        """Test half-open state after timeout."""
        breaker.recovery_timeout = 0  # Immediate recovery for test
        for _ in range(3):
            breaker.record_failure()

        # Wait a bit
        import time
        time.sleep(0.01)

        # Should transition to half-open
        assert breaker.state == CircuitBreakerState.HALF_OPEN

    def test_half_open_success_closes(self, breaker):
        """Test success in half-open closes circuit."""
        breaker.recovery_timeout = 0
        for _ in range(3):
            breaker.record_failure()
        import time
        time.sleep(0.01)

        # Successful call should close
        result = breaker.call(lambda: "success")
        assert result == "success"
        assert breaker.state == CircuitBreakerState.CLOSED

    def test_half_open_failure_reopens(self, breaker):
        """Test failure in half-open reopens circuit."""
        breaker.recovery_timeout = 0
        for _ in range(3):
            breaker.record_failure()
        import time
        time.sleep(0.01)

        # Failed call should reopen
        with pytest.raises(Exception):
            breaker.call(lambda: (_ for _ in ()).throw(ValueError("fail")))

        assert breaker.state == CircuitBreakerState.OPEN


class TestRetryableDecorator:
    """Test @retryable decorator."""

    @pytest.mark.asyncio
    async def test_decorator_success(self):
        """Test decorator on successful function."""
        call_count = 0

        @retryable(max_attempts=3, base_delay=0.01)
        async def success_func():
            nonlocal call_count
            call_count += 1
            return "success"

        result = await success_func()
        assert result == "success"
        assert call_count == 1

    @pytest.mark.asyncio
    async def test_decorator_retry(self):
        """Test decorator retries on failure."""
        call_count = 0

        @retryable(max_attempts=3, base_delay=0.01, retryable_exceptions=(ValueError,))
        async def fail_then_success():
            nonlocal call_count
            call_count += 1
            if call_count < 2:
                raise ValueError("fail")
            return "success"

        result = await fail_then_success()
        assert result == "success"
        assert call_count == 2

    @pytest.mark.asyncio
    async def test_decorator_max_attempts(self):
        """Test decorator max attempts exceeded."""
        call_count = 0

        @retryable(max_attempts=3, base_delay=0.01)
        async def always_fail():
            nonlocal call_count
            call_count += 1
            raise ValueError("fail")

        with pytest.raises(ValueError):
            await always_fail()
        assert call_count == 3


class TestRetryIntegration:
    """Integration tests for retry with idempotency."""

    @pytest.mark.asyncio
    async def test_idempotent_retry(self):
        """Test retry with idempotency key."""
        from app.core.retry import InMemoryIdempotencyStore
        from app.core.utils.crypto import generate_idempotency_key

        store = InMemoryIdempotencyStore()
        config = RetryConfig(max_attempts=3, base_delay=0.01, jitter=False)
        executor = RetryExecutor(config, idempotency_store=store)

        idem_key = generate_idempotency_key()
        call_count = 0

        async def idempotent_operation():
            nonlocal call_count
            # Check idempotency
            acquired = await store.acquire(idem_key, ttl=300)
            if not acquired:
                raise ValueError("Duplicate request")
            call_count += 1
            if call_count < 2:
                await store.release(idem_key)  # Release to allow retry
                raise ValueError("Temporary failure")
            return "success"

        result = await executor.execute(idempotent_operation)
        assert result == "success"
        assert call_count == 2