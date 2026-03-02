"""
main.py — NexusQuery Interactive CLI
Rich-powered terminal interface for the NexusQuery Mutual Fund Advisor.
"""

import sys
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from rich import print as rprint
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt, Confirm
from rich.rule import Rule
from rich.table import Table
from rich.text import Text
from rich import box

load_dotenv()

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

from nexusquery.core.agent import NexusAgent

console = Console()
agent = NexusAgent()


# ---------------------------------------------------------------------------
# Branding
# ---------------------------------------------------------------------------

BANNER = """
[bold cyan]  ███╗   ██╗███████╗██╗  ██╗██╗   ██╗███████╗[/bold cyan]
[bold cyan]  ████╗  ██║██╔════╝╚██╗██╔╝██║   ██║██╔════╝[/bold cyan]
[bold cyan]  ██╔██╗ ██║█████╗   ╚███╔╝ ██║   ██║███████╗[/bold cyan]
[bold cyan]  ██║╚██╗██║██╔══╝   ██╔██╗ ██║   ██║╚════██║[/bold cyan]
[bold cyan]  ██║ ╚████║███████╗██╔╝ ██╗╚██████╔╝███████║[/bold cyan]
[bold cyan]  ╚═╝  ╚═══╝╚══════╝╚═╝  ╚═╝ ╚═════╝ ╚══════╝[/bold cyan]
[dim]       Universal Dynamic RAG-RLM Framework[/dim]
[dim cyan]              80% Fast · 20% Deep[/dim cyan]
"""

HELP_TEXT = """
[bold]Commands:[/bold]
  [cyan]!switch <domain_id>[/cyan]    — Swap to a different namespace
  [cyan]!ingest <path_or_url>[/cyan]  — Add documents to current namespace
  [cyan]!deep <query>[/cyan]          — Force deep RLM reasoning mode
  [cyan]!list[/cyan]                  — Show all available namespaces
  [cyan]!info[/cyan]                  — Show current namespace config
  [cyan]!clear[/cyan]                 — Clear conversation history
  [cyan]!help[/cyan]                  — Show this help
  [cyan]!exit[/cyan]                  — Quit NexusQuery
"""

RESPONSE_FORMAT_OPTIONS = {
    "1": ("concise", "Short, direct answers with bullet points"),
    "2": ("detailed", "Comprehensive answers with headings and examples"),
    "3": ("financial", "Data-driven with numbers, %, and disclaimers ✦ Recommended for Mutual Funds"),
    "4": ("rule-indexed", "Cite rule/regulation numbers in every answer"),
    "5": ("legal-citation", "Formal citation style (Acts, Sections, Clauses)"),
}


# ---------------------------------------------------------------------------
# Boot-up wizard
# ---------------------------------------------------------------------------

def boot_wizard() -> bool:
    """Interactive wizard to select or create a namespace. Returns True if ready."""
    console.print(BANNER)
    console.print(Panel(
        "[bold white]Welcome to NexusQuery[/bold white] — your AI-powered domain expert.\n"
        "Define a persona, feed it documents, and get expert answers instantly.",
        border_style="cyan",
        padding=(0, 2),
    ))

    namespaces = agent.list_namespaces()

    if namespaces:
        _show_namespace_table(namespaces)
        console.print()
        choice = Prompt.ask(
            "[cyan]Enter domain_id to load, or press [Enter] to create new[/cyan]",
            default="",
        )

        if choice.strip():
            if agent.namespace_exists(choice.strip()):
                config = agent.load_namespace(choice.strip())
                _show_active_banner(config)
                return True
            else:
                console.print(f"[red]Namespace '{choice}' not found.[/red]")

    # Create new namespace
    console.print(Rule("[bold cyan]Create New Namespace[/bold cyan]"))
    return _create_namespace_wizard()


def _create_namespace_wizard() -> bool:
    """Walk the user through creating a new namespace."""
    console.print()
    domain_id = Prompt.ask("[cyan]Domain ID[/cyan] [dim](e.g. mutual_fund_v1)[/dim]")
    domain_id = domain_id.strip().replace(" ", "_").lower()

    if not domain_id:
        console.print("[red]Domain ID cannot be empty.[/red]")
        return False

    if agent.namespace_exists(domain_id):
        overwrite = Confirm.ask(f"[yellow]Namespace '{domain_id}' already exists. Load it instead?[/yellow]")
        if overwrite:
            config = agent.load_namespace(domain_id)
            _show_active_banner(config)
            return True
        return False

    persona = Prompt.ask(
        "[cyan]Persona[/cyan] [dim](e.g. SEBI-registered Mutual Fund Advisor)[/dim]",
        default="Expert Mutual Fund Advisor with SEBI registration",
    )
    description = Prompt.ask(
        "[cyan]Description[/cyan] [dim](optional, one sentence about this domain)[/dim]",
        default="",
    )

    # Response format selection
    console.print()
    console.print("[bold]Select response format:[/bold]")
    table = Table(box=box.SIMPLE, show_header=False)
    for key, (fmt, desc) in RESPONSE_FORMAT_OPTIONS.items():
        table.add_row(f"[cyan][{key}][/cyan]", f"[bold]{fmt}[/bold]", f"[dim]{desc}[/dim]")
    console.print(table)

    fmt_choice = Prompt.ask("Choice", choices=list(RESPONSE_FORMAT_OPTIONS.keys()), default="3")
    response_format = RESPONSE_FORMAT_OPTIONS[fmt_choice][0]

    # Create namespace
    config = agent.create_namespace(
        domain_id=domain_id,
        persona=persona,
        response_format=response_format,
        description=description,
    )
    console.print(f"\n[green]✅ Namespace '[bold]{domain_id}[/bold]' created.[/green]")

    # Optional: ingest a document right away
    source = Prompt.ask(
        "\n[cyan]Ingest a document now?[/cyan] [dim](PDF path, TXT path, or URL — press Enter to skip)[/dim]",
        default="",
    )
    if source.strip():
        _do_ingest(source.strip())

    _show_active_banner(config)
    return True


