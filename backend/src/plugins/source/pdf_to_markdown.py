from typing import Dict, Any, Optional, cast, List
import logging
from pathlib import Path
import fitz  # PyMuPDF
from src.plugins.plugin_base import PluginBase
from src.core.context import PipelineContext
from src.core.artifact_manager import ArtifactManager

logger = logging.getLogger(__name__)

# Add type hint for PyMuPDF Page class to help linter
class Page(fitz.Page):
    def get_text(self, option: str) -> Any: ...

class PdfToMarkdownPlugin(PluginBase):
    """Plugin for converting PDF documents to Markdown format.
    
    Requirements:
        - file_path: Path to the PDF file
        
    Outputs:
        - text: Markdown text extracted from PDF
        - metadata: PDF document metadata
        
    Config Options:
        - preserve_tables: Whether to preserve table structure (default: True)
    """
    
    requirements = ["file_path"]
    outputs = ["text", "metadata"]
    
    INPUT_TYPES = {"file_path"}
    OUTPUT_TYPES = {"markdown_text", "document_metadata"}
    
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
        super().__init__(artifact_manager, config, provider_manager)
        self.preserve_tables = self.get_config("preserve_tables", True)
        
    async def run(self, context: PipelineContext) -> None:
        self.validate_requirements(context)
        file_path = context["file_path"]
        if not Path(file_path).exists():
            raise FileNotFoundError(f"PDF file not found: {file_path}")
            
        try:
            doc = fitz.open(file_path)
            
            # Extract PDF metadata with None check
            doc_metadata = doc.metadata or {}
            metadata: Dict[str, Any] = {
                "title": doc_metadata.get("title", ""),
                "author": doc_metadata.get("author", ""),
                "subject": doc_metadata.get("subject", ""),
                "keywords": doc_metadata.get("keywords", ""),
                "page_count": len(doc),
                "file_size": Path(file_path).stat().st_size
            }
            
            markdown_content: List[str] = []
            supported_image_types = {"jpg", "jpeg", "png", "gif"}
            
            # Process each page in the PDF
            for page_num in range(len(doc)):
                page = cast(Any, doc[page_num])  # Cast to Any to avoid type checking
                # Use dict output to preserve ordering of text and images
                page_dict = cast(Dict[str, Any], page.get_text("dict"))
                blocks = page_dict.get("blocks", [])
                
                # Counter for images on the page
                img_counter = 0
                
                for block in blocks:
                    if block.get("type") == 0:
                        block_text = ""
                        max_font_size: float = 0.0
                        for line in block.get("lines", []):
                            for span in line.get("spans", []):
                                block_text += span.get("text", "") + " "
                                try:
                                    size_val = float(span.get("size", 0))
                                except Exception:
                                    size_val = 0.0
                                max_font_size = max(max_font_size, size_val)
                        block_text = block_text.strip()
                        if block_text:
                            if max_font_size > 14:
                                markdown_content.append(f"## {block_text}\n")
                            elif max_font_size > 12:
                                markdown_content.append(f"### {block_text}\n")
                            else:
                                markdown_content.append(f"{block_text}\n")
                    elif block.get("type") == 1:
                        # Image block: extract image using the provided xref in block["image"]
                        try:
                            # Validate block structure
                            if not isinstance(block, dict):
                                logger.warning("Invalid image block structure")
                                continue
                                
                            # Get image data
                            image_data = block.get("image")
                            if not image_data:
                                continue

                            # Determine image type and handle accordingly
                            image_ext = "jpg"  # Default to jpg
                            image_bytes = None

                            if isinstance(image_data, bytes):
                                # Direct image bytes
                                if image_data.startswith(b'\xff\xd8'):  # JPEG magic number
                                    image_ext = "jpg"
                                    image_bytes = image_data
                                elif image_data.startswith(b'\x89PNG'):  # PNG magic number
                                    image_ext = "png"
                                    image_bytes = image_data
                                elif image_data.startswith(b'GIF8'):  # GIF magic number
                                    image_ext = "gif"
                                    image_bytes = image_data
                            elif isinstance(image_data, int):
                                # Handle xref case
                                try:
                                    image_info = doc.extract_image(image_data)
                                    if not image_info:
                                        continue
                                    image_bytes = image_info.get("image")
                                    if not image_bytes:
                                        logger.warning("Image data is empty")
                                        continue
                                        
                                    # Get extension from image info
                                    raw_ext = image_info.get("ext", "")
                                    try:
                                        # Convert bytes to string if necessary
                                        if isinstance(raw_ext, bytes):
                                            raw_ext = raw_ext.decode("utf-8", errors="replace")
                                        elif not isinstance(raw_ext, str):
                                            raw_ext = str(raw_ext)
                                        image_ext = raw_ext.lower().strip()
                                    except Exception as e:
                                        logger.warning(f"Failed to process image extension: {e}")
                                        image_ext = "png"  # Default to PNG if extension processing fails
                                except Exception as e:
                                    logger.warning(f"Failed to extract image: {e}")
                                    continue
                                    
                            if image_ext not in supported_image_types:
                                logger.info(f"Skipping unsupported image type: {image_ext}")
                                continue
                                
                            img_counter += 1
                        except Exception as e:
                            logger.warning(f"Failed to process image block: {e}")
                            continue
                        # Create unique filename for the image artifact
                        image_filename = f"page_{page_num+1}_img_{img_counter}.{image_ext}"
                        
                        # Save the image artifact via context (artifact manager will handle the image/ prefix)
                        await context.save_artifact(image_filename, image_bytes)
                        # Insert markdown image reference with ../image/ path
                        markdown_content.append(f"![Image](../image/{image_filename})\n")
                
                # Insert a page break after each page
                markdown_content.append("\n---\n")
            
            # Join the markdown content
            final_markdown = "\n".join(markdown_content)
            
            # Update context with results
            context["text"] = final_markdown
            context["metadata"] = metadata
            
            # Save markdown text and metadata as artifacts
            await context.save_artifact("text.md", final_markdown)
            await context.save_artifact("metadata.json", metadata)
            
            logger.info(f"Successfully converted PDF to Markdown: {file_path}")
        except Exception as e:
            logger.error(f"Failed to convert PDF to Markdown: {str(e)}")
            raise
