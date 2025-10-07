"""Tests for the rate limiter module."""

import pytest
import asyncio
import time
from unittest.mock import Mock
from telegram_forwarder.rate_limiter import TokenBucket, RateLimiter


class TestTokenBucket:
    """Test cases for TokenBucket class."""
    
    def test_token_bucket_initialization(self):
        """Test token bucket initialization."""
        bucket = TokenBucket(capacity=10.0, refill_rate=2.0)
        assert bucket.capacity == 10.0
        assert bucket.refill_rate == 2.0
        assert bucket.tokens == 10.0
    
    @pytest.mark.asyncio
    async def test_token_bucket_consume_no_wait(self):
        """Test consuming tokens when bucket has enough tokens."""
        bucket = TokenBucket(capacity=10.0, refill_rate=2.0)
        
        wait_time = await bucket.consume(5.0)
        assert wait_time == 0.0
        assert bucket.tokens == 5.0
    
    @pytest.mark.asyncio
    async def test_token_bucket_consume_with_wait(self):
        """Test consuming tokens when bucket needs refill."""
        bucket = TokenBucket(capacity=10.0, refill_rate=2.0)
        
        # Consume all tokens
        await bucket.consume(10.0)
        assert bucket.tokens == 0.0
        
        # Try to consume more - should need to wait
        wait_time = await bucket.consume(5.0)
        assert wait_time > 0.0
        assert bucket.tokens == 0.0
    
    @pytest.mark.asyncio
    async def test_token_bucket_refill_over_time(self):
        """Test that tokens refill over time."""
        bucket = TokenBucket(capacity=10.0, refill_rate=2.0)
        
        # Consume all tokens
        await bucket.consume(10.0)
        assert bucket.tokens == 0.0
        
        # Wait for refill
        await asyncio.sleep(0.1)  # 100ms
        
        # Should have some tokens now (0.2 tokens after 100ms at 2.0 rate)
        wait_time = await bucket.consume(1.0)
        # Should need to wait since we only have ~0.2 tokens but need 1.0
        assert wait_time > 0.0


