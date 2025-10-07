"""Tests for the telegram_forwarder.main module."""

from unittest.mock import AsyncMock, patch

import pytest

from telegram_forwarder.main import cli, main


class TestMain:
    """Test cases for main entry point functions."""

    @pytest.mark.asyncio
    async def test_main_success(self):
        """Test main function with successful execution."""
        with patch("telegram_forwarder.main.TelegramForwarder") as mock_forwarder_class:
            mock_forwarder = AsyncMock()
            mock_forwarder_class.return_value = mock_forwarder
            mock_forwarder.run = AsyncMock()

            await main()

            mock_forwarder_class.assert_called_once()
            mock_forwarder.run.assert_called_once()

    @pytest.mark.asyncio
    async def test_main_configuration_error(self):
        """Test main function with configuration error."""
        with patch("telegram_forwarder.main.TelegramForwarder") as mock_forwarder_class:
            mock_forwarder_class.side_effect = ValueError("Missing required configuration")

            with patch("telegram_forwarder.main.sys.exit") as mock_exit:
                await main()
                mock_exit.assert_called_once_with(1)

    @pytest.mark.asyncio
    async def test_main_unexpected_error(self):
        """Test main function with unexpected error."""
        with patch("telegram_forwarder.main.TelegramForwarder") as mock_forwarder_class:
            mock_forwarder_class.side_effect = Exception("Unexpected error")

            with patch("telegram_forwarder.main.sys.exit") as mock_exit:
                await main()
                mock_exit.assert_called_once_with(1)

    def test_cli_function(self):
        """Test CLI entry point function."""
        with patch("telegram_forwarder.main.asyncio.run") as mock_asyncio_run:
            cli()
            mock_asyncio_run.assert_called_once()
            # Verify that asyncio.run was called with a coroutine (result of main())
            call_args = mock_asyncio_run.call_args[0]
            # The argument should be a coroutine object
            assert hasattr(call_args[0], '__await__')


if __name__ == "__main__":
    pytest.main([__file__])
