#!/usr/bin/env python3
"""
Telegram Chat Forwarder Tool

This script helps forward Telegram chat messages from your chat history
to a target recipient with proper date formatting.
"""

import asyncio
import os
import sys
from datetime import datetime, timezone
from typing import Optional

from dotenv import load_dotenv
from telethon import TelegramClient
from telethon.errors import SessionPasswordNeededError, FloodWaitError
from telethon.tl.types import User, Chat, Channel

from .rate_limiter import RateLimiter


def parse_boolean_env(value: str) -> bool:
    """Parse a boolean value from environment variable string.
    
    Args:
        value: String value from environment variable
        
    Returns:
        True if value represents a truthy value, False otherwise
    """
    return value.strip().lower() in ('true', '1', 'yes', 'on')


class TelegramForwarder:
    def __init__(self):
        """Initialize the Telegram forwarder client."""
        load_dotenv()
        
        self.api_id = os.getenv('API_ID')
        self.api_hash = os.getenv('API_HASH')
        self.phone = os.getenv('PHONE')
        self.chat_username_or_id = os.getenv('CHAT_USERNAME_OR_ID')
        self.target_chat_username_or_id = os.getenv('TARGET_CHAT_USERNAME_OR_ID', '').strip()
        
        # Parse optional date filters
        start_date_str = os.getenv('START_DATE', '').strip()
        end_date_str = os.getenv('END_DATE', '').strip()
        
        self.start_date = self._parse_date(start_date_str) if start_date_str else None
        self.end_date = self._parse_date(end_date_str) if end_date_str else None
        
        # Parse dry run mode
        dry_run_str = os.getenv('DRY_RUN', 'false')
        self.dry_run = parse_boolean_env(dry_run_str)
        
        # Parse rate limiting configuration
        rate_limiting_config = {}
        
        # Parse boolean values
        rate_limiting_enabled_str = os.getenv('RATE_LIMITING_ENABLED')
        if rate_limiting_enabled_str is None:
            raise ValueError("Missing required configuration: RATE_LIMITING_ENABLED")
        rate_limiting_config['rate_limiting_enabled'] = parse_boolean_env(rate_limiting_enabled_str)
        
        # Parse numeric values
        for key, env_var in [
            ('rate_limit_buffer', 'RATE_LIMIT_BUFFER'),
            ('global_messages_per_second', 'GLOBAL_MESSAGES_PER_SECOND'),
            ('group_messages_per_minute', 'GROUP_MESSAGES_PER_MINUTE'),
            ('individual_messages_per_second', 'INDIVIDUAL_MESSAGES_PER_SECOND'),
        ]:
            value_str = os.getenv(env_var)
            if value_str is None:
                raise ValueError(f"Missing required configuration: {env_var}")
            try:
                rate_limiting_config[key] = float(value_str)
            except ValueError:
                raise ValueError(f"Invalid configuration value for {env_var}: '{value_str}'. Must be a number.")
        
        # Initialize rate limiter
        self.rate_limiter = RateLimiter(rate_limiting_config)
        
        # Validate required configuration
        if not all([self.api_id, self.api_hash, self.phone, self.chat_username_or_id]):
            raise ValueError(
                "Missing required configuration. Please check your .env file and ensure "
                "API_ID, API_HASH, PHONE, and CHAT_USERNAME_OR_ID are set."
            )
        
        self.client = TelegramClient('session', int(self.api_id), self.api_hash)
        self.friend_entity = None
        self.target_entity = None
    
    def _parse_entity_identifier(self, identifier: str):
        """Parse entity identifier, trying integer format for numeric IDs."""
        if identifier.lstrip('-').isdigit():
            try:
                parsed_id = int(identifier)
                print(f"🔢 Parsed as integer: {parsed_id}")
                return parsed_id
            except ValueError:
                print(f"📝 Using as string: {identifier}")
                return identifier
        else:
            print(f"📝 Using as string: {identifier}")
            return identifier
        
    def _parse_date(self, date_str: str) -> Optional[datetime]:
        """Parse date string in format YYYY-MM-DD HH:MM:SS or YYYY-MM-DD."""
        if not date_str:
            return None
            
        try:
            # Try full format first
            dt = datetime.strptime(date_str, '%Y-%m-%d %H:%M:%S')
        except ValueError:
            try:
                # Try date-only format
                dt = datetime.strptime(date_str, '%Y-%m-%d')
            except ValueError:
                print(f"Warning: Invalid date format '{date_str}'. Use YYYY-MM-DD or YYYY-MM-DD HH:MM:SS")
                return None
        
        # Make the datetime timezone-aware (assume UTC if no timezone specified)
        return dt.replace(tzinfo=timezone.utc)
    
    async def authenticate(self):
        """Authenticate with Telegram."""
        print("🔐 Connecting to Telegram...")
        print(f"📱 Using phone: {self.phone}")
        print(f"🆔 API ID: {self.api_id}")
        
        await self.client.start(phone=self.phone)
        print("✅ Client started successfully")
        
        if not await self.client.is_user_authorized():
            print("📲 Sending verification code to your phone...")
            await self.client.send_code_request(self.phone)
            print("✅ Code sent! Check your phone for the verification code.")
            
            try:
                code = input('🔢 Enter the verification code: ')
                print(f"🔐 Attempting to sign in with code...")
                await self.client.sign_in(self.phone, code)
                print("✅ Signed in successfully!")
            except SessionPasswordNeededError:
                print("🔒 2FA enabled. Password required.")
                password = input('🔑 Enter your 2FA password: ')
                await self.client.sign_in(password=password)
                print("✅ 2FA authentication successful!")
        else:
            print("✅ Already authenticated!")
        
        print("🎉 Successfully authenticated with Telegram!")
    
    async def get_friend_entity(self):
        """Get the friend's entity (User, Chat, or Channel)."""
        print(f"🔍 Looking up chat: {self.chat_username_or_id}")
        
        try:
            print("📡 Requesting entity from Telegram...")
            entity_identifier = self._parse_entity_identifier(self.chat_username_or_id)
            self.friend_entity = await self.client.get_entity(entity_identifier)
            print("✅ Entity retrieved successfully!")
            
            # Determine entity type for better logging
            if isinstance(self.friend_entity, User):
                entity_type = "user"
                name = f"{self.friend_entity.first_name or ''} {self.friend_entity.last_name or ''}".strip()
                username = getattr(self.friend_entity, 'username', 'No username')
                print(f"👤 Found user: {name}")
                print(f"   Username: @{username}")
                print(f"   ID: {self.friend_entity.id}")
            elif isinstance(self.friend_entity, Chat):
                entity_type = "group chat"
                name = self.friend_entity.title
                print(f"👥 Found group chat: {name}")
                print(f"   ID: {self.friend_entity.id}")
            elif isinstance(self.friend_entity, Channel):
                entity_type = "channel"
                name = self.friend_entity.title
                username = getattr(self.friend_entity, 'username', 'No username')
                print(f"📢 Found channel: {name}")
                print(f"   Username: @{username}")
                print(f"   ID: {self.friend_entity.id}")
            else:
                entity_type = "entity"
                name = str(self.friend_entity)
                print(f"❓ Found unknown entity type: {name}")
            
            print(f"✅ Successfully found {entity_type}: {name}")
            return self.friend_entity
            
        except Exception as e:
            print(f"❌ Error finding chat '{self.chat_username_or_id}': {e}")
            print("💡 Make sure the username or ID is correct and you have access to this chat.")
            print("💡 Try using:")
            print("   - @username (with @ symbol)")
            print("   - Phone number (+1234567890)")
            print("   - Chat ID (numerical)")
            raise
    
    async def get_target_entity(self):
        """Get the target entity where messages will be sent."""
        # If no target chat specified, use the same chat as source
        if not self.target_chat_username_or_id:
            print("📤 No target chat specified, will send to same chat")
            self.target_entity = self.friend_entity
            return self.target_entity
        
        print(f"🔍 Looking up target chat: {self.target_chat_username_or_id}")
        
        try:
            print("📡 Requesting target entity from Telegram...")
            entity_identifier = self._parse_entity_identifier(self.target_chat_username_or_id)
            self.target_entity = await self.client.get_entity(entity_identifier)
            print("✅ Target entity retrieved successfully!")
            
            # Determine entity type for better logging
            if isinstance(self.target_entity, User):
                entity_type = "user"
                name = f"{self.target_entity.first_name or ''} {self.target_entity.last_name or ''}".strip()
                username = getattr(self.target_entity, 'username', 'No username')
                print(f"👤 Target user: {name}")
                print(f"   Username: @{username}")
                print(f"   ID: {self.target_entity.id}")
            elif isinstance(self.target_entity, Chat):
                entity_type = "group chat"
                name = self.target_entity.title
                print(f"👥 Target group chat: {name}")
                print(f"   ID: {self.target_entity.id}")
            elif isinstance(self.target_entity, Channel):
                entity_type = "channel"
                name = self.target_entity.title
                username = getattr(self.target_entity, 'username', 'No username')
                print(f"📢 Target channel: {name}")
                print(f"   Username: @{username}")
                print(f"   ID: {self.target_entity.id}")
            else:
                entity_type = "entity"
                name = str(self.target_entity)
                print(f"❓ Target unknown entity type: {name}")
            
            print(f"✅ Successfully found target {entity_type}: {name}")
            return self.target_entity
            
        except Exception as e:
            print(f"❌ Error finding target chat '{self.target_chat_username_or_id}': {e}")
            print("💡 Make sure the username or ID is correct and you have access to this chat.")
            print("💡 Try using:")
            print("   - @username (with @ symbol)")
            print("   - Phone number (+1234567890)")
            print("   - Chat ID (numerical)")
            print("   - Group/channel username or ID")
            raise
    
    async def should_include_message(self, message) -> bool:
        """Check if message should be included based on date filters."""
        msg_date = message.date
        
        if self.start_date and msg_date < self.start_date:
            return False
        if self.end_date and msg_date >= self.end_date:
            return False
        
        return True
    
    async def send_date_header(self, date_str: str):
        """Send a date header message."""
        if self.dry_run:
            print(f"🧪 [DRY RUN] Would send date header: ===== {date_str} =====")
            return
            
        try:
            # Apply rate limiting
            wait_time = await self.rate_limiter.wait_if_needed(self.target_entity)
            if wait_time > 0:
                print(f"⏳ Rate limiting: waited {wait_time:.2f} seconds")
            
            print(f"📅 Sending date header: ===== {date_str} =====")
            await self.client.send_message(self.target_entity, f"===== {date_str} =====")
            print(f"✅ Date header sent successfully: {date_str}")
        except FloodWaitError as e:
            print(f"⏳ Telegram rate limited. Waiting {e.seconds} seconds...")
            await asyncio.sleep(e.seconds)
            print(f"📅 Retrying date header: ===== {date_str} =====")
            await self.client.send_message(self.target_entity, f"===== {date_str} =====")
            print(f"✅ Date header sent after retry: {date_str}")
        except Exception as e:
            print(f"❌ Error sending date header: {e}")
    
    async def forward_message(self, message):
        """Forward a single message."""
        try:
            # Get sender info for logging
            sender = await message.get_sender()
            if sender:
                sender_name = getattr(sender, 'first_name', '') or getattr(sender, 'title', '') or 'Unknown'
            else:
                sender_name = 'Unknown'
            
            # Get message preview
            msg_preview = message.text[:50] + "..." if message.text and len(message.text) > 50 else (message.text or "[Media/Sticker/etc]")
            
            if self.dry_run:
                print(f"🧪 [DRY RUN] Would forward message from {sender_name} at {message.date}")
                print(f"   Content: {msg_preview}")
                print(f"   Message ID: {message.id}")
                return
            
            # Apply rate limiting
            wait_time = await self.rate_limiter.wait_if_needed(self.target_entity)
            if wait_time > 0:
                print(f"⏳ Rate limiting: waited {wait_time:.2f} seconds")
            
            print(f"📤 Forwarding message from {sender_name} at {message.date}")
            print(f"   Content: {msg_preview}")
            
            await self.client.forward_messages(self.target_entity, message)
            print(f"✅ Message forwarded successfully")
            
        except FloodWaitError as e:
            print(f"⏳ Telegram rate limited. Waiting {e.seconds} seconds...")
            await asyncio.sleep(e.seconds)
            print(f"📤 Retrying message forward...")
            await self.client.forward_messages(self.target_entity, message)
            print(f"✅ Message forwarded after retry")
        except Exception as e:
            print(f"❌ Error forwarding message: {e}")
            print(f"   Message ID: {message.id}, Date: {message.date}")
    
    async def forward_messages(self):
        """Main forwarding function."""
        if not self.friend_entity:
            await self.get_friend_entity()
        
        if not self.target_entity:
            await self.get_target_entity()
        
        print("🚀 Starting message forwarding...")
        print(f"📅 Date range: {self.start_date or 'beginning'} to {self.end_date or 'now'}")
        print(f"📥 Source chat: {self.friend_entity}")
        print(f"📤 Target chat: {self.target_entity}")
        if self.dry_run:
            print("🧪 DRY RUN MODE: Messages will be logged but NOT sent")
        
        # Show rate limiting info
        if self.rate_limiter.enabled:
            chat_type = self.rate_limiter.get_chat_type(self.target_entity)
            print(f"⏱️ Rate limiting enabled for {chat_type} chat")
            stats = self.rate_limiter.get_stats()
            print(f"   Limits: {stats['limits']}")
        else:
            print("⚡ Rate limiting disabled")
        
        print("=" * 60)
        
        last_day = None
        message_count = 0
        total_checked = 0
        
        try:
            print("🔍 Starting to iterate through messages (oldest first)...")
            
            # Convert timezone-aware dates to naive for Telegram API
            start_date_naive = self.start_date.replace(tzinfo=None) if self.start_date else None
            end_date_naive = self.end_date.replace(tzinfo=None) if self.end_date else None
            
            print(f"📅 Looking for messages between {start_date_naive} and {end_date_naive}")
            
            # Iterate through messages from oldest to newest (reverse=True) to maintain chronological order
            # Use offset_date to start closer to our target date range
            async for message in self.client.iter_messages(
                self.friend_entity, 
                reverse=True,
                offset_date=start_date_naive,
                min_id=0,
                max_id=0
            ):
                total_checked += 1
                
                # Progress indicator for checking messages
                if total_checked % 50 == 0:
                    print(f"📊 Progress: Checked {total_checked} messages, found {message_count} matching...")
                
                # Debug: Show every 10th message being checked
                if total_checked % 10 == 0:
                    print(f"🔍 Checking message #{total_checked}: {message.date} (ID: {message.id})")
                
                # Apply date filters
                if not await self.should_include_message(message):
                    # If we have a start_date and this message is before it, we can stop
                    # (since we're going from oldest to newest)
                    if self.start_date and message.date < self.start_date:
                        print(f"🛑 Reached start date limit. Stopping at message from {message.date}")
                        break
                    
                    # If we have an end_date and this message is after it, we can also stop
                    # (this handles cases where we're going backwards in time)
                    if self.end_date and message.date > self.end_date:
                        print(f"🛑 Reached end date limit. Stopping at message from {message.date}")
                        break
                    
                    # Skip messages outside our date range (but don't print debug for every one)
                    if total_checked % 100 != 0:  # Only print debug every 100th skipped message
                        continue
                    print(f"📋 Skipping message from {message.date} (outside date range)")
                    continue
                
                message_count += 1
                msg_day = message.date.strftime("%Y-%m-%d")
                
                print(f"🎯 Found matching message #{message_count} from {message.date}")
                print(f"📅 Message day: {msg_day}, Last day: {last_day}")
                
                # Send date header if day changed
                if msg_day != last_day:
                    print(f"📅 Day changed from {last_day} to {msg_day}")
                    await self.send_date_header(msg_day)
                    last_day = msg_day
                else:
                    print(f"📅 Same day as previous message: {msg_day}")
                
                # Forward the message
                await self.forward_message(message)
                
                # Progress indicator with estimated completion time
                if message_count % 3 == 0:
                    print(f"📈 Processed {message_count} messages so far...")
                    
                    # Show estimated completion time if rate limiting is enabled
                    if self.rate_limiter.enabled and message_count > 0:
                        # Estimate remaining messages (rough approximation)
                        remaining_estimate = max(0, total_checked - message_count)
                        if remaining_estimate > 0:
                            estimated_time = self.rate_limiter.estimate_completion_time(remaining_estimate, self.target_entity)
                            if estimated_time > 0:
                                minutes = int(estimated_time // 60)
                                seconds = int(estimated_time % 60)
                                print(f"⏱️ Estimated completion time: {minutes}m {seconds}s (rate limited)")
                    
                    print("-" * 40)
        
        except KeyboardInterrupt:
            print("\n⏹️ Forwarding interrupted by user.")
        except Exception as e:
            print(f"❌ Error during forwarding: {e}")
            import traceback
            traceback.print_exc()
            raise
        finally:
            print("=" * 60)
            print(f"🏁 Forwarding completed!")
            print(f"📊 Total messages checked: {total_checked}")
            print(f"✅ Messages processed: {message_count}")
            print(f"📅 Date range: {self.start_date or 'beginning'} to {self.end_date or 'now'}")
            
            # Show rate limiting statistics
            if self.rate_limiter.enabled:
                stats = self.rate_limiter.get_stats()
                print(f"⏱️ Rate limiting stats:")
                print(f"   Total waits: {stats['total_waits']}")
                print(f"   Total wait time: {stats['total_wait_time']:.2f} seconds")
                if stats['total_waits'] > 0:
                    print(f"   Average wait time: {stats['average_wait_time']:.2f} seconds")
                print(f"   Active chat buckets: {stats['active_chat_buckets']}")
    
    async def run(self):
        """Run the complete forwarding process."""
        try:
            await self.authenticate()
            await self.forward_messages()
        except Exception as e:
            print(f"Forwarding failed: {e}")
            sys.exit(1)
        finally:
            await self.client.disconnect()


async def main():
    """Main entry point."""
    print("Telegram Chat Forwarder Tool")
    print("=" * 40)
    
    try:
        forwarder = TelegramForwarder()
        await forwarder.run()
    except ValueError as e:
        print(f"Configuration error: {e}")
        print("\nPlease:")
        print("1. Copy config.env.example to .env")
        print("2. Fill in your Telegram API credentials")
        print("3. Set the chat username or ID to forward from")
        sys.exit(1)
    except Exception as e:
        print(f"Unexpected error: {e}")
        sys.exit(1)


def cli():
    """CLI entry point for the package."""
    asyncio.run(main())


if __name__ == "__main__":
    cli()
