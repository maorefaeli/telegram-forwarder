"""Rate limiter for Telegram message forwarding.

This module implements a token bucket algorithm to respect Telegram's rate limits
and prevent overwhelming users or hitting API limits.
"""

import asyncio
import time
from typing import Dict, Optional
from telethon.tl.types import User, Chat, Channel


class TokenBucket:
    """Token bucket implementation for rate limiting."""
    
    def __init__(self, capacity: float, refill_rate: float):
        """Initialize token bucket.
        
        Args:
            capacity: Maximum number of tokens in the bucket
            refill_rate: Tokens added per second
        """
        self.capacity = capacity
        self.refill_rate = refill_rate
        self.tokens = capacity
        self.last_refill = time.time()
    
    async def consume(self, tokens: float = 1.0) -> float:
        """Consume tokens from the bucket.
        
        Args:
            tokens: Number of tokens to consume
            
        Returns:
            Time to wait in seconds (0 if no wait needed)
        """
        now = time.time()
        time_passed = now - self.last_refill
        
        # Refill tokens based on time passed
        self.tokens = min(self.capacity, self.tokens + time_passed * self.refill_rate)
        self.last_refill = now
        
        if self.tokens >= tokens:
            self.tokens -= tokens
            return 0.0
        else:
            # Calculate wait time needed
            wait_time = (tokens - self.tokens) / self.refill_rate
            self.tokens = 0.0
            return wait_time


