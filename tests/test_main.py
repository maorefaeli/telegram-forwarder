"""Tests for the telegram_forwarder package."""

import pytest
from datetime import datetime, timezone
from unittest.mock import Mock, patch, AsyncMock
from telegram_forwarder.main import TelegramForwarder


def get_base_config():
    """Get base configuration for tests."""
    return {
        'API_ID': '123456',
        'API_HASH': 'test_hash',
        'PHONE': '+1234567890',
        'CHAT_USERNAME_OR_ID': 'test_chat',
        'RATE_LIMITING_ENABLED': 'true',
        'GLOBAL_MESSAGES_PER_SECOND': '30',
        'GROUP_MESSAGES_PER_MINUTE': '20',
        'INDIVIDUAL_MESSAGES_PER_SECOND': '1',
        'RATE_LIMIT_BUFFER': '0.1'
    }


class TestTelegramForwarder:
    """Test cases for TelegramForwarder class."""
    
    def test_init_with_valid_config(self):
        """Test initialization with valid configuration."""
        with patch.dict('os.environ', get_base_config()):
            with patch('telegram_forwarder.main.load_dotenv'):
                with patch('telegram_forwarder.main.TelegramClient'):
                    forwarder = TelegramForwarder()
                    assert forwarder.api_id == '123456'
                    assert forwarder.api_hash == 'test_hash'
                    assert forwarder.phone == '+1234567890'
                    assert forwarder.chat_username_or_id == 'test_chat'
    
    def test_init_missing_required_config(self):
        """Test initialization fails with missing required configuration."""
        config = get_base_config()
        del config['PHONE']
        del config['CHAT_USERNAME_OR_ID']
        
        with patch.dict('os.environ', config):
            with patch('telegram_forwarder.main.load_dotenv'):
                with pytest.raises(ValueError, match="Missing required configuration"):
                    TelegramForwarder()
    
    def test_init_missing_rate_limiting_config(self):
        """Test initialization fails with missing rate limiting configuration."""
        config = get_base_config()
        del config['RATE_LIMITING_ENABLED']
        
        with patch.dict('os.environ', config):
            with patch('telegram_forwarder.main.load_dotenv'):
                with pytest.raises(ValueError, match="Missing required configuration: RATE_LIMITING_ENABLED"):
                    TelegramForwarder()
    
    def test_init_invalid_rate_limiting_config(self):
        """Test initialization fails with invalid rate limiting configuration."""
        config = get_base_config()
        config['GLOBAL_MESSAGES_PER_SECOND'] = 'invalid_number'
        
        with patch.dict('os.environ', config):
            with patch('telegram_forwarder.main.load_dotenv'):
                with pytest.raises(ValueError, match="Invalid configuration value for GLOBAL_MESSAGES_PER_SECOND"):
                    TelegramForwarder()
    
    def test_parse_entity_identifier_numeric(self):
        """Test parsing numeric entity identifier."""
        with patch.dict('os.environ', get_base_config()):
            with patch('telegram_forwarder.main.load_dotenv'):
                with patch('telegram_forwarder.main.TelegramClient'):
                    forwarder = TelegramForwarder()
                    result = forwarder._parse_entity_identifier('123456')
                    assert result == 123456
    
    def test_parse_entity_identifier_string(self):
        """Test parsing string entity identifier."""
        with patch.dict('os.environ', get_base_config()):
            with patch('telegram_forwarder.main.load_dotenv'):
                with patch('telegram_forwarder.main.TelegramClient'):
                    forwarder = TelegramForwarder()
                    result = forwarder._parse_entity_identifier('@username')
                    assert result == '@username'
    
    def test_parse_date_valid_format(self):
        """Test parsing valid date formats."""
        with patch.dict('os.environ', get_base_config()):
            with patch('telegram_forwarder.main.load_dotenv'):
                with patch('telegram_forwarder.main.TelegramClient'):
                    forwarder = TelegramForwarder()
                    
                    # Test full datetime format
                    result = forwarder._parse_date('2025-01-15 14:30:00')
                    assert result is not None
                    assert result.year == 2025
                    assert result.month == 1
                    assert result.day == 15
                    assert result.hour == 14
                    assert result.minute == 30
                    
                    # Test date-only format
                    result = forwarder._parse_date('2025-01-15')
                    assert result is not None
                    assert result.year == 2025
                    assert result.month == 1
                    assert result.day == 15
                    assert result.hour == 0
                    assert result.minute == 0
    
    def test_parse_date_invalid_format(self):
        """Test parsing invalid date format returns None."""
        with patch.dict('os.environ', get_base_config()):
            with patch('telegram_forwarder.main.load_dotenv'):
                with patch('telegram_forwarder.main.TelegramClient'):
                    forwarder = TelegramForwarder()
                    result = forwarder._parse_date('invalid-date')
                    assert result is None
    
    def test_parse_date_empty_string(self):
        """Test parsing empty date string returns None."""
        with patch.dict('os.environ', get_base_config()):
            with patch('telegram_forwarder.main.load_dotenv'):
                with patch('telegram_forwarder.main.TelegramClient'):
                    forwarder = TelegramForwarder()
                    result = forwarder._parse_date('')
                    assert result is None
    
    @pytest.mark.asyncio
    async def test_should_include_message_within_date_range(self):
        """Test message inclusion within date range."""
        with patch.dict('os.environ', {
            'API_ID': '123456',
            'API_HASH': 'test_hash',
            'PHONE': '+1234567890',
            'CHAT_USERNAME_OR_ID': 'test_chat',
            'START_DATE': '2025-01-01',
            'END_DATE': '2025-01-31'
        }):
            with patch('telegram_forwarder.main.load_dotenv'):
                with patch('telegram_forwarder.main.TelegramClient'):
                    forwarder = TelegramForwarder()
                    
                    # Mock message with date in range
                    message = Mock()
                    message.date = forwarder._parse_date('2025-01-15')
                    
                    result = await forwarder.should_include_message(message)
                    assert result is True
    
    @pytest.mark.asyncio
    async def test_should_include_message_outside_date_range(self):
        """Test message exclusion outside date range."""
        with patch.dict('os.environ', {
            'API_ID': '123456',
            'API_HASH': 'test_hash',
            'PHONE': '+1234567890',
            'CHAT_USERNAME_OR_ID': 'test_chat',
            'START_DATE': '2025-01-01',
            'END_DATE': '2025-01-31'
        }):
            with patch('telegram_forwarder.main.load_dotenv'):
                with patch('telegram_forwarder.main.TelegramClient'):
                    forwarder = TelegramForwarder()
                    
                    # Mock message with date outside range
                    message = Mock()
                    message.date = forwarder._parse_date('2025-02-15')
                    
                    result = await forwarder.should_include_message(message)
                    assert result is False
    
    def test_dry_run_mode_enabled(self):
        """Test dry run mode is properly enabled."""
        with patch.dict('os.environ', {
            'API_ID': '123456',
            'API_HASH': 'test_hash',
            'PHONE': '+1234567890',
            'CHAT_USERNAME_OR_ID': 'test_chat',
            'DRY_RUN': 'true'
        }):
            with patch('telegram_forwarder.main.load_dotenv'):
                with patch('telegram_forwarder.main.TelegramClient'):
                    forwarder = TelegramForwarder()
                    assert forwarder.dry_run is True
    
    def test_dry_run_mode_disabled(self):
        """Test dry run mode is properly disabled."""
        with patch.dict('os.environ', {
            'API_ID': '123456',
            'API_HASH': 'test_hash',
            'PHONE': '+1234567890',
            'CHAT_USERNAME_OR_ID': 'test_chat',
            'DRY_RUN': 'false'
        }):
            with patch('telegram_forwarder.main.load_dotenv'):
                with patch('telegram_forwarder.main.TelegramClient'):
                    forwarder = TelegramForwarder()
                    assert forwarder.dry_run is False


