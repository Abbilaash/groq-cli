from rich import print as rprint
from rich.table import Table
from groq_cli.config import save_config

def handle_slash_command(user_input: str, agent, config: dict) -> dict:
    """
    Handles slash commands.
    Returns a dict with:
    - 'handled': bool (is it a slash command)
    - 'should_exit': bool (should CLI terminate)
    - 'should_skip': bool (should we skip sending to Groq agent)
    """
    cleaned = user_input.strip()
    if not cleaned.startswith("/"):
        return {"handled": False, "should_exit": False, "should_skip": False}

    parts = cleaned.split(maxsplit=1)
    cmd = parts[0][1:].lower() # Strip "/"
    args = parts[1] if len(parts) > 1 else ""

    if cmd in ("exit", "quit"):
        rprint("[yellow]Goodbye![/yellow]")
        return {"handled": True, "should_exit": True, "should_skip": True}

    elif cmd == "help":
        show_help()
        return {"handled": True, "should_exit": False, "should_skip": True}

    elif cmd == "clear":
        import os
        os.system('cls' if os.name == 'nt' else 'clear')
        return {"handled": True, "should_exit": False, "should_skip": True}

    elif cmd == "reset":
        if agent:
            agent.reset_history()
            rprint("[green]✓ Conversation history reset.[/green]")
        else:
            rprint("[yellow]Agent not initialized. History is empty.[/yellow]")
        return {"handled": True, "should_exit": False, "should_skip": True}

    elif cmd == "model":
        if not agent:
            rprint("[red]Error: Agent is not initialized. Cannot fetch models.[/red]")
            return {"handled": True, "should_exit": False, "should_skip": True}
            
        rprint("[cyan]Fetching available models from Groq API...[/cyan]")
        try:
            models_page = agent.client.models.list()
            model_ids = sorted([m.id for m in models_page.data])
        except Exception as e:
            rprint(f"[red]Error fetching models from Groq: {e}[/red]")
            return {"handled": True, "should_exit": False, "should_skip": True}

        if args:
            target_model = args.strip()
            if target_model in model_ids:
                config["model"] = target_model
                save_config(config)
                agent.model = target_model
                rprint(f"Model updated to: [green]{target_model}[/green]")
                return {"handled": True, "should_exit": False, "should_skip": True}
            else:
                rprint(f"[yellow]Warning: Model '{target_model}' not found in active Groq model list.[/yellow]")

        from prompt_toolkit.shortcuts import radiolist_dialog
        
        selected_model = radiolist_dialog(
            title="Select Groq Model",
            text=f"Current: {agent.model}\nSelect a model using Arrow Keys, Space to mark, Enter to confirm:",
            values=[(m_id, m_id) for m_id in model_ids],
            default=agent.model if agent.model in model_ids else None
        ).run()
        
        if selected_model:
            config["model"] = selected_model
            save_config(config)
            agent.model = selected_model
            rprint(f"Model updated to: [green]{selected_model}[/green]")
        else:
            rprint("[yellow]Model selection cancelled. Model remains unchanged.[/yellow]")
            
        return {"handled": True, "should_exit": False, "should_skip": True}

    elif cmd == "config":
        handle_config_cmd(args, config)
        return {"handled": True, "should_exit": False, "should_skip": True}

    else:
        rprint(f"[red]Unknown command: /{cmd}. Type /help for a list of commands.[/red]")
        return {"handled": True, "should_exit": False, "should_skip": True}

def show_help():
    table = Table(title="Available Slash Commands", show_header=True, header_style="bold magenta")
    table.add_column("Command", style="cyan", no_wrap=True)
    table.add_column("Description", style="white")
    
    table.add_row("/help", "Show this help menu")
    table.add_row("/exit, /quit", "Exit the CLI tool")
    table.add_row("/clear", "Clear the terminal screen")
    table.add_row("/reset", "Reset the conversation history")
    table.add_row("/model [name]", "Open interactive dropdown model selector, or switch to [name] directly")
    table.add_row("/config [key=value]", "Show or set configuration options (e.g. /config auto_approve=true)")
    
    rprint(table)

def handle_config_cmd(args: str, config: dict):
    if not args:
        table = Table(title="Current Configuration", show_header=True, header_style="bold magenta")
        table.add_column("Setting", style="cyan")
        table.add_column("Value", style="green")
        for k, v in config.items():
            if k == "api_key" and v:
                v_show = v[:4] + "..." + v[-4:] if len(v) > 8 else "********"
            else:
                v_show = str(v)
            table.add_row(k, v_show)
        rprint(table)
        return

    if "=" not in args:
        rprint("[red]Invalid config format. Use key=value (e.g., auto_approve=true)[/red]")
        return

    key, val = args.split("=", 1)
    key = key.strip().lower()
    val = val.strip()

    if key not in config and key != "api_key":
        rprint(f"[red]Unknown configuration key: {key}[/red]")
        return

    if key == "auto_approve":
        if val.lower() in ("true", "1", "yes", "on"):
            config[key] = True
        elif val.lower() in ("false", "0", "no", "off"):
            config[key] = False
        else:
            rprint("[red]Invalid value for auto_approve. Use true/false.[/red]")
            return
    elif key == "api_key":
        config[key] = val
    else:
        config[key] = val

    save_config(config)
    rprint(f"Set [cyan]{key}[/cyan] to [green]{config[key]}[/green]")
