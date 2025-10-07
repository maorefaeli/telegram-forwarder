#!/usr/bin/env python3
"""
Telegram Chat Forwarder Tool

This script provides the main entry point for the Telegram Chat Forwarder Tool.
"""

import asyncio
import sys

from .forwarder import TelegramForwarder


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
