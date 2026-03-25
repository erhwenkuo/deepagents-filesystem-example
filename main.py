"""
Deep Agents Virtual Filesystem Example

Demonstrates using 3 different storage backends with a Deep Agent:

1. SQL Database (SQLiteBackend) - For persistent memories at /memories/
2. S3-compatible Storage (S3Backend) - For documentation at /docs/
3. Local Filesystem (FilesystemBackend) - For workspace files at /workspace/

Before running, seed the data with: python seed.py
"""

import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from langchain_core.language_models import BaseChatModel
from langgraph.checkpoint.memory import MemorySaver

from deepagents import create_deep_agent
from deepagents.backends import CompositeBackend, FilesystemBackend, StateBackend

from backends.s3_backend import S3Backend
from backends.sqlite_backend import SQLiteBackend

load_dotenv()

# --- Configuration ---

S3_BUCKET = os.environ.get("AWS_S3_BUCKET")
S3_ENDPOINT = os.environ.get("AWS_S3_ENDPOINT")
S3_ACCESS_KEY = os.environ.get("AWS_ACCESS_KEY_ID")
S3_SECRET_KEY = os.environ.get("AWS_SECRET_ACCESS_KEY")
S3_REGION = os.environ.get("AWS_DEFAULT_REGION", "us-west-2")
S3_FORCE_PATH_STYLE = os.environ.get("AWS_S3_FORCE_PATH_STYLE", "").lower() in ("true", "1", "yes")

if not all([S3_ACCESS_KEY, S3_SECRET_KEY, S3_BUCKET]):
    print("Error: AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, and AWS_S3_BUCKET are required")
    sys.exit(1)


def create_model() -> BaseChatModel:
    """Create a chat model based on environment configuration.

    Supports two modes via the MODEL env var:

    1. Anthropic (default): MODEL=anthropic:claude-sonnet-4-6
       Requires: ANTHROPIC_API_KEY

    2. OpenAI / OpenAI-compatible: MODEL=openai:gpt-4o
       Requires: OPENAI_API_KEY
       Optional: OPENAI_BASE_URL (for compatible endpoints like Ollama, vLLM, LiteLLM)

    The MODEL env var uses the "provider:model-name" format supported by
    langchain's init_chat_model(). If no provider prefix is given, defaults
    to Anthropic.
    """
    model_spec = os.environ.get("MODEL", "anthropic:claude-sonnet-4-6")

    # Determine provider from spec
    if ":" in model_spec:
        provider, model_name = model_spec.split(":", 1)
    else:
        provider, model_name = "anthropic", model_spec

    if provider == "openai":
        from langchain_openai import ChatOpenAI

        base_url = os.environ.get("OPENAI_BASE_URL")
        api_key = os.environ.get("OPENAI_API_KEY")
        if not api_key:
            print("Error: OPENAI_API_KEY is required when using OpenAI provider")
            sys.exit(1)

        kwargs = {"model": model_name, "temperature": 0, "api_key": api_key}
        if base_url:
            kwargs["base_url"] = base_url
        return ChatOpenAI(**kwargs)

    elif provider == "anthropic":
        from langchain_anthropic import ChatAnthropic

        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            print("Error: ANTHROPIC_API_KEY is required when using Anthropic provider")
            sys.exit(1)
        return ChatAnthropic(model_name=model_name, temperature=0)

    else:
        # Fallback: use init_chat_model for other providers (google, etc.)
        from langchain.chat_models import init_chat_model

        return init_chat_model(model_spec)

# --- System prompt ---

SYSTEM_PROMPT = """You are a helpful AI sales assistant with access to a virtual filesystem.

## Available Data Sources

### /docs/ (S3 Storage - Company Documentation)
Contains company information, product details, pricing, and compliance docs.
Organized by company: /docs/acme-corp/, /docs/nexus-health/, /docs/greenleaf-analytics/, /docs/edutech-pro/

### /memories/ (SQLite Database - Customer Data)
Contains customer profiles and conversation history:
- /memories/users/{name}.json - User profile from users table
- /memories/history/{name}.md - Conversation history from conversations table

### /workspace/ (Local Filesystem - Output)
Use this to write generated proposals, reports, and other output files.

## Your Task
When asked to generate a proposal or report:
1. First explore what's available: ls the directories to see companies and users
2. Read the relevant customer profile and conversation history
3. Read the matching company documentation
4. Create a personalized proposal based on all this context
5. Write the output to /workspace/

Always personalize content based on the customer's profile, history, and specific needs."""


