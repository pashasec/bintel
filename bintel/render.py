"""Terminal output for bintel. ASCII-only (Windows cp1252 safe)."""

from __future__ import annotations

import json
from typing import Iterable

from rich.console import Console
from rich.panel import Panel
from rich.syntax import Syntax
from rich.table import Table

from .catalog import Binary
from .search import SearchHit


def render_binary(console: Console, b: Binary) -> None:
    """Detailed view of a single binary."""
    header = [
        f"[bold]{b.name}[/bold]   [dim]({b.platform})[/dim]",
    ]
    if b.summary:
        header.append("")
        header.append(b.summary)
    console.print(Panel("\n".join(header), border_style="cyan", title="bintel", title_align="left"))

    meta = Table(show_header=False, box=None, padding=(0, 1))
    if b.categories:
        meta.add_row("[bold]Categories[/bold]", ", ".join(b.categories))
    if b.attck:
        meta.add_row("[bold]ATT&CK[/bold]", ", ".join(b.attck))
    meta.add_row("[bold]Source[/bold]", b.source)
    console.print(meta)

    if b.functions:
        console.print()
        console.print(f"[bold]Abuse techniques ({len(b.functions)}):[/bold]")
        for i, fn in enumerate(b.functions, 1):
            console.print()
            console.print(f"  [bold cyan]{i}. {fn.name}[/bold cyan]")
            if fn.command:
                # Render as a code block. Use 'bash' for Linux-style, 'powershell' for .exe.
                lexer = "powershell" if b.platform == "windows" else "bash"
                console.print(Syntax(fn.command, lexer, theme="ansi_dark", word_wrap=True, padding=(0, 4)))
            if fn.notes:
                console.print(f"     [dim]{fn.notes}[/dim]")

    if b.detection:
        console.print()
        console.print("[bold yellow]Detection:[/bold yellow]")
        console.print(f"  {b.detection}")

    if b.resources:
        console.print()
        console.print("[bold]Resources:[/bold]")
        for r in b.resources:
            console.print(f"  {r}")

    console.print()


def render_search(console: Console, hits: list[SearchHit], query: str) -> None:
    if not hits:
        console.print(f"[dim]no matches for '{query}'[/dim]")
        return
    t = Table(title=f"bintel search: '{query}'  ({len(hits)} hit{'s' if len(hits) != 1 else ''})",
              title_style="bold cyan", title_justify="left")
    t.add_column("Name", style="bold")
    t.add_column("Platform")
    t.add_column("Categories")
    t.add_column("Matched in")
    for h in hits:
        t.add_row(
            h.binary.name,
            h.binary.platform,
            ", ".join(h.binary.categories[:3]) + ("..." if len(h.binary.categories) > 3 else ""),
            ", ".join(h.matched_fields),
        )
    console.print(t)


def render_list(console: Console, binaries: list[Binary]) -> None:
    t = Table(title=f"bintel catalog  ({len(binaries)} entries)", title_style="bold cyan", title_justify="left")
    t.add_column("Name", style="bold")
    t.add_column("Platform")
    t.add_column("ATT&CK")
    t.add_column("Source", style="dim")
    for b in binaries:
        t.add_row(b.name, b.platform, ", ".join(b.attck[:2]) + ("..." if len(b.attck) > 2 else ""), b.source)
    console.print(t)


def render_json(b: Binary) -> str:
    return json.dumps(
        {
            "name": b.name,
            "platform": b.platform,
            "summary": b.summary,
            "categories": b.categories,
            "attck": b.attck,
            "functions": [{"name": f.name, "command": f.command, "notes": f.notes} for f in b.functions],
            "detection": b.detection,
            "resources": b.resources,
            "source": b.source,
        },
        indent=2,
    )


def render_json_many(binaries: Iterable[Binary]) -> str:
    return json.dumps(
        [
            {
                "name": b.name,
                "platform": b.platform,
                "summary": b.summary,
                "categories": b.categories,
                "attck": b.attck,
                "functions": [{"name": f.name, "command": f.command, "notes": f.notes} for f in b.functions],
                "detection": b.detection,
                "resources": b.resources,
                "source": b.source,
            }
            for b in binaries
        ],
        indent=2,
    )