# ---------------------------------------------------------------------------
# Query loop
# ---------------------------------------------------------------------------

def query_loop():
    """The main interactive query loop."""
    console.print(HELP_TEXT)
    console.print()

    while True:
        try:
            raw = Prompt.ask("[bold cyan]You[/bold cyan]").strip()
        except (KeyboardInterrupt, EOFError):
            _exit()
            return

        if not raw:
            continue

        lower = raw.lower()

        # Commands
        if lower == "!exit":
            _exit()
            return
        elif lower == "!help":
            console.print(HELP_TEXT)
        elif lower == "!list":
            _show_namespace_table(agent.list_namespaces())
        elif lower == "!info":
            _show_info()
        elif lower == "!clear":
            agent._conversation_history = []
            console.print("[green]Conversation history cleared.[/green]")
        elif lower.startswith("!switch "):
            _cmd_switch(raw[8:].strip())
        elif lower.startswith("!ingest "):
            _do_ingest(raw[8:].strip())
        else:
            # Regular query (or !deep query)
            _do_query(raw)


# ---------------------------------------------------------------------------
# Command handlers
# ---------------------------------------------------------------------------

def _cmd_switch(domain_id: str):
    if not domain_id:
        console.print("[red]Usage: !switch <domain_id>[/red]")
        return
    if not agent.namespace_exists(domain_id):
        console.print(f"[red]Namespace '{domain_id}' not found. Use !list to see available.[/red]")
        return
    config = agent.load_namespace(domain_id)
    _show_active_banner(config)


def _do_ingest(source: str):
    with console.status("[cyan]Ingesting document...[/cyan]", spinner="dots"):
        try:
            count = agent.ingest_source(source, progress_cb=lambda m: console.log(m))
            console.print(f"[green]✅ {count} chunks ingested from[/green] [dim]{source}[/dim]")
        except FileNotFoundError:
            console.print(f"[red]File not found: {source}[/red]")
        except Exception as e:
            console.print(f"[red]Ingestion failed: {e}[/red]")


def _do_query(raw: str):
    rlm_status_lines = []

    def rlm_progress(iteration: int, status: str):
        rlm_status_lines.append(status)
        console.log(f"[dim magenta]  🔬 {status}[/dim magenta]")

    with console.status("[cyan]Thinking...[/cyan]", spinner="aesthetic"):
        try:
            response = agent.query(raw, on_rlm_iteration=rlm_progress)
        except Exception as e:
            console.print(f"[red]Error: {e}[/red]")
            return

    # --- Display answer ---
    mode_badge = {
        "rag": "[bold green]\[RAG][/bold green]",
        "rlm": f"[bold magenta]\[RLM · {response.rlm_iterations} iter][/bold magenta]",
        "guidance": "[bold yellow]\[Info][/bold yellow]",
    }.get(response.mode, "")

    console.print()
    console.print(Panel(
        f"{response.answer}",
        title=f"[bold white]NexusQuery[/bold white] {mode_badge}",
        border_style="green" if response.mode == "rag" else ("magenta" if response.mode == "rlm" else "yellow"),
        padding=(1, 2),
    ))

    # --- Sources ---
    if response.sources:
        src_text = "  ".join(
            f"[dim]📄 {s.get('source', '?')}[/dim]" for s in response.sources
        )
        console.print(f"  [dim]Sources: {src_text}[/dim]")

    console.print()


# ---------------------------------------------------------------------------
# Display helpers
# ---------------------------------------------------------------------------

def _show_namespace_table(namespaces: list[dict]):
    if not namespaces:
        console.print("[yellow]No namespaces found.[/yellow]")
        return
    table = Table(title="Available Namespaces", box=box.ROUNDED, border_style="cyan")
    table.add_column("Domain ID", style="bold cyan")
    table.add_column("Persona", style="white")
    table.add_column("Format", style="green")
    table.add_column("Docs", style="yellow", justify="right")
    table.add_column("Created", style="dim")

    for ns in namespaces:
        table.add_row(
            ns.get("domain_id", "?"),
            ns.get("persona", "?")[:50],
            ns.get("response_format", "?"),
            str(ns.get("document_count", 0)),
            ns.get("created_at", "?")[:10],
        )
    console.print(table)


def _show_active_banner(config: dict):
    console.print()
    console.print(Panel(
        f"[bold white]Active Namespace:[/bold white] [cyan]{config['domain_id']}[/cyan]\n"
        f"[bold white]Persona:[/bold white] {config['persona']}\n"
        f"[bold white]Format:[/bold white]  {config['response_format']}",
        border_style="cyan",
        padding=(0, 2),
    ))
    console.print()


def _show_info():
    config = agent.active_config
    if not config:
        console.print("[yellow]No active namespace.[/yellow]")
        return
    _show_namespace_table([config])


def _exit():
    console.print("\n[bold cyan]Goodbye! 👋[/bold cyan]\n")
    sys.exit(0)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    ready = boot_wizard()
    if ready:
        query_loop()
