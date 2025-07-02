"""Utility functions available in inline scripts."""

import base64
import hashlib
import json
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Union


class InlineUtils:
    """Namespace for utility functions available in inline scripts."""

    @staticmethod
    def parse_json(text: str) -> Any:
        """Parse JSON string."""
        return json.loads(text)

    @staticmethod
    def to_json(obj: Any, indent: Optional[int] = None) -> str:
        """Convert object to JSON string."""
        return json.dumps(obj, indent=indent, default=str)

    @staticmethod
    def current_timestamp() -> str:
        """Get current ISO timestamp."""
        return datetime.now(timezone.utc).isoformat()

    @staticmethod
    def format_date(date_str: str, format: str = "%Y-%m-%d") -> str:
        """Format date string."""
        dt = datetime.fromisoformat(date_str.replace("Z", "+00:00"))
        return dt.strftime(format)

    @staticmethod
    def hash_value(value: str, algorithm: str = "sha256") -> str:
        """Hash a string value."""
        if algorithm not in ["md5", "sha1", "sha256"]:
            raise ValueError(f"Unsupported algorithm: {algorithm}")
        h = hashlib.new(algorithm)
        h.update(value.encode("utf-8"))
        return h.hexdigest()

    @staticmethod
    def base64_encode(value: Union[str, bytes]) -> str:
        """Base64 encode a value."""
        if isinstance(value, str):
            value = value.encode("utf-8")
        return base64.b64encode(value).decode("ascii")

    @staticmethod
    def base64_decode(value: str) -> str:
        """Base64 decode a value."""
        return base64.b64decode(value).decode("utf-8")

    @staticmethod
    def regex_match(pattern: str, text: str) -> Optional[Dict[str, str]]:
        """Match regex pattern and return groups."""
        match = re.match(pattern, text)
        if match:
            return match.groupdict() if match.groupdict() else {"match": match.group(0)}
        return None

    @staticmethod
    def regex_findall(pattern: str, text: str) -> List[str]:
        """Find all regex matches."""
        return re.findall(pattern, text)

    @staticmethod
    def regex_replace(pattern: str, replacement: str, text: str) -> str:
        """Replace regex matches."""
        return re.sub(pattern, replacement, text)

    @staticmethod
    def flatten_dict(d: Dict[str, Any], separator: str = ".") -> Dict[str, Any]:
        """Flatten nested dictionary."""
        result: Dict[str, Any] = {}

        def _flatten(obj: Any, parent_key: str = "") -> None:
            if isinstance(obj, dict):
                for k, v in obj.items():
                    new_key = f"{parent_key}{separator}{k}" if parent_key else k
                    _flatten(v, new_key)
            elif isinstance(obj, list):
                for i, item in enumerate(obj):
                    new_key = f"{parent_key}[{i}]"
                    _flatten(item, new_key)
            else:
                result[parent_key] = obj

        _flatten(d)
        return result

    @staticmethod
    def unflatten_dict(d: Dict[str, Any], separator: str = ".") -> Dict[str, Any]:
        """Unflatten dictionary."""
        result: Dict[str, Any] = {}

        for key, value in d.items():
            parts = key.split(separator)
            current = result

            for part in parts[:-1]:
                if part not in current:
                    current[part] = {}
                current = current[part]

            current[parts[-1]] = value

        return result

    @staticmethod
    def group_by(
        items: List[Dict[str, Any]], key: str
    ) -> Dict[str, List[Dict[str, Any]]]:
        """Group list of dicts by key."""
        grouped: defaultdict[Any, List[Dict[str, Any]]] = defaultdict(list)
        for item in items:
            grouped[item.get(key)].append(item)
        return dict(grouped)

    @staticmethod
    def count_by(items: List[Any], key: Optional[str] = None) -> Dict[Any, int]:
        """Count occurrences by key or value."""
        if key and isinstance(items[0], dict):
            return Counter(item.get(key) for item in items)
        return Counter(items)

    @staticmethod
    def safe_get(obj: Any, path: str, default: Any = None) -> Any:
        """Safely get nested value using dot notation."""
        try:
            parts = path.split(".")
            current = obj

            for part in parts:
                if "[" in part and "]" in part:
                    # Handle array index
                    key, index_str = part.split("[")
                    index = int(index_str.rstrip("]"))
                    current = current[key][index] if key else current[index]
                elif isinstance(current, dict):
                    current = current.get(part)
                else:
                    current = getattr(current, part, None)

                if current is None:
                    return default

            return current
        except (KeyError, IndexError, AttributeError, TypeError):
            return default

    @staticmethod
    def merge_dicts(*dicts: Dict[str, Any]) -> Dict[str, Any]:
        """Deep merge multiple dictionaries."""
        result: Dict[str, Any] = {}

        for d in dicts:
            for key, value in d.items():
                if (
                    key in result
                    and isinstance(result[key], dict)
                    and isinstance(value, dict)
                ):
                    result[key] = InlineUtils.merge_dicts(result[key], value)
                else:
                    result[key] = value

        return result

    @staticmethod
    def chunk_list(lst: List[Any], size: int) -> List[List[Any]]:
        """Split list into chunks of specified size."""
        return [lst[i : i + size] for i in range(0, len(lst), size)]

    @staticmethod
    def unique(items: List[Any], key: Optional[str] = None) -> List[Any]:
        """Get unique items from list."""
        if key and items and isinstance(items[0], dict):
            seen = set()
            result = []
            for item in items:
                k = item.get(key)
                if k not in seen:
                    seen.add(k)
                    result.append(item)
            return result
        # Preserve order while removing duplicates
        return list(dict.fromkeys(items))
