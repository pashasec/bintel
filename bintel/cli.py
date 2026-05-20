"""bintel CLI -- query LOLBAS/GTFOBins from your terminal."""

from __future__ import annotations

import sys
from typing import Optional

import typer
from rich.console import Console

from . import __version__
from .catalog import cache_info, load_catalog, write_cache
from .fetch import fetch_all
from .render import render_binary, render_json, render_json_many, render_list, render_search
from .search import list_all, lookup, search


app = typer.Typer(
    add_completion=False,
    help="Offline CLI for LOLBAS + GTFOBins. 'What can this binary be abused for?' in your terminal.",
    no_args_is_help=True,
)
console = Console()


def _version_callback(value: bool) -> None:
    if value:
        console.print(f"bintel {__version__}")
        raise typer.Exit()


@app.callback()
def main(
    _version: bool = typer.Option(
        False, "--version", callback=_version_callback, is_eager=True, help="Show version and exit"
    ),
) -> None:
    pass


@app.command()
def show(
    name: str = typer.Argument(..., help="Binary name (e.g. wmic.exe, bash, curl)"),
    json_output: bool = typer.Option(False, "--json", help="Emit JSON instead of a pretty terminal view"),
) -> None:
    """Look up a single binary and print everything we know about it."""
    catalog = load_catalog()
    b = lookup(catalog, name)
    if not b:
        console.print(f"[red]no entry for '{name}'.[/red]")
        console.print(
            "[dim]Try `bintel search <keyword>` or `bintel update` to fetch the full LOLBAS + GTFOBins catalogs.[/dim]"
        )
        raise typer.Exit(code=1)
    if json_output:
        print(render_json(b))
    else:
        render_binary(console, b)


@app.command("search")
def search_cmd(
    query: str = typer.Argument(..., help="Substring to search for across name/summary/category/function"),
    platform: Optional[str] = typer.Option(None, "--platform", "-p", help="Filter: windows | linux | macos"),
    attck: Optional[str] = typer.Option(None, "--attck", "-a", help="Filter: ATT&CK technique prefix (e.g. T1218)"),
    json_output: bool = typer.Option(False, "--json", help="Emit JSON instead of a pretty table"),
) -> None:
    """Search every field in the catalog for a substring."""
    catalog = load_catalog()
    hits = search(catalog, query, platform=platform, attck=attck)
    if json_output:
        print(render_json_many(h.binary for h in hits))
    else:
        render_search(console, hits, query)


@app.command("list")
def list_cmd(
    platform: Optional[str] = typer.Option(None, "--platform", "-p", help="Filter: windows | linux | macos"),
    attck: Optional[str] = typer.Option(None, "--attck", "-a", help="Filter: ATT&CK technique prefix (e.g. T1218)"),
    json_output: bool = typer.Option(False, "--json", help="Emit JSON instead of a pretty table"),
) -> None:
    """List every binary in the catalog."""
    catalog = load_catalog()
    bins = list_all(catalog, platform=platform, attck=attck)
    if json_output:
        print(render_json_many(bins))
    else:
        render_list(console, bins)


@app.command()
def update() -> None:
    """Fetch the latest LOLBAS + GTFOBins catalogs into ~/.bintel/cache.json."""
    console.print("[bold]bintel update[/bold]  fetching upstream catalogs...")
    binaries, errors = fetch_all()
    if not binaries:
        console.print("[red]update failed -- no entries fetched.[/red]")
        for e in errors:
            console.print(f"  [red]{e}[/red]")
        raise typer.Exit(code=1)
    count = write_cache(binaries)
    console.print(f"[green]OK[/green] cached {count} entries to ~/.bintel/cache.json")
    if errors:
        for e in errors:
            console.print(f"[yellow]warning:[/yellow] {e}")


@app.command()
def info() -> None:
    """Show catalog stats and cache state."""
    catalog = load_catalog()
    exists, count, mtime = cache_info()
    console.print(f"[bold]bintel[/bold]  v{__version__}")
    console.print(f"  catalog entries:  {len(catalog)}")
    if exists:
        console.print(f"  cache:            ~/.bintel/cache.json ({count} entries, updated {mtime})")
    else:
        console.print("  cache:            none (run `bintel update` to fetch upstream)")


_KNOWN_SUBCOMMANDS = {"show", "search", "list", "update", "info"}


def run() -> None:
    """Console entry point. Treats `bintel <name>` as `bintel show <name>`.

    Without this, Typer rejects the unknown 'subcommand' wmic.exe even though
    it is obviously a binary name. We only inject `show` when the first arg
    isn't a known subcommand and doesn't start with '-' (preserves --version,
    --help, etc.).
    """
    if len(sys.argv) > 1:
        first = sys.argv[1]
        if not first.startswith("-") and first not in _KNOWN_SUBCOMMANDS:
            sys.argv.insert(1, "show")
    app()


if __name__ == "__main__":
    run()
