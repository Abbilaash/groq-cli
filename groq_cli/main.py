import os
import sys
import argparse
from rich.console import Console
from rich import print as rprint
from rich.panel import Panel
from rich.align import Align

from prompt_toolkit import PromptSession
from prompt_toolkit.history import FileHistory
from prompt_toolkit.auto_suggest import AutoSuggestFromHistory
from prompt_toolkit.completion import WordCompleter
from prompt_toolkit.styles import Style

from groq_cli import __version__
from groq_cli.config import load_config, save_config, CONFIG_DIR
from groq_cli.agent import GroqAgent
from groq_cli.commands import handle_slash_command

console = Console()

def cli():
    parser = argparse.ArgumentParser(
        description="Groq CLI - A full-featured agentic AI coding assistant in your terminal, powered by Groq."
    )
    parser.add_argument("prompt", nargs="?", help="Execute a single command/prompt and exit immediately")
    parser.add_argument("-m", "--model", help="Specify which Groq model to use (overrides config)")
    parser.add_argument("-y", "--auto-approve", action="store_true", help="Auto-approve all code modifications and commands")
    parser.add_argument("-v", "--version", action="store_true", help="Display tool version and exit")
    
    args = parser.parse_args()
    
    if args.version:
        rprint(f"Groq CLI version [cyan]{__version__}[/cyan]")
        sys.exit(0)
        
    config = load_config()
    
    # Apply CLI argument overrides
    if args.model:
        config["model"] = args.model
    if args.auto_approve:
        config["auto_approve"] = True
        
    # Verify API key availability
    if not config.get("api_key"):
        if not args.prompt:
            rprint("[yellow]Groq API Key not found.[/yellow]")
            try:
                key = input("Please enter your Groq API Key (will be saved locally to ~/.groq_cli/config.json):\n› ").strip()
            except KeyboardInterrupt:
                rprint("\n[red]Exiting...[/red]")
                sys.exit(1)
                
            if not key:
                rprint("[red]Error: A valid Groq API Key is required to run Groq CLI.[/red]")
                sys.exit(1)
            config["api_key"] = key
            save_config(config)
            rprint("[green]✓ API Key saved successfully.[/green]")
        else:
            rprint("[red]Error: Groq API Key not found. Please set the GROQ_API_KEY environment variable.[/red]")
            sys.exit(1)
            
    # Initialize the Agent
    try:
        agent = GroqAgent(config)
    except Exception as e:
        rprint(f"[red]Error initializing Groq Agent: {e}[/red]")
        sys.exit(1)
        
    cwd = os.getcwd()
    
    # Single-execution mode (non-interactive)
    if args.prompt:
        try:
            agent.run_chat_loop(args.prompt, cwd)
        except KeyboardInterrupt:
            rprint("\n[yellow]Execution cancelled by user.[/yellow]")
        sys.exit(0)
        
    # Interactive terminal loop setup
    history_file = CONFIG_DIR / "history"
    session = PromptSession(
        history=FileHistory(str(history_file)),
        auto_suggest=AutoSuggestFromHistory(),
        completer=WordCompleter(["/help", "/exit", "/quit", "/clear", "/reset", "/model", "/config"]),
        style=Style.from_dict({
            'name': '#00ff87 bold',
            'cwd': '#60a5fa',
            'pointer': '#fb7185',
        })
    )
    
    # Startup banner
    banner_text = r"""
  ____                   ____ _     ___ 
 / ___|_ __ ___   __ _  / ___| |   |_ _|
| |  _| '__/ _ \ / _` || |   | |    | | 
| |_| | | | (_) | (_| || |___| |___ | | 
 \____|_|  \___/ \__, | \____|_____|___|
                 |___/                  
"""
    rprint(Panel(
        Align.center(f"[bold color(82)]{banner_text}[/bold color(82)]\n[bold white]v{__version__} • Groq Agent Terminal[/bold white]"),
        border_style="color(50)",
        padding=(1, 2)
    ))
    rprint(f"  [bold cyan]Model:[/bold cyan] [magenta]{agent.model}[/magenta]")
    rprint(f"  [bold cyan]Workspace:[/bold cyan] [white]{cwd}[/white]")
    rprint("  [dim]Type [bold white]/help[/bold white] for commands, [bold white]/exit[/bold white] to exit.[/dim]\n")
    
    def get_prompt_message():
        current_dir = os.getcwd()
        # Extract folder name, or fallback to full path
        dir_name = os.path.basename(current_dir) or current_dir
        return [
            ('class:name', 'groq-cli '),
            ('class:cwd', f'({dir_name}) '),
            ('class:pointer', '❯ '),
        ]
        
    while True:
        try:
            user_input = session.prompt(get_prompt_message)
            if not user_input.strip():
                continue
                
            # Handle slash commands
            status = handle_slash_command(user_input, agent, config)
            if status["handled"]:
                if status["should_exit"]:
                    break
                if status["should_skip"]:
                    continue
                    
            # Run the agent execution reasoning loop
            agent.run_chat_loop(user_input, os.getcwd())
            
        except KeyboardInterrupt:
            # Handle Ctrl+C during prompt gracefully (clears line)
            print()
            continue
        except EOFError:
            # Handle Ctrl+D (EOF) to exit cleanly
            rprint("\n[yellow]Goodbye![/yellow]")
            break
        except Exception as e:
            rprint(f"[red]An unexpected error occurred: {e}[/red]")
