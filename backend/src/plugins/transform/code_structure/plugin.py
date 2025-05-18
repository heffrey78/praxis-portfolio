import ast
import os
import json
from pathlib import Path
from typing import Dict, List, Optional, Any
import logging
from src.plugins.plugin_base import PluginBase
from src.core.context import PipelineContext
from src.core.artifact_manager import ArtifactManager
from .models import CodeStructureInput, CodeStructureOutput, CodeStructureConfig
from .types import StructureConfig, StructureResult

class CodeStructureExtractor:
    """Extracts code structure from Python files for LLM consumption."""
    
    def __init__(self, root_dir: str):
        self.root_dir = Path(root_dir)
        
    def extract_file_structure(self, file_path: str) -> Dict:
        """Extract the structure of a single Python file."""
        path = Path(file_path)
        
        with open(path, 'r', encoding='utf-8') as f:
            source = f.read()
            
        tree = ast.parse(source)
        
        # Initialize structure
        structure = {
            'imports': [],
            'classes': {},
            'functions': [],
            'file_path': str(path.relative_to(self.root_dir)) if path.is_relative_to(self.root_dir) else str(path)
        }
        
        # Extract imports
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for name in node.names:
                    structure['imports'].append(name.name)
            elif isinstance(node, ast.ImportFrom):
                module = node.module or ''
                for name in node.names:
                    structure['imports'].append(f"{module}.{name.name}")
        
        # Process top-level classes and functions
        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                structure['classes'][node.name] = self._extract_class_info(node)
            elif isinstance(node, ast.FunctionDef):
                structure['functions'].append(self._extract_function_info(node))
                
        return structure
    
    def _extract_class_info(self, node: ast.ClassDef) -> Dict:
        """Extract information about a class."""
        class_info = {
            'bases': [base.id for base in node.bases if isinstance(base, ast.Name)],
            'methods': [],
            'attributes': [],
            'docstring': ast.get_docstring(node) or ""
        }
        
        for item in node.body:
            if isinstance(item, ast.FunctionDef):
                class_info['methods'].append(self._extract_function_info(item))
            elif isinstance(item, ast.Assign):
                for target in item.targets:
                    if isinstance(target, ast.Name):
                        class_info['attributes'].append({
                            'name': target.id,
                            'type': self._extract_type_hint(item)
                        })
        
        return class_info
    
    def _extract_function_info(self, node: ast.FunctionDef) -> Dict:
        """Extract information about a function."""
        func_info = {
            'name': node.name,
            'args': self._extract_args(node),
            'return_type': self._extract_return_type(node),
            'docstring': ast.get_docstring(node) or ""
        }
        
        return func_info
    
    def _extract_args(self, node: ast.FunctionDef) -> List[Dict]:
        """Extract function arguments."""
        args = []
        
        for arg in node.args.args:
            arg_info = {
                'name': arg.arg,
                'type': self._get_type_annotation(arg.annotation)
            }
            args.append(arg_info)
            
        # Handle defaults
        defaults = [None] * (len(node.args.args) - len(node.args.defaults)) + node.args.defaults
        for i, default in enumerate(defaults):
            if default is not None:
                args[i]['default'] = self._extract_default_value(default)
            
        return args
    
    def _extract_type_hint(self, node: ast.Assign) -> Optional[str]:
        """Extract type hint from variable annotation."""
        if isinstance(node, ast.AnnAssign):
            return self._get_type_annotation(node.annotation)
        return None
    
    def _extract_return_type(self, node: ast.FunctionDef) -> Optional[str]:
        """Extract return type annotation."""
        if node.returns:
            return self._get_type_annotation(node.returns)
        return None
    
    def _get_type_annotation(self, annotation) -> Optional[str]:
        """Convert type annotation AST to string."""
        if annotation is None:
            return None
        
        if isinstance(annotation, ast.Name):
            return annotation.id
        elif isinstance(annotation, ast.Subscript):
            try:
                return ast.unparse(annotation)
            except:
                return f"<complex_type>"
        elif isinstance(annotation, ast.Attribute):
            try:
                return ast.unparse(annotation)
            except:
                try:
                    return ast.unparse(annotation.value) + "." + annotation.attr
                except:
                    return "<complex_type>"
        elif hasattr(ast, 'Constant') and isinstance(annotation, ast.Constant):
            return str(annotation.value)
        else:
            return f"<unknown_type>"
    
    def _extract_default_value(self, default) -> str:
        """Extract default value from AST node."""
        if hasattr(ast, 'Constant') and isinstance(default, ast.Constant):
            return repr(default.value)
        elif isinstance(default, ast.Name):
            return default.id
        else:
            try:
                return ast.unparse(default)
            except:
                return "<complex_default>"
    
    def generate_uml(self, structures: List[Dict]) -> str:
        """Generate PlantUML from extracted structures."""
        uml = ["@startuml", ""]
        
        # Track all classes to establish relationships
        all_classes = set()
        for structure in structures:
            all_classes.update(structure['classes'].keys())
        
        # Generate classes
        for structure in structures:
            file_path = structure['file_path']
            uml.extend([
                "---",
                file_path,
                "---",
                ""
            ])
            
            # Add imports
            if structure['imports']:
                uml.append("Imports:")
                for imp in structure['imports']:
                    uml.append(f"  {imp}")
                uml.append("")
            
            # Process classes
            for class_name, class_info in structure['classes'].items():
                uml.append(f"class {class_name} {{")
                
                # Add attributes
                for attr in class_info['attributes']:
                    type_str = f": {attr['type']}" if attr['type'] else ""
                    uml.append(f"  +{attr['name']}{type_str}")
                
                # Add methods
                for method in class_info['methods']:
                    args_str = ", ".join([f"{arg['name']}" for arg in method['args']])
                    return_str = f" -> {method['return_type']}" if method['return_type'] else ""
                    uml.append(f"  +{method['name']}({args_str}){return_str}")
                
                uml.append("}")
                
                # Add inheritance relationships
                for base in class_info['bases']:
                    if base in all_classes:
                        uml.append(f"{base} <|-- {class_name}")
            
            # Process standalone functions
            for func in structure['functions']:
                args_str = ", ".join([f"{arg['name']}" for arg in func['args']])
                return_str = f" -> {func['return_type']}" if func['return_type'] else ""
                uml.append(f"function {func['name']}({args_str}){return_str}")
            
            uml.append("")
        
        uml.append("@enduml")
        
        return "\n".join(uml)
    
    def process_directory(self, directory: str | Path = None, exclude_dirs: List[str] = None) -> Dict:
        """Process all Python files in a directory."""
        if directory is None:
            directory = self.root_dir
        else:
            directory = Path(directory)
            
        if exclude_dirs is None:
            exclude_dirs = [".venv", "__pycache__", ".git", ".pytest_cache"]
            
        structures = []
        
        for root, dirs, files in os.walk(directory):
            # Skip excluded directories
            dirs[:] = [d for d in dirs if not any(d.startswith(ex) for ex in exclude_dirs)]
            
            for file in files:
                if file.endswith('.py'):
                    file_path = os.path.join(root, file)
                    try:
                        structure = self.extract_file_structure(file_path)
                        structures.append(structure)
                    except Exception as e:
                        logging.error(f"Error processing {file_path}: {e}")
        
        return {
            'structures': structures,
            'uml': self.generate_uml(structures)
        }