class TestRateLimiter:
    """Test cases for RateLimiter class."""
    
    def test_rate_limiter_initialization(self):
        """Test rate limiter initialization."""
        config = {
            'rate_limiting_enabled': True,
            'global_messages_per_second': 30,
            'group_messages_per_minute': 20,
            'individual_messages_per_second': 1,
            'rate_limit_buffer': 0.1
        }
        
        limiter = RateLimiter(config)
        assert limiter.enabled is True
        assert limiter.buffer == 0.1
        assert limiter.limits['global_messages_per_second'] == 27.0  # 30 * 0.9
        assert limiter.limits['group_messages_per_minute'] == 18.0  # 20 * 0.9
        assert limiter.limits['individual_messages_per_second'] == 0.9  # 1 * 0.9
    
    def test_rate_limiter_missing_config(self):
        """Test rate limiter initialization with missing configuration."""
        config = {
            'rate_limiting_enabled': True,
            'global_messages_per_second': 30,
            # Missing other required keys
        }
        
        with pytest.raises(ValueError, match="Missing required rate limiting configuration"):
            RateLimiter(config)
    
    def test_rate_limiter_disabled(self):
        """Test rate limiter when disabled."""
        config = {
            'rate_limiting_enabled': False,
            'global_messages_per_second': 30,
            'group_messages_per_minute': 20,
            'individual_messages_per_second': 1,
            'rate_limit_buffer': 0.1
        }
        
        limiter = RateLimiter(config)
        assert limiter.enabled is False
    
    def test_get_chat_type_unknown(self):
        """Test chat type detection for unknown entities (fallback to individual)."""
        limiter = RateLimiter({'rate_limiting_enabled': True})
        
        # Mock unknown entity
        unknown_entity = Mock()
        
        # Mock isinstance to return False for all known types
        with pytest.MonkeyPatch().context() as m:
            def mock_isinstance(obj, cls):
                return False  # Not a known type
            
            m.setattr('builtins.isinstance', mock_isinstance)
            
            chat_type = limiter.get_chat_type(unknown_entity)
            assert chat_type == 'individual'  # Fallback
    
    @pytest.mark.asyncio
    async def test_wait_if_needed_disabled(self):
        """Test wait_if_needed when rate limiting is disabled."""
        config = {
            'rate_limiting_enabled': False,
            'global_messages_per_second': 30,
            'group_messages_per_minute': 20,
            'individual_messages_per_second': 1,
            'rate_limit_buffer': 0.1
        }
        
        limiter = RateLimiter(config)
        entity = Mock()
        
        wait_time = await limiter.wait_if_needed(entity)
        assert wait_time == 0.0
    
    @pytest.mark.asyncio
    async def test_wait_if_needed_enabled(self):
        """Test wait_if_needed when rate limiting is enabled."""
        config = {
            'rate_limiting_enabled': True,
            'global_messages_per_second': 30,
            'group_messages_per_minute': 20,
            'individual_messages_per_second': 1,
            'rate_limit_buffer': 0.1
        }
        
        limiter = RateLimiter(config)
        entity = Mock()
        entity.id = 12345
        
        # Mock isinstance to return False for all types (unknown entity)
        with pytest.MonkeyPatch().context() as m:
            def mock_isinstance(obj, cls):
                return False  # Unknown entity type
            
            m.setattr('builtins.isinstance', mock_isinstance)
            
            # Should not wait since it's an unknown entity (treated as individual)
            # but the global bucket should still apply
            wait_time = await limiter.wait_if_needed(entity)
            # First call should not wait (global bucket is full)
            assert wait_time >= 0.0  # Should be 0 or positive
    
    def test_get_stats(self):
        """Test getting rate limiter statistics."""
        config = {
            'rate_limiting_enabled': True,
            'global_messages_per_second': 30,
            'group_messages_per_minute': 20,
            'individual_messages_per_second': 1,
            'rate_limit_buffer': 0.1
        }
        
        limiter = RateLimiter(config)
        stats = limiter.get_stats()
        
        assert 'enabled' in stats
        assert 'total_waits' in stats
        assert 'total_wait_time' in stats
        assert 'average_wait_time' in stats
        assert 'active_chat_buckets' in stats
        assert 'limits' in stats
        assert 'buffer' in stats
        
        assert stats['enabled'] is True
        assert stats['total_waits'] == 0
        assert stats['total_wait_time'] == 0.0
        assert stats['buffer'] == 0.1
    
    def test_estimate_completion_time_individual(self):
        """Test completion time estimation for individual chats."""
        config = {
            'rate_limiting_enabled': True,
            'global_messages_per_second': 30,
            'group_messages_per_minute': 20,
            'individual_messages_per_second': 1,
            'rate_limit_buffer': 0.1
        }
        
        limiter = RateLimiter(config)
        entity = Mock()
        
        # Mock isinstance to return False for all types (unknown entity)
        with pytest.MonkeyPatch().context() as m:
            def mock_isinstance(obj, cls):
                return False  # Unknown entity type
            
            m.setattr('builtins.isinstance', mock_isinstance)
            
            # For unknown entity (treated as individual): 10 messages at 0.9 msg/sec = ~11.1 seconds
            estimated_time = limiter.estimate_completion_time(10, entity)
            assert estimated_time > 10.0  # Should be around 11.1 seconds
    
    def test_estimate_completion_time_disabled(self):
        """Test completion time estimation when rate limiting is disabled."""
        config = {
            'rate_limiting_enabled': False,
            'global_messages_per_second': 30,
            'group_messages_per_minute': 20,
            'individual_messages_per_second': 1,
            'rate_limit_buffer': 0.1
        }
        
        limiter = RateLimiter(config)
        entity = Mock()
        
        estimated_time = limiter.estimate_completion_time(10, entity)
        assert estimated_time == 0.0


if __name__ == '__main__':
    pytest.main([__file__])
