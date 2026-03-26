"""Interactive terminal CLI for the Deep Agent.

Usage:
    python agent_cli.py

Provides a REPL interface with streaming output, tool call visualization,
and todo list progress display.
"""

import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from langchain_core.messages import AIMessage, AIMessageChunk, ToolMessage
from langgraph.checkpoint.memory import MemorySaver
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from deepagents import create_deep_agent
from main import SYSTEM_PROMPT, create_composite_backend_factory, create_model

# ---------------------------------------------------------------------------
# Display helpers
# ---------------------------------------------------------------------------

STATUS_ICONS = {
    "completed": ("[green]✓[/green]", "green"),
    "in_progress": ("[yellow]●[/yellow]", "yellow"),
    "pending": ("[dim]○[/dim]", "dim"),
}


def render_banner(console: Console, model_spec: str) -> None:
    """Print a styled startup banner."""
    table = Table(show_header=False, box=None, padding=(0, 2))
    table.add_column(style="cyan bold")
    table.add_column()
    table.add_row("/docs/", "S3 (company documentation)")
    table.add_row("/memories/", "SQLite (customer data)")
    table.add_row("/workspace/", "Filesystem (output)")

    banner = Text.assemble(
        ("Deep Agent CLI\n", "bold cyan"),
        ("Model: ", "dim"),
        (model_spec, "bold"),
        "\n\n",
        ("Data sources:\n", "dim"),
    )

    console.print()
    console.print(Panel.fit(banner, border_style="cyan"))
    console.print(table)
    console.print()
    console.print("[dim]Commands: /exit  /quit  /clear  |  Ctrl+C to interrupt[/dim]")
    console.print()


def format_tool_args(args: dict, max_len: int = 50) -> str:
    """Format tool call arguments for compact display."""
    parts = []
    for k, v in args.items():
        s = json.dumps(v, ensure_ascii=False) if not isinstance(v, str) else v
        if len(s) > max_len:
            s = s[: max_len - 3] + "..."
        parts.append(f'{k}="{s}"' if isinstance(v, str) else f"{k}={s}")
    return ", ".join(parts)


def render_tool_call(console: Console, name: str, args: dict) -> None:
    """Print a completed tool call line."""
    args_str = format_tool_args(args)
    console.print(f"  [green]✓[/green] [bold]{name}[/bold]({args_str})")


def render_todos(console: Console, todos: list[dict]) -> None:
    """Render the todo list as a styled panel."""
    if not todos:
        return

    lines = []
    for todo in todos:
        status = todo.get("status", "pending")
        icon, style = STATUS_ICONS.get(status, STATUS_ICONS["pending"])
        content = todo.get("content", "")
        lines.append(f"  {icon} [{style}]{content}[/{style}]")

    body = "\n".join(lines)
    console.print()
    console.print(Panel(body, title="[bold]Tasks[/bold]", border_style="blue", expand=False))


