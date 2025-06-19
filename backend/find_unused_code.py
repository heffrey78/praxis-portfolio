#!/usr/bin/env python3
"""
Find potentially unused code in the project.
This script analyzes imports, function calls, and class usage.
"""

import ast
import os
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Set, Tuple, Union

from typing_extensions import override


class CodeAnalyzer(ast.NodeVisitor):
    """AST visitor to collect definitions and usages."""

    def __init__(self, filename: str):
        self.filename = filename
        self.definitions: Dict[str, Set[str]] = {
            "functions": set(),
            "classes": set(),
            "methods": set(),
            "variables": set(),
            "imports": set(),
        }
        self.usages: Dict[str, Set[str]] = {
            "functions": set(),
            "classes": set(),
            "attributes": set(),
            "names": set(),
        }
        self.current_class: str | None = None

    @override
    def visit_FunctionDef(
        self, node: Union[ast.FunctionDef, ast.AsyncFunctionDef]
    ) -> None:
        if self.current_class:
            self.definitions["methods"].add(f"{self.current_class}.{node.name}")
        else:
            self.definitions["functions"].add(node.name)
        self.generic_visit(node)

    @override
    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self.visit_FunctionDef(node)

    @override
    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        self.definitions["classes"].add(node.name)
        old_class = self.current_class
        self.current_class = node.name
        self.generic_visit(node)
        self.current_class = old_class

    @override
    def visit_Name(self, node: ast.Name) -> None:
        if isinstance(node.ctx, ast.Store):
            self.definitions["variables"].add(node.id)
        else:
            self.usages["names"].add(node.id)
        self.generic_visit(node)

    @override
    def visit_Call(self, node: ast.Call) -> None:
        if isinstance(node.func, ast.Name):
            self.usages["functions"].add(node.func.id)
        elif isinstance(node.func, ast.Attribute):
            self.usages["attributes"].add(node.func.attr)
        self.generic_visit(node)

    @override
    def visit_Import(self, node: ast.Import) -> None:
        for alias in node.names:
            name = alias.asname if alias.asname else alias.name
            self.definitions["imports"].add(name)
        self.generic_visit(node)

    @override
    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        for alias in node.names:
            name = alias.asname if alias.asname else alias.name
            self.definitions["imports"].add(name)
        self.generic_visit(node)


def analyze_file(filepath: Path) -> Tuple[Dict[str, Set[str]], Dict[str, Set[str]]]:
    """Analyze a single Python file."""
    try:
        with filepath.open("r") as f:
            tree = ast.parse(f.read(), filename=str(filepath))

        analyzer = CodeAnalyzer(str(filepath))
        analyzer.visit(tree)
        return analyzer.definitions, analyzer.usages
    except Exception as e:
        print(f"Error analyzing {filepath}: {e}")
        return {}, {}


def find_unused_code(directories: List[str]) -> None:
    """Find unused code in the specified directories."""

    # Collect all definitions and usages
    all_definitions: Dict[str, Set[str]] = defaultdict(set)
    all_usages: Dict[str, Set[str]] = defaultdict(set)
    file_definitions: Dict[str, Dict[str, Set[str]]] = {}  # Map of file -> definitions

    for directory in directories:
        for root, _, files in os.walk(directory):
            for file in files:
                if file.endswith(".py") and not file.startswith("test_"):
                    filepath = Path(root) / file
                    defs, uses = analyze_file(filepath)

                    # Store file-specific definitions
                    file_definitions[str(filepath)] = defs

                    # Aggregate all definitions and usages
                    for key in defs:
                        all_definitions[key].update(defs[key])
                    for key in uses:
                        all_usages[key].update(uses[key])

    # Find potentially unused items
    print("=== POTENTIALLY UNUSED CODE ===\n")

    # Check unused functions
    unused_functions = (
        all_definitions["functions"] - all_usages["functions"] - all_usages["names"]
    )
    if unused_functions:
        print("Unused Functions:")
        for func in sorted(unused_functions):
            # Skip special methods and test-related functions
            if not (
                func.startswith(("_", "test_"))
                or func in ["setup", "teardown"]
            ):
                # Find which file defines this function
                for filepath_str, defs in file_definitions.items():
                    if func in defs.get("functions", set()):
                        print(f"  - {func} in {filepath_str}")
        print()

    # Check unused classes
    unused_classes = all_definitions["classes"] - all_usages["names"]
    if unused_classes:
        print("Unused Classes:")
        for cls in sorted(unused_classes):
            # Skip test classes and private classes
            if not cls.startswith(("_", "Test")):
                for filepath_str, defs in file_definitions.items():
                    if cls in defs.get("classes", set()):
                        print(f"  - {cls} in {filepath_str}")
        print()

    # Check unused imports
    unused_imports = (
        all_definitions["imports"] - all_usages["names"] - all_usages["functions"]
    )
    if unused_imports:
        print("Unused Imports:")
        for imp in sorted(unused_imports):
            for filepath_str, defs in file_definitions.items():
                if imp in defs.get("imports", set()):
                    print(f"  - {imp} in {filepath_str}")
        print()

    # Summary
    print("\n=== SUMMARY ===")
    print(f"Total unused functions: {len(unused_functions)}")
    print(f"Total unused classes: {len(unused_classes)}")
    print(f"Total unused imports: {len(unused_imports)}")


def main() -> None:
    directories = ["src/core", "src/services"]
    find_unused_code(directories)


if __name__ == "__main__":
    main()
