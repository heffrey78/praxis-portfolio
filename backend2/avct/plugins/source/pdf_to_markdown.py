from typing import Dict, Any, Optional
import logging
from pathlib import Path
import fitz  # PyMuPDF
from avct.plugins.plugin_base import PluginBase
from avct.core.context import AVCTContext
from avct.core.artifact_manager import ArtifactManager

logger = logging.getLogger(__name__)

class PdfToMarkdownPlugin(PluginBase):
    """Plugin for converting PDF documents to Markdown format.
    
    Requirements:
        - file_path: Path to the PDF file
        
    Outputs:
        - transcript: Markdown text extracted from PDF
        - metadata: PDF document metadata
        
    Config Options:
        - preserve_tables: Whether to preserve table structure (default: True)
    """
    
    requirements = ["file_path"]
    outputs = ["transcript", "metadata"]
    
    # Data types for dynamic pipeline generation
    INPUT_TYPES = {"file_path"}  # PDF file path to process
    OUTPUT_TYPES = {"markdown_text", "document_metadata"}
    
    # Type descriptions
    TYPE_DESCRIPTIONS = {
        "file_path": "Path to PDF file",
        "markdown_text": "Extracted text in Markdown format",
        "document_metadata": "Metadata about the PDF document"
    }

    def __init__(
        self,
        artifact_manager: Optional[ArtifactManager] = None,
        config: Optional[Dict[str, Any]] = None,
        provider_manager: Optional[Any] = None
    ):
        """Initialize the plugin with proper signature matching PluginBase."""
        super().__init__(artifact_manager, config, provider_manager)
        self.preserve_tables = self.get_config("preserve_tables", True)
        
    async def run(self, context: AVCTContext) -> None:
        """Run the PDF to Markdown conversion."""
        self.validate_requirements(context)
        
        file_path = context["file_path"]
        if not Path(file_path).exists():
            raise FileNotFoundError(f"PDF file not found: {file_path}")
            
        try:
            # Open PDF document
            doc = fitz.open(file_path)
            
            # Extract metadata
            metadata = {
                "title": doc.metadata.get("title", ""),
                "author": doc.metadata.get("author", ""),
                "subject": doc.metadata.get("subject", ""),
                "keywords": doc.metadata.get("keywords", ""),
                "page_count": len(doc),
                "file_size": Path(file_path).stat().st_size
            }
            
            # Convert to markdown
            markdown_content = []
            
            for page_num in range(len(doc)):
                page = doc[page_num]
                
                # Extract text blocks
                blocks = page.get_text("blocks")
                
                for block in blocks:
                    text = block[4]  # Block text content
                    
                    # Basic formatting
                    if len(text.strip()) > 0:
                        # Detect and format headers based on font size
                        if block[5] > 14:  # Font size > 14
                            text = f"## {text}\n"
                        elif block[5] > 12:  # Font size > 12
                            text = f"### {text}\n"
                        else:
                            text = f"{text}\n"
                            
                        markdown_content.append(text)
                
                # Add page break
                markdown_content.append("\n---\n")
            
            # Join all content
            final_markdown = "\n".join(markdown_content)
            
            # Update context with results
            context["transcript"] = final_markdown
            context["metadata"] = metadata
            
            # Save as artifacts
            await context.save_artifact(
                "transcript.md",
                final_markdown
            )
            
            await context.save_artifact(
                "metadata.json",
                metadata
            )
            
            logger.info(f"Successfully converted PDF to Markdown: {file_path}")
            
        except Exception as e:
            logger.error(f"Failed to convert PDF to Markdown: {str(e)}")
            raise