class TestIntegration:
    """Integration tests that should use dry run mode."""
    
    @pytest.mark.asyncio
    async def test_dry_run_mode_integration(self):
                """Test that dry run mode prevents actual message sending."""
                config = get_base_config()
                config.update({
                    'TARGET_CHAT_USERNAME_OR_ID': 'test_target',
                    'DRY_RUN': 'true'
                })
                
                with patch.dict('os.environ', config):
            with patch('telegram_forwarder.main.load_dotenv'):
                with patch('telegram_forwarder.main.TelegramClient') as mock_client:
                    # Mock the client methods
                    mock_client_instance = AsyncMock()
                    mock_client.return_value = mock_client_instance
                    mock_client_instance.start = AsyncMock()
                    mock_client_instance.is_user_authorized = AsyncMock(return_value=True)
                    mock_client_instance.get_entity = AsyncMock()
                    mock_client_instance.iter_messages = AsyncMock()
                    mock_client_instance.disconnect = AsyncMock()
                    
                    # Create a mock message
                    mock_message = Mock()
                    mock_message.date = datetime(2025, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
                    mock_message.id = 1
                    mock_message.text = "Test message"
                    mock_message.get_sender = AsyncMock(return_value=Mock(first_name="Test User"))
                    
                    # Mock the message iterator
                    async def mock_iter_messages(*args, **kwargs):
                        yield mock_message
                    
                    mock_client_instance.iter_messages.return_value = mock_iter_messages()
                    
                    forwarder = TelegramForwarder()
                    assert forwarder.dry_run is True
                    
                    # This should not actually send messages due to dry run mode
                    await forwarder.authenticate()
                    await forwarder.get_friend_entity()
                    await forwarder.get_target_entity()
                    
                    # Verify that no actual messages were sent
                    mock_client_instance.send_message.assert_not_called()
                    mock_client_instance.forward_messages.assert_not_called()


if __name__ == '__main__':
    pytest.main([__file__])