class RateLimiter:
    """Rate limiter for Telegram message forwarding."""
    
    def __init__(self, config: Dict[str, any]):
        """Initialize rate limiter with configuration.
        
        Args:
            config: Configuration dictionary with rate limiting settings
            
        Raises:
            ValueError: If required configuration is missing
        """
        # Validate required configuration
        required_keys = [
            'rate_limiting_enabled',
            'rate_limit_buffer',
            'global_messages_per_second',
            'group_messages_per_minute',
            'individual_messages_per_second'
        ]
        
        missing_keys = [key for key in required_keys if key not in config]
        if missing_keys:
            raise ValueError(
                f"Missing required rate limiting configuration: {', '.join(missing_keys)}. "
                f"Please check your .env file and ensure all rate limiting settings are configured."
            )
        
        self.enabled = config['rate_limiting_enabled']
        self.buffer = config['rate_limit_buffer']
        
        # Base rate limits (Telegram's limits)
        self.base_limits = {
            'global_messages_per_second': config['global_messages_per_second'],
            'group_messages_per_minute': config['group_messages_per_minute'],
            'individual_messages_per_second': config['individual_messages_per_second'],
        }
        
        # Apply buffer to create safe limits
        self.limits = {
            'global_messages_per_second': self.base_limits['global_messages_per_second'] * (1 - self.buffer),
            'group_messages_per_minute': self.base_limits['group_messages_per_minute'] * (1 - self.buffer),
            'individual_messages_per_second': self.base_limits['individual_messages_per_second'] * (1 - self.buffer),
        }
        
        # Initialize token buckets
        self.global_bucket = TokenBucket(
            capacity=self.limits['global_messages_per_second'],
            refill_rate=self.limits['global_messages_per_second']
        )
        
        # Per-chat buckets (for group and individual limits)
        self.chat_buckets: Dict[str, TokenBucket] = {}
        
        # Statistics
        self.total_waits = 0
        self.total_wait_time = 0.0
    
    def get_chat_type(self, entity) -> str:
        """Determine chat type for rate limiting.
        
        Args:
            entity: Telegram entity (User, Chat, or Channel)
            
        Returns:
            str: 'individual', 'group', or 'channel'
        """
        if isinstance(entity, User):
            return 'individual'
        elif isinstance(entity, Chat):
            return 'group'
        elif isinstance(entity, Channel):
            if entity.broadcast:
                return 'channel'  # Broadcast channel
            else:
                return 'group'    # Supergroup (treated as group)
        else:
            # Fallback - treat unknown types as individual
            return 'individual'
    
    def get_chat_bucket_key(self, entity) -> str:
        """Get unique key for chat-specific rate limiting.
        
        Args:
            entity: Telegram entity
            
        Returns:
            str: Unique identifier for the chat
        """
        return f"{entity.__class__.__name__}_{entity.id}"
    
    def get_chat_bucket(self, entity) -> Optional[TokenBucket]:
        """Get or create chat-specific token bucket.
        
        Args:
            entity: Telegram entity
            
        Returns:
            TokenBucket or None if not needed
        """
        chat_type = self.get_chat_type(entity)
        
        if chat_type == 'individual':
            # Individual chats have per-second limits
            bucket_key = self.get_chat_bucket_key(entity)
            if bucket_key not in self.chat_buckets:
                self.chat_buckets[bucket_key] = TokenBucket(
                    capacity=self.limits['individual_messages_per_second'],
                    refill_rate=self.limits['individual_messages_per_second']
                )
            return self.chat_buckets[bucket_key]
        
        elif chat_type == 'group':
            # Groups have per-minute limits
            bucket_key = self.get_chat_bucket_key(entity)
            if bucket_key not in self.chat_buckets:
                self.chat_buckets[bucket_key] = TokenBucket(
                    capacity=self.limits['group_messages_per_minute'],
                    refill_rate=self.limits['group_messages_per_minute'] / 60.0  # Convert to per-second
                )
            return self.chat_buckets[bucket_key]
        
        # Channels use global limit only
        return None
    
    async def wait_if_needed(self, entity) -> float:
        """Wait if rate limiting is needed.
        
        Args:
            entity: Telegram entity to send message to
            
        Returns:
            float: Time waited in seconds
        """
        if not self.enabled:
            return 0.0
        
        chat_type = self.get_chat_type(entity)
        wait_time = 0.0
        
        # Check global rate limit (applies to all messages)
        global_wait = await self.global_bucket.consume(1.0)
        wait_time = max(wait_time, global_wait)
        
        # Check chat-specific rate limit
        chat_bucket = self.get_chat_bucket(entity)
        if chat_bucket:
            chat_wait = await chat_bucket.consume(1.0)
            wait_time = max(wait_time, chat_wait)
        
        # Wait if needed
        if wait_time > 0:
            await asyncio.sleep(wait_time)
            self.total_waits += 1
            self.total_wait_time += wait_time
        
        return wait_time
    
    def get_stats(self) -> Dict[str, any]:
        """Get rate limiting statistics.
        
        Returns:
            dict: Statistics about rate limiting usage
        """
        return {
            'enabled': self.enabled,
            'total_waits': self.total_waits,
            'total_wait_time': self.total_wait_time,
            'average_wait_time': self.total_wait_time / max(1, self.total_waits),
            'active_chat_buckets': len(self.chat_buckets),
            'limits': self.limits,
            'buffer': self.buffer
        }
    
    def estimate_completion_time(self, remaining_messages: int, entity) -> float:
        """Estimate completion time with rate limiting.
        
        Args:
            remaining_messages: Number of messages left to send
            entity: Target entity for rate limiting calculation
            
        Returns:
            float: Estimated time in seconds
        """
        if not self.enabled or remaining_messages <= 0:
            return 0.0
        
        chat_type = self.get_chat_type(entity)
        
        if chat_type == 'individual':
            # Individual chat: limited by per-second rate
            rate = self.limits['individual_messages_per_second']
            return remaining_messages / rate
        
        elif chat_type == 'group':
            # Group: limited by per-minute rate
            rate = self.limits['group_messages_per_minute'] / 60.0  # Convert to per-second
            return remaining_messages / rate
        
        else:  # channel
            # Channel: limited by global rate
            rate = self.limits['global_messages_per_second']
            return remaining_messages / rate
