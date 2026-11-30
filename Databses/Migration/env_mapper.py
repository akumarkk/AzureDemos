"""
Simple Environment Variable Mapping Configuration
Reads env.mapping file to map custom env var names to standard Oracle parameters.
"""

import os
import configparser
from typing import Dict, Optional, Tuple
from pathlib import Path


class EnvMapper:
    """Maps environment variables using configuration file."""
    
    def __init__(self, mapping_file: str = 'env.mapping'):
        """
        Initialize mapper with mapping configuration file.
        
        Args:
            mapping_file: Path to env.mapping file (default: env.mapping)
        """
        self.mapping_file = Path(mapping_file)
        self.config = configparser.ConfigParser()
        self.mapping: Dict[str, str] = {}
        
        if self.mapping_file.exists():
            self.config.read(self.mapping_file)
        else:
            raise FileNotFoundError(f"Mapping file not found: {mapping_file}")
    
    def load_mapping(self, environment: str = 'QA') -> None:
        """
        Load mapping for a specific environment.
        
        Args:
            environment: Environment section name (QA, PROD, DEV, etc.)
            
        Raises:
            ValueError: If environment not found in mapping file
        """
        if not self.config.has_section(environment):
            raise ValueError(
                f"Environment '{environment}' not found in {self.mapping_file}\n"
                f"Available: {', '.join(self.config.sections())}"
            )
        
        # Convert section to dict: {parameter: env_var_name}
        self.mapping = dict(self.config[environment])
    
    def get_credentials(self) -> Dict[str, str]:
        """
        Get credentials by reading mapped environment variables.
        
        Returns:
            Dictionary with keys: host, port, user, password, service_name
            
        Raises:
            ValueError: If any required env var is not set
        """
        if not self.mapping:
            raise ValueError("No mapping loaded. Call load_mapping() first.")
        
        credentials = {}
        missing = []
        
        for param, env_var in self.mapping.items():
            value = os.getenv(env_var)
            if not value:
                missing.append(f"{env_var} (for {param})")
            else:
                credentials[param] = value
        
        if missing:
            raise ValueError(f"Missing environment variables:\n  - " + "\n  - ".join(missing))
        
        return credentials
    
    def print_status(self) -> Tuple[int, int]:
        """
        Print status of mapped environment variables.
        
        Returns:
            Tuple of (found_count, missing_count)
        """
        if not self.mapping:
            raise ValueError("No mapping loaded. Call load_mapping() first.")
        
        print("\n📊 Environment Variable Mapping Status:")
        print("=" * 75)
        
        found = 0
        missing = 0
        
        for param, env_var in self.mapping.items():
            value = os.getenv(env_var)
            
            if value:
                # Mask password for security
                display = "***" if param == 'password' else value
                print(f"  ✓ {env_var:40} → {display}")
                found += 1
            else:
                print(f"  ✗ {env_var:40} → <NOT SET>")
                missing += 1
        
        print("=" * 75)
        
        return found, missing
    
    def show_all_environments(self) -> None:
        """Display all available environment configurations."""
        print("\n📋 Available Environments:")
        print("=" * 75)
        
        for env_name in self.config.sections():
            print(f"\n  [{env_name}]")
            for param, source in self.config[env_name].items():
                print(f"    {param:20} ← {source}")
        
        print("=" * 75)
    
    def list_environments(self) -> list:
        """Get list of available environment names."""
        return self.config.sections()
