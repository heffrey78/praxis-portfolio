from typing import Dict, Any
from dataclasses import dataclass
import os
import json
import logging
from pathlib import Path
import pypdf
import re
from avct.plugins.plugin_base import PluginBase
from avct.core.context import AVCTContext

logger = logging.getLogger(__name__)

@dataclass(frozen=True)
class PDFConversionConfig:
    file_path: str
    output_dir: str
    extract_images: bool = False  # Future enhancement option
    preserve_tables: bool = True  # Try to maintain table structure

@dataclass
class PDFConversionResult:
    markdown_path: str
    metadata: Dict[str, Any]
    original_path: str

def extract_text_from_pdf(pdf_path: str) -> tuple[str, Dict[str, Any]]:
    """Extract text and metadata from PDF file."""
    try:
        reader = pypdf.PdfReader(pdf_path)
        
        # Extract metadata
        metadata = {
            'title': reader.metadata.get('/Title', ''),
            'author': reader.metadata.get('/Author', ''),
            'subject': reader.metadata.get('/Subject', ''),
            'creator': reader.metadata.get('/Creator', ''),
            'producer': reader.metadata.get('/Producer', ''),
            'page_count': len(reader.pages),
        }
        
        # Extract text with basic formatting preservation
        markdown_lines = []
        
        for page_num, page in enumerate(reader.pages, 1):
            text = page.extract_text()
            
            # Add page header
            markdown_lines.append(f"\n## Page {page_num}\n")
            
            # Basic formatting conversions
            lines = text.split('\n')
            current_list = False
            
            for line in lines:
                # Strip excessive whitespace while preserving indentation
                line = re.sub(r'\s+', ' ', line).strip()
                if not line:
                    continue
                    
                # Detect and format headers
                if re.match(r'^[A-Z][^.!?]*$', line) and len(line) < 100:
                    markdown_lines.append(f"\n### {line}\n")
                    current_list = False
                    continue
                
                # Detect bullet points
                if line.startswith(('•', '-', '*', '○', '·')):
                    if not current_list:
                        markdown_lines.append("")
                        current_list = True
                    markdown_lines.append(f"- {line[1:].strip()}")
                    continue
                    
                # Detect numbered lists
                if re.match(r'^\d+[\.)]\s', line):
                    if not current_list:
                        markdown_lines.append("")
                        current_list = True
                    markdown_lines.append(f"1. {re.sub(r'^\d+[\.)]\s', '', line)}")
                    continue
                
                # Regular paragraph text
                if current_list:
                    markdown_lines.append("")
                    current_list = False
                markdown_lines.append(line)
        
        return "\n".join(markdown_lines), metadata
        
    except Exception as e:
        logger.error(f"Failed to extract text from PDF: {str(e)}")
        raise

async def convert_pdf_to_markdown(config: PDFConversionConfig) -> PDFConversionResult:
    """Convert PDF to Markdown format."""
    if not os.path.exists(config.file_path):
        raise FileNotFoundError(f"PDF file not found: {config.file_path}")
        
    # Create output directory
    os.makedirs(config.output_dir, exist_ok=True)
    
    # Extract text and metadata
    markdown_text, metadata = extract_text_from_pdf(config.file_path)
    
    # Save markdown file
    input_path = Path(config.file_path)
    output_filename = f"{input_path.stem}.md"
    output_path = Path(config.output_dir) / output_filename
    
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(markdown_text)
    
    return PDFConversionResult(
        markdown_path=str(output_path),
        metadata=metadata,
        original_path=str(input_path)
    )

@dataclass
class PDFToMarkdownPluginConfig:
    extract_images: bool = False
    preserve_tables: bool = True

class PDFToMarkdownPlugin(PluginBase):
    """Plugin for converting PDF files to Markdown format.
    
    Requirements:
        - file_path: Path to the PDF file
        
    Outputs:
        - markdown_path: Path to the generated markdown file
        - markdown_content: The converted markdown text
        - metadata: Dictionary containing PDF metadata
        
    Config Options:
        - extract_images: Whether to extract and include images (default: False)
        - preserve_tables: Try to maintain table structure (default: True)
    """
    
    requirements = ["file_path"]
    outputs = ["markdown_path", "transcript", "metadata"]
    
    # Data types for dynamic pipeline generation
    INPUT_TYPES = {"file_path"}  # PDF file path
    OUTPUT_TYPES = {"markdown_file", "markdown_content", "pdf_metadata"}
    
    # Type descriptions
    TYPE_DESCRIPTIONS = {
        "file_path": "Path to PDF file",
        "markdown_file": "Converted markdown file",
        "markdown_content": "Raw markdown content",
        "pdf_metadata": "Metadata from the PDF file"
    }

    def __init__(
        self,
        artifact_manager=None,
        config: Dict[str, Any] = None,
        provider_manager=None
    ):
        super().__init__(artifact_manager=artifact_manager, config=config, provider_manager=provider_manager)
        config = config or {}
        self.cfg = PDFToMarkdownPluginConfig(
            extract_images=config.get("extract_images", False),
            preserve_tables=config.get("preserve_tables", True)
        )

    async def run(self, context: AVCTContext) -> None:
        """Run the PDF to Markdown conversion."""
        self.validate_requirements(context)

        config = PDFConversionConfig(
            file_path=context["file_path"],
            output_dir=context.artifacts_dir,
            extract_images=self.cfg.extract_images,
            preserve_tables=self.cfg.preserve_tables
        )

        try:
            logger.info(f"Converting PDF to Markdown: {config.file_path}")
            result = await convert_pdf_to_markdown(config)
            
            # Read the markdown content
            with open(result.markdown_path, 'r', encoding='utf-8') as f:
                markdown_content = f.read()
            
            # Update context
            context["markdown_path"] = result.markdown_path
            context["transcript"] = markdown_content
            context["metadata"] = result.metadata
            
            # Save metadata artifact
            await context.save_artifact(
                "pdf_metadata.json",
                json.dumps(result.metadata, indent=2)
            )
            
            logger.info(f"PDF converted successfully: {result.markdown_path}")
            
        except Exception as e:
            logger.error(f"Failed to convert PDF: {str(e)}")
            raise