class CodeStructurePlugin(PluginBase):
    """Plugin for extracting code structure from Python files."""
    
    # Use declarative models
    input = CodeStructureInput
    output = CodeStructureOutput
    config = CodeStructureConfig

    def __init__(
        self,
        artifact_manager: Optional[ArtifactManager] = None,
        config: Optional[Dict[str, Any]] = None,
        provider_manager: Optional[Any] = None
    ):
        super().__init__(artifact_manager=artifact_manager, config=config, provider_manager=provider_manager)
        self.logger = logging.getLogger(__name__)
        config_dict = config or {}
        self.cfg = CodeStructureConfig(
            exclude_dirs=config_dict.get("exclude_dirs", ["__pycache__", ".git", ".pytest_cache", ".venv"]),
            mock_mode=config_dict.get("mock_mode", False)
        )
    
    async def run(self, inputs: CodeStructureInput, context: PipelineContext) -> CodeStructureOutput:
        """Run the code structure extraction."""
        self.validate_requirements(context)
        
        # Get input parameters from inputs model
        root_dir = inputs.root_dir
        output_dir = inputs.output_dir
        
        # Create output directory if it doesn't exist
        output_dir_path = Path(output_dir)
        output_dir_path.mkdir(parents=True, exist_ok=True)
        
        # Initialize extractor
        extractor = CodeStructureExtractor(root_dir)
        
        # Process directory
        result = extractor.process_directory(
            directory=root_dir,
            exclude_dirs=self.cfg.exclude_dirs
        )
        
        # Save results
        uml_file = output_dir_path / "codebase_structure.puml"
        json_file = output_dir_path / "codebase_structure.json"
        
        with open(uml_file, "w") as f:
            f.write(result['uml'])
            
        with open(json_file, "w") as f:
            json.dump(result['structures'], f, indent=2)
        
        self.logger.info(f"Generated code structure files in {output_dir}")
        
        # Update context with results
        context.update({
            "uml_file": str(uml_file),
            "json_file": str(json_file)
        })
        
        # Return output model
        return CodeStructureOutput(
            uml_file=str(uml_file),
            json_file=str(json_file)
        ) 