def extract_text_content(content) -> str:
    """Extract text from message content (handles str and list[dict] formats)."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for block in content:
            if isinstance(block, dict) and block.get("type") == "text":
                parts.append(block["text"])
            elif isinstance(block, str):
                parts.append(block)
        return "".join(parts)
    return ""


# ---------------------------------------------------------------------------
# Stream processor
# ---------------------------------------------------------------------------


def process_stream(agent, user_input: str, config: dict, console: Console) -> None:
    """Stream agent response, displaying text, tool calls, and todos."""
    input_dict = {"messages": [{"role": "user", "content": user_input}]}

    prev_todos = None
    pending_tool_calls: dict[str, dict] = {}  # id -> {name, args}
    has_printed_text = False
    in_tool_phase = False

    stream = agent.stream(
        input_dict,
        config,
        stream_mode=["messages", "values"],
        version="v2",
    )

    for part in stream:
        if part["type"] == "messages":
            message, _metadata = part["data"]

            if isinstance(message, AIMessageChunk):
                # --- Streaming text tokens ---
                text = extract_text_content(message.content)
                if text:
                    if in_tool_phase:
                        # Transition back to text after tools
                        console.print()
                        in_tool_phase = False
                    console.out(text, end="", highlight=False)
                    has_printed_text = True

                # --- Streaming tool call chunks (accumulate name) ---
                for chunk in getattr(message, "tool_call_chunks", []):
                    if chunk.get("name") and chunk.get("id"):
                        pending_tool_calls[chunk["id"]] = {
                            "name": chunk["name"],
                            "args_buf": chunk.get("args") or "",
                        }
                    elif chunk.get("id") and chunk["id"] in pending_tool_calls:
                        pending_tool_calls[chunk["id"]]["args_buf"] += chunk.get("args") or ""

            elif isinstance(message, AIMessage) and not isinstance(message, AIMessageChunk):
                # --- Final AI message with complete tool calls ---
                if message.tool_calls:
                    if has_printed_text:
                        console.print()  # newline after text
                        has_printed_text = False
                    in_tool_phase = True

                    for tc in message.tool_calls:
                        tc_id = tc.get("id", "")
                        name = tc["name"]
                        args = tc["args"]
                        pending_tool_calls[tc_id] = {"name": name, "args": args}

                        args_str = format_tool_args(args)
                        console.print(
                            f"  [yellow]●[/yellow] [bold]{name}[/bold]({args_str})",
                            highlight=False,
                        )

            elif isinstance(message, ToolMessage):
                # --- Tool result ---
                tc_id = message.tool_call_id
                if tc_id in pending_tool_calls:
                    info = pending_tool_calls.pop(tc_id)
                    name = info["name"]
                    # Show completion
                    result_preview = extract_text_content(message.content)
                    if len(result_preview) > 80:
                        result_preview = result_preview[:77] + "..."
                    console.print(
                        f"  [green]✓[/green] [dim]{name}[/dim] [dim italic]-> {result_preview}[/dim italic]",
                        highlight=False,
                    )

        elif part["type"] == "values":
            # --- Check for todo updates ---
            data = part.get("data", {})
            todos = data.get("todos")
            if todos is not None and todos != prev_todos:
                if has_printed_text:
                    console.print()
                    has_printed_text = False
                render_todos(console, todos)
                prev_todos = [dict(t) for t in todos]

    # Final newline if we were printing text
    if has_printed_text:
        console.print()


# ---------------------------------------------------------------------------
# REPL
# ---------------------------------------------------------------------------


def repl(agent, config: dict, console: Console) -> None:
    """Interactive read-eval-print loop."""
    while True:
        try:
            user_input = console.input("[bold cyan]You>[/bold cyan] ")
        except (EOFError, KeyboardInterrupt):
            console.print()
            break

        user_input = user_input.strip()
        if not user_input:
            continue

        if user_input in ("/exit", "/quit"):
            break

        if user_input == "/clear":
            console.clear()
            continue

        console.print()
        console.rule("[bold blue]Assistant[/bold blue]", style="blue")
        console.print()

        try:
            process_stream(agent, user_input, config, console)
        except KeyboardInterrupt:
            console.print("\n[yellow]Interrupted[/yellow]")
        except Exception as e:
            console.print(f"\n[red]Error: {e}[/red]")

        console.print()


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main() -> None:
    """Initialize the agent and start the REPL."""
    console = Console()

    # Ensure workspace exists
    Path("./workspace").mkdir(parents=True, exist_ok=True)

    model_spec = os.environ.get("MODEL", "anthropic:claude-sonnet-4-6")

    try:
        model = create_model()
    except SystemExit:
        return

    checkpointer = MemorySaver()

    agent = create_deep_agent(
        model=model,
        backend=create_composite_backend_factory(),
        checkpointer=checkpointer,
        system_prompt=SYSTEM_PROMPT,
    )

    thread_id = f"cli-{os.getpid()}"
    config = {"configurable": {"thread_id": thread_id}}

    render_banner(console, model_spec)
    repl(agent, config, console)

    console.print("[dim]Goodbye![/dim]")


if __name__ == "__main__":
    main()
