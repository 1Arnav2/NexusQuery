"""
namespace_manager.py
Manages domain namespace CRUD and JSON persistence on disk.
Each namespace is described by a domain header stored as a JSON file.
"""

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv

load_dotenv()

NAMESPACE_PERSIST_PATH = Path(os.getenv("NAMESPACE_PERSIST_PATH", "data/namespaces"))


class NamespaceManager:
    """
    Handles creation, loading, listing, and deletion of namespace configs.
    A namespace represents one isolated knowledge domain (e.g., 'mutual_fund_advisor').
    """

    def __init__(self, persist_path: Optional[Path] = None):
        self.persist_path = persist_path or NAMESPACE_PERSIST_PATH
        self.persist_path.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------
    # Write
    # ------------------------------------------------------------------

    def create_namespace(
        self,
        domain_id: str,
        persona: str,
        response_format: str,
        namespace: Optional[str] = None,
        description: str = "",
    ) -> dict:
        """
        Create and persist a new namespace config.

        Args:
            domain_id:       Unique identifier  e.g. 'mutual_fund_v1'
            persona:         Natural-language persona e.g. 'SEBI-registered Mutual Fund Advisor'
            response_format: One of: 'concise' | 'detailed' | 'rule-indexed' | 'legal-citation'
            namespace:       ChromaDB collection name (defaults to domain_id)
            description:     Optional human-readable description

        Returns:
            The domain header dict (also persisted to disk).
        """
        if self._config_path(domain_id).exists():
            raise ValueError(
                f"Namespace '{domain_id}' already exists. "
                "Use load_namespace() to retrieve it or delete it first."
            )

        config = {
            "domain_id": domain_id,
            "persona": persona,
            "response_format": response_format,
            "namespace": namespace or domain_id,
            "description": description,
            "created_at": datetime.utcnow().isoformat(),
            "document_count": 0,
        }

        self._save(config)
        return config

    def update_document_count(self, domain_id: str, delta: int = 1) -> None:
        """Increment (or decrement) the persisted document_count for a namespace."""
        config = self.load_namespace(domain_id)
        config["document_count"] = max(0, config.get("document_count", 0) + delta)
        self._save(config)

    # ------------------------------------------------------------------
    # Read
    # ------------------------------------------------------------------

    def load_namespace(self, domain_id: str) -> dict:
        """Load a namespace config from disk. Raises FileNotFoundError if missing."""
        path = self._config_path(domain_id)
        if not path.exists():
            raise FileNotFoundError(
                f"Namespace '{domain_id}' not found. "
                f"Available: {self.list_namespaces()}"
            )
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)

    def list_namespaces(self) -> list[dict]:
        """Return a list of all persisted namespace configs (sorted by domain_id)."""
        configs = []
        for json_file in sorted(self.persist_path.glob("*.json")):
            try:
                with open(json_file, "r", encoding="utf-8") as f:
                    configs.append(json.load(f))
            except (json.JSONDecodeError, OSError):
                pass  # skip corrupt files
        return configs

    def namespace_exists(self, domain_id: str) -> bool:
        return self._config_path(domain_id).exists()

    # ------------------------------------------------------------------
    # Delete
    # ------------------------------------------------------------------

    def delete_namespace(self, domain_id: str) -> None:
        """Remove the namespace config file from disk (does not purge vector store)."""
        path = self._config_path(domain_id)
        if not path.exists():
            raise FileNotFoundError(f"Namespace '{domain_id}' not found.")
        path.unlink()

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _config_path(self, domain_id: str) -> Path:
        # Sanitise domain_id to a safe filename
        safe = "".join(c if c.isalnum() or c in ("_", "-") else "_" for c in domain_id)
        return self.persist_path / f"{safe}.json"

    def _save(self, config: dict) -> None:
        path = self._config_path(config["domain_id"])
        with open(path, "w", encoding="utf-8") as f:
            json.dump(config, f, indent=2, ensure_ascii=False)
