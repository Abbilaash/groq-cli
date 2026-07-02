import sys
import json
from rich.console import Console
from rich.markdown import Markdown
from rich.live import Live
from rich.spinner import Spinner
from groq import Groq

from groq_cli.prompts import get_system_prompt
from groq_cli.tools import TOOLS_SCHEMA, execute_tool, DANGEROUS_TOOLS

console = Console()

class GroqAgent:
    def __init__(self, config: dict):
        self.config = config
        self.model = config.get("model", "llama-3.3-70b-versatile")
        
        api_key = config.get("api_key")
        if not api_key:
            raise ValueError(
                "Groq API Key not found. Please set the GROQ_API_KEY environment variable "
                "or configure it using '/config api_key=YOUR_KEY'."
            )
            
        self.client = Groq(api_key=api_key)
        self.history = []
        
    def reset_history(self):
        """Clears the chat memory."""
        self.history = []
        
    def run_chat_loop(self, user_prompt: str, cwd: str):
        """
        Executes a reasoning loop for the user prompt.
        Streams text output and manages tool calls recursively.
        """
        # Append the initial user prompt to history
        self.history.append({"role": "user", "content": user_prompt})
        
        while True:
            # 1. Construct messages with dynamic system prompt
            system_msg = {"role": "system", "content": get_system_prompt(cwd)}
            messages = [system_msg] + self.history
            
            # 2. Call completion API with streaming and tools enabled
            tool_calls_accumulator = {}
            text_response = ""
            live = None
            
            try:
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    tools=TOOLS_SCHEMA,
                    stream=True
                )
                
                for chunk in response:
                    if not chunk.choices:
                        continue
                    delta = chunk.choices[0].delta
                    
                    # A. Stream content if model output contains text
                    if delta.content:
                        if not live:
                            live = Live(Markdown(""), refresh_per_second=12, auto_refresh=True)
                            live.start()
                        text_response += delta.content
                        live.update(Markdown(text_response))
                        
                    # B. Accumulate tool calls if model outputs function calls
                    if delta.tool_calls:
                        for tc in delta.tool_calls:
                            idx = tc.index
                            if idx not in tool_calls_accumulator:
                                tool_calls_accumulator[idx] = {
                                    "id": tc.id or "",
                                    "name": tc.function.name or "" if tc.function else "",
                                    "arguments": tc.function.arguments or "" if tc.function else ""
                                }
                            else:
                                if tc.id:
                                    tool_calls_accumulator[idx]["id"] = tc.id
                                if tc.function:
                                    if tc.function.name:
                                        tool_calls_accumulator[idx]["name"] += tc.function.name
                                    if tc.function.arguments:
                                        tool_calls_accumulator[idx]["arguments"] += tc.function.arguments
            except Exception as e:
                if live:
                    live.stop()
                console.print(f"[red]API Error: {e}[/red]")
                break
            finally:
                if live:
                    live.stop()
                    
            if text_response:
                console.print()  # Final clean newline after streamed Markdown
                
            # 3. Store assistant message in history
            assistant_msg = {"role": "assistant"}
            if text_response:
                assistant_msg["content"] = text_response
            else:
                assistant_msg["content"] = None
                
            if tool_calls_accumulator:
                tool_calls = []
                for idx in sorted(tool_calls_accumulator.keys()):
                    tc = tool_calls_accumulator[idx]
                    tool_calls.append({
                        "id": tc["id"],
                        "type": "function",
                        "function": {
                            "name": tc["name"],
                            "arguments": tc["arguments"]
                        }
                    })
                assistant_msg["tool_calls"] = tool_calls
                
            self.history.append(assistant_msg)
            
            # 4. If no tools are called, reasoning loop is complete
            if not tool_calls_accumulator:
                break
                
            # 5. Execute each tool call and append responses
            for tc in tool_calls:
                name = tc["function"]["name"]
                raw_args = tc["function"]["arguments"]
                
                try:
                    args = json.loads(raw_args) if raw_args else {}
                except Exception as e:
                    console.print(f"[red]Error parsing arguments for '{name}': {e}[/red]")
                    args = {}
                    
                # Run tool with visual interaction
                result = self.run_tool_with_ui(name, args)
                
                self.history.append({
                    "role": "tool",
                    "tool_call_id": tc["id"],
                    "name": name,
                    "content": str(result)
                })
                
            # Continue the loop to feed the tool outputs back to the model

    def run_tool_with_ui(self, name: str, args: dict) -> str:
        """Runs the tool with appropriate spinner animations and permission prompting."""
        auto_approve = self.config.get("auto_approve", False)
        is_dangerous = name in DANGEROUS_TOOLS
        
        # Ask for approval if it is a write or execute command and auto_approve is disabled
        if is_dangerous and not auto_approve:
            if name == "execute_command":
                cmd = args.get("command", "")
                console.print(f"\n[bold yellow]⚠ Requesting permission to run command:[/bold yellow]")
                console.print(f"  [cyan]$ {cmd}[/cyan]\n")
            elif name == "write_file":
                path = args.get("path", "")
                console.print(f"\n[bold yellow]⚠ Requesting permission to create/overwrite file:[/bold yellow]")
                console.print(f"  [cyan]{path}[/cyan]\n")
            elif name == "modify_file":
                path = args.get("path", "")
                console.print(f"\n[bold yellow]⚠ Requesting permission to modify file:[/bold yellow]")
                console.print(f"  [cyan]{path}[/cyan]\n")
                
            try:
                ans = input("Allow execution? (y/N) › ").strip().lower()
            except KeyboardInterrupt:
                console.print("\n[red]✗ Denied by user.[/red]\n")
                return "Error: User denied permission to execute this tool."
                
            if ans not in ("y", "yes"):
                console.print("[red]✗ Denied by user.[/red]\n")
                return "Error: User denied permission to execute this tool."
                
        # Choose display spinner text
        status_text = f"Executing {name}..."
        if name == "execute_command":
            status_text = f"Running command: {args.get('command')}..."
        elif name == "view_file":
            status_text = f"Reading file: {args.get('path')}..."
        elif name == "write_file":
            status_text = f"Writing file: {args.get('path')}..."
        elif name == "modify_file":
            status_text = f"Modifying file: {args.get('path')}..."
            
        with Live(Spinner("dots", text=status_text, style="cyan"), transient=True):
            result = execute_tool(name, args)
            
        # Display completion state
        if result.startswith("Error"):
            console.print(f"[red]✗ Failed {name}[/red]")
        else:
            if name == "execute_command":
                console.print(f"[green]✓ Ran command successfully[/green]")
            elif name == "view_file":
                console.print(f"[green]✓ Read file '{args.get('path')}'[/green]")
            elif name == "write_file":
                console.print(f"[green]✓ Wrote file '{args.get('path')}'[/green]")
            elif name == "modify_file":
                console.print(f"[green]✓ Modified file '{args.get('path')}'[/green]")
            else:
                console.print(f"[green]✓ Completed {name}[/green]")
                
        return result