def create_composite_backend_factory():
    """Create a BackendFactory that builds a CompositeBackend.

    Returns a callable that accepts ToolRuntime and returns a CompositeBackend
    routing to different storage backends by path prefix.

    Path routing:
    - /workspace/ -> FilesystemBackend (local disk, for output files)
    - /memories/  -> SQLiteBackend (database, for user data & history)
    - /docs/      -> S3Backend (object storage, for company documentation)
    - default     -> StateBackend (ephemeral, for scratch space)
    """
    workspace_backend = FilesystemBackend(
        root_dir="./workspace",
        virtual_mode=True,
    )

    sqlite_backend = SQLiteBackend(
        db_path="./data/memories.db",
    )

    s3_backend = S3Backend(
        bucket=S3_BUCKET,
        prefix="docs",
        region=S3_REGION,
        endpoint_url=S3_ENDPOINT,
        access_key_id=S3_ACCESS_KEY,
        secret_access_key=S3_SECRET_KEY,
        force_path_style=S3_FORCE_PATH_STYLE,
    )

    def factory(runtime):
        return CompositeBackend(
            default=StateBackend(runtime),
            routes={
                "/workspace/": workspace_backend,
                "/memories/": sqlite_backend,
                "/docs/": s3_backend,
            },
        )

    return factory


def main():
    """Run the Deep Agent virtual filesystem demo."""
    # Ensure workspace directory exists
    Path("./workspace").mkdir(parents=True, exist_ok=True)

    # Create the model
    model = create_model()
    model_spec = os.environ.get("MODEL", "anthropic:claude-sonnet-4-6")

    # Create checkpointer for conversation persistence
    checkpointer = MemorySaver()

    # Create the deep agent with composite backend
    agent = create_deep_agent(
        model=model,
        backend=create_composite_backend_factory(),
        checkpointer=checkpointer,
        system_prompt=SYSTEM_PROMPT,
    )

    thread_id = f"demo-thread-{os.getpid()}"

    print("=" * 60)
    print("Deep Agent Virtual Filesystem Demo")
    print("=" * 60)
    print()
    print(f"Model: {model_spec}")
    print()
    print("Data sources:")
    print("  /docs/      -> S3 (company documentation)")
    print("  /memories/  -> SQLite (customer data)")
    print("  /workspace/ -> Filesystem (output)")
    print()
    print("=" * 60)
    print()

    # The prompt asks the agent to explore and generate a proposal
    prompt = """Generate a personalized sales proposal for Sarah Chen.

Steps:
1. First, list what's available in /docs/ and /memories/ to understand the data
2. Read Sarah Chen's profile from /memories/users/
3. Read her conversation history from /memories/history/
4. Based on her profile, find the matching company documentation in /docs/
5. Create a compelling, personalized proposal that:
   - Addresses her by name and role
   - References her team size and specific interests
   - Acknowledges her previous conversations and concerns
   - Recommends appropriate products and pricing
   - Addresses any objections from the history
6. Write the proposal to /workspace/sarah-chen-proposal.md

Make it professional and persuasive!"""

    print("User Request:\n")
    print(prompt)
    print()
    print("-" * 60)
    print()
    print("Agent working...\n")

    try:
        result = agent.invoke(
            {"messages": [{"role": "user", "content": prompt}]},
            config={"configurable": {"thread_id": thread_id}},
        )

        # Get the last message (agent's response)
        last_message = result["messages"][-1]
        if last_message:
            print("\nAgent Response:\n")
            content = last_message.content
            if isinstance(content, list):
                for block in content:
                    if isinstance(block, dict) and block.get("type") == "text":
                        print(block["text"])
                    elif isinstance(block, str):
                        print(block)
            else:
                print(content)

        # Read and display the generated proposal
        proposal_path = Path("./workspace/sarah-chen-proposal.md")
        if proposal_path.exists():
            print()
            print("=" * 60)
            print("GENERATED PROPOSAL:")
            print("=" * 60)
            print()
            print(proposal_path.read_text(encoding="utf-8"))

    except Exception as e:
        print(f"Error running agent: {e}")
        raise


if __name__ == "__main__":
    main()
