import os
import json
from pathlib import Path

CONFIG_DIR = Path.home() / ".groq_cli"
CONFIG_FILE = CONFIG_DIR / "config.json"

DEFAULT_CONFIG = {
    "model": "llama-3.3-70b-versatile",
    "auto_approve": False,
}

def load_config():
    """Load configuration from disk, overlaying environment variables."""
    if not CONFIG_DIR.exists():
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    
    config = DEFAULT_CONFIG.copy()
    if CONFIG_FILE.exists():
        try:
            with open(CONFIG_FILE, "r") as f:
                saved = json.load(f)
                config.update(saved)
        except Exception:
            pass
            
    # Env var overrides config file key
    env_key = os.environ.get("GROQ_API_KEY")
    if env_key:
        config["api_key"] = env_key
    elif "api_key" not in config:
        config["api_key"] = None
        
    return config

def save_config(config):
    """Save configuration to disk."""
    if not CONFIG_DIR.exists():
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    
    # We copy config to avoid modifying original
    to_save = config.copy()
    
    # If the api_key was loaded from environment, don't write it to the config file
    # unless it was already there or manually updated.
    env_key = os.environ.get("GROQ_API_KEY")
    if env_key and to_save.get("api_key") == env_key:
        # Check if there is already a saved key in the file
        if CONFIG_FILE.exists():
            try:
                with open(CONFIG_FILE, "r") as f:
                    saved = json.load(f)
                    if "api_key" not in saved:
                        to_save.pop("api_key", None)
            except Exception:
                to_save.pop("api_key", None)
        else:
            to_save.pop("api_key", None)
            
    try:
        with open(CONFIG_FILE, "w") as f:
            json.dump(to_save, f, indent=4)
    except Exception as e:
        raise IOError(f"Could not save config to {CONFIG_FILE}: {e}")
