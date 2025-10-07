# Telegram Chat Forwarder Tool

A Python tool to help forward Telegram chat messages from your chat history to a target recipient with proper date formatting.

## Features

- 🔄 **Message Forwarding**: Forward all messages from your chat history to a target recipient
- 📅 **Date Headers**: Automatically adds date separators when the day changes
- 🎯 **Date Filtering**: Optional start/end date filters to forward specific time periods
- 📱 **Media Support**: Forwards all associated media (photos, videos, documents, etc.)
- 🛡️ **Smart Rate Limiting**: Configurable rate limiting with token bucket algorithm
- 🔐 **Secure**: Uses Telegram's official API with proper authentication

## Prerequisites

1. **Python 3.7+** installed on your system
2. **Telegram API credentials** from [my.telegram.org](https://my.telegram.org):
   - API ID
   - API Hash
   - Your phone number

## Installation

### Option 1: Using uv (Recommended - Fastest)

1. **Install uv** (if not already installed):
   ```bash
   curl -LsSf https://astral.sh/uv/install.sh | sh
   ```

2. **Clone or download this project**
3. **Install in virtual environment**:
   ```bash
   uv sync
   ```

4. **Activate the virtual environment**:
   ```bash
   source .venv/bin/activate  # On Windows: .venv\Scripts\activate
   ```

### Option 2: Using pip with virtual environment

1. **Clone or download this project**
2. **Create and activate virtual environment**:
   ```bash
   python -m venv .venv
   source .venv/bin/activate  # On Windows: .venv\Scripts\activate
   ```

3. **Install in development mode**:
   ```bash
   pip install -e .
   ```

### Option 3: Using pip-tools

1. **Install pip-tools**:
   ```bash
   pip install pip-tools
   ```

2. **Install dependencies**:
   ```bash
   pip-sync
   ```

## Configuration

1. **Copy the example configuration**:
   ```bash
   cp config.env.example .env
   ```

2. **Edit `.env` file** with your credentials:
   ```env
   # Telegram API credentials from https://my.telegram.org
   API_ID=123456
   API_HASH=your_api_hash_here
   PHONE=+1234567890
   
   # Chat to forward FROM (username or ID)
   CHAT_USERNAME_OR_ID=yourfriendusername
   
   # Chat to send TO (username, ID, or group/channel - leave empty to send to same chat)
   TARGET_CHAT_USERNAME_OR_ID=
   
# Optional: Date range filters (leave empty for all messages)
# Format: YYYY-MM-DD HH:MM:SS
START_DATE=
END_DATE=

# Optional: Dry run mode (set to true to only log messages without sending them)
DRY_RUN=false

# Rate Limiting Configuration
RATE_LIMITING_ENABLED=true
GLOBAL_MESSAGES_PER_SECOND=30
GROUP_MESSAGES_PER_MINUTE=20
INDIVIDUAL_MESSAGES_PER_SECOND=1
RATE_LIMIT_BUFFER=0.1
   ```

### Getting Telegram API Credentials

1. Go to [my.telegram.org](https://my.telegram.org)
2. Log in with your phone number
3. Go to "API development tools"
4. Create a new application
5. Copy the `api_id` and `api_hash`

### Finding Chat Username/ID

- **Username**: Use `@username` (e.g., `@john_doe`)
- **Phone number**: Use `+1234567890` (if the user has privacy settings allowing this)
- **Chat ID**: Use the numerical ID (you can find this in Telegram Desktop's developer mode)
- **Group/Channel**: Use `@groupname` or the group/channel ID

### Sending to Different Chats

You can send forwarded messages to a different chat to keep your original chat clean:

```env
# Source chat (where messages are forwarded from)
CHAT_USERNAME_OR_ID=@yourfriend

# Target chat (where messages will be sent)
TARGET_CHAT_USERNAME_OR_ID=@myforwardgroup
```

**Examples:**
- Send to a group: `TARGET_CHAT_USERNAME_OR_ID=@myforwardgroup`
- Send to another user: `TARGET_CHAT_USERNAME_OR_ID=@anotherfriend`
- Send to a channel: `TARGET_CHAT_USERNAME_OR_ID=@mychannel`
- Send to same chat: `TARGET_CHAT_USERNAME_OR_ID=` (leave empty)

### Rate Limiting Configuration

The tool includes intelligent rate limiting to respect Telegram's API limits and prevent overwhelming users:

**Rate Limits (with 10% safety buffer):**
- **Individual chats**: 0.9 messages/second (prevents overwhelming users)
- **Groups/Supergroups**: 18 messages/minute (respects group limits)
- **Broadcast channels**: 27 messages/second (uses global limit)
- **Global limit**: 27 messages/second (prevents API abuse)

**Configuration Options:**
```env
# Enable/disable rate limiting
RATE_LIMITING_ENABLED=true

# Telegram's base limits (tool applies 10% buffer automatically)
GLOBAL_MESSAGES_PER_SECOND=30
GROUP_MESSAGES_PER_MINUTE=20
INDIVIDUAL_MESSAGES_PER_SECOND=1

# Safety buffer (0.1 = 10% buffer)
RATE_LIMIT_BUFFER=0.1
```

**Features:**
- ✅ **Automatic chat type detection** (User/Group/Channel)
- ✅ **Token bucket algorithm** for smooth rate limiting
- ✅ **Per-chat tracking** for multiple conversations
- ✅ **Estimated completion time** with rate limiting
- ✅ **Statistics tracking** (total waits, wait time)
- ✅ **Configurable limits** for different use cases

## Usage

### Basic Usage

**If installed with uv or pip**:
```bash
telegram-forwarder
```

**Or run directly**:
```bash
python -m telegram_forwarder.main
```

### With Date Filters

Edit your `.env` file to specify date ranges:

```env
# Forward messages from September 20, 2025 14:30 to September 27, 2025 09:00
START_DATE=2025-09-20 14:30:00
END_DATE=2025-09-27 09:00:00

# Or just a date (time defaults to 00:00:00)
START_DATE=2025-09-20
END_DATE=2025-09-27
```

### With Dry Run Mode

Test the forwarding without actually sending messages:

```env
# Enable dry run mode to see what would be forwarded
DRY_RUN=true
```

In dry run mode, the tool will:
- ✅ **Connect to Telegram** and authenticate
- ✅ **Find matching messages** in your date range
- ✅ **Log all messages** that would be forwarded
- ❌ **NOT send any messages** to the target
- 🧪 **Show preview** of what would be sent

## How It Works

1. **Authentication**: The tool connects to Telegram using your API credentials
2. **Chat Lookup**: Finds the specified source and target chats
3. **Rate Limiting Setup**: Initializes rate limiter based on chat type and configuration
4. **Message Iteration**: Goes through all messages in chronological order
5. **Rate Limiting**: Applies intelligent delays to respect Telegram's limits
6. **Date Headers**: Adds `===== YYYY-MM-DD =====` when the day changes
7. **Message Forwarding**: Forwards each message with all associated media

### Example Output

The tool will send messages like this to your target chat:

```
===== 2025-09-25 =====
Forwarded from You: Hey, how are you?
Forwarded from Friend: I'm good, thanks!

===== 2025-09-26 =====
Forwarded from You: Ready for the meeting?
Forwarded from Friend: Yes, see you at 3 PM
```

**Note**: If you specify a different target chat, the messages will be sent there instead of the original chat, keeping your original conversation clean.

## Important Notes

### ⚠️ Privacy and Legal Considerations

- **Only forward chats you have permission to forward**
- **Respect privacy**: Don't use this tool to access others' private conversations
- **Legal compliance**: Ensure you comply with local laws regarding data forwarding

### 🔒 Security

- **Keep your `.env` file secure** and never share it
- **The session file** (`session.session`) contains authentication data - keep it secure
- **API credentials** should be treated as sensitive information

### 📱 Telegram Limitations

- **Rate limits**: Telegram has rate limits. The tool handles these automatically
- **Message limits**: Very large chats may take a long time to process
- **Media size**: Large media files may take time to forward

## Testing

### Running Tests

The project includes comprehensive unit tests that use mocking to avoid sending real messages:

```bash
# Install dev dependencies
uv sync --extra dev

# Run tests
python -m pytest tests/ -v
```

**Important**: The tests use mocked Telegram clients and will NOT send real messages. However, when running the actual application, make sure to:

1. **Use dry run mode first**: Set `DRY_RUN=true` in your `.env` file to test without sending messages
2. **Test with a small date range**: Use specific `START_DATE` and `END_DATE` to limit the scope
3. **Use a test chat**: Consider using a test group or chat for initial testing

## Development

### Code Quality

This project uses **Ruff** for linting and formatting to maintain high code quality:

```bash
# Install dev dependencies (includes ruff)
uv sync --extra dev

# Check for linting issues
ruff check .

# Fix auto-fixable linting issues
ruff check . --fix

# Format code
ruff format .

# Run both check and format
ruff check . --fix && ruff format .
```

### Linting Configuration

The project is configured with:
- **Line length**: 120 characters
- **Python version**: 3.11+
- **Rules**: pycodestyle, pyflakes, isort, flake8-bugbear, pyupgrade
- **Import organization**: Automatic import sorting with first-party package recognition

### Pre-commit Setup (Optional)

You can set up pre-commit hooks to automatically run linting:

```bash
# Install pre-commit
pip install pre-commit

# Create .pre-commit-config.yaml
cat > .pre-commit-config.yaml << EOF
repos:
  - repo: https://github.com/astral-sh/ruff-pre-commit
    rev: v0.13.2
    hooks:
      - id: ruff
        args: [--fix]
      - id: ruff-format
EOF

# Install the git hook scripts
pre-commit install
```

## Troubleshooting

### Common Issues

1. **"Missing required configuration"**
   - Check that your `.env` file exists and has all required fields
   - Ensure API_ID is a number (no quotes)

2. **"Error finding chat"**
   - Verify the username/ID is correct
   - Make sure you have access to the chat
   - Try using the phone number instead of username

3. **"SessionPasswordNeededError"**
   - Enter your 2FA password when prompted
   - This is normal for accounts with two-factor authentication enabled

4. **Rate limiting**
   - The tool handles this automatically with intelligent rate limiting
   - Individual chats: ~1 message/second (prevents overwhelming users)
   - Groups: ~18 messages/minute (respects group limits)
   - Very large chats may take several hours due to rate limits
   - Use `RATE_LIMITING_ENABLED=false` to disable (not recommended)

### Getting Help

If you encounter issues:

1. Check that all dependencies are installed:
   - With uv: `uv sync`
   - With pip: `pip install -e .`
2. Verify your API credentials are correct
3. Ensure you have internet connectivity
4. Check that the target chat exists and you have access

## File Structure

```
telegram-forwarder/
├── pyproject.toml         # Python project configuration
├── uv.lock               # Dependency lock file
├── README.md             # This file
├── .gitignore            # Git ignore file
├── telegram_forwarder/   # Main package
│   ├── __init__.py       # Package initialization
│   └── main.py           # Main script
├── tests/                # Test directory
│   └── test_main.py      # Unit tests
├── config.env.example    # Configuration template
├── .env                  # Your configuration (create this)
└── session.session       # Telegram session (created after first run)
```

## License

This tool is provided as-is for educational and forwarding purposes. Use responsibly and in compliance with applicable laws and Telegram's Terms of Service.
