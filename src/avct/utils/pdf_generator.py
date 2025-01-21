from pathlib import Path
import json
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, ListFlowable, ListItem
from reportlab.lib.units import inch

class PDFGenerator:
    def _read_file(self, file_path: Path) -> str:
        if not file_path.exists():
            return ""
        with open(file_path, 'r') as f:
            return f.read().strip()

    def _read_json(self, file_path: Path) -> dict:
        if not file_path.exists():
            return {}
        with open(file_path, 'r') as f:
            return json.load(f)

    def generate_pdf(self, folder_path: Path, output_path: Path) -> None:
        # Initialize PDF document
        doc = SimpleDocTemplate(
            str(output_path),
            pagesize=letter,
            rightMargin=72,
            leftMargin=72,
            topMargin=72,
            bottomMargin=72
        )

        # Get styles
        styles = getSampleStyleSheet()
        title_style = styles['Heading1']
        subtitle_style = styles['Heading2']
        normal_style = styles['Normal']
        
        # Custom list style
        list_style = ParagraphStyle(
            'CustomList',
            parent=normal_style,
            leftIndent=30,
            firstLineIndent=0,
            spaceBefore=5,
            spaceAfter=5
        )

        # Build content
        content = []

        # Add Overview
        overview_path = folder_path / 'overview.json'
        if overview_path.exists():
            overview_data = self._read_json(overview_path)
            content.append(Paragraph('Overview', title_style))
            content.append(Spacer(1, 0.2 * inch))
            
            if 'summary' in overview_data:
                content.append(Paragraph('Summary', subtitle_style))
                content.append(Paragraph(overview_data['summary'], normal_style))
                content.append(Spacer(1, 0.2 * inch))

            if 'topics' in overview_data:
                content.append(Paragraph('Topics', subtitle_style))
                topics = [Paragraph(topic, list_style) for topic in overview_data['topics']]
                content.append(ListFlowable(topics, bulletType='bullet'))
                content.append(Spacer(1, 0.2 * inch))

            if 'action_items' in overview_data:
                content.append(Paragraph('Action Items', subtitle_style))
                items = [Paragraph(item, list_style) for item in overview_data['action_items']]
                content.append(ListFlowable(items, bulletType='bullet'))
                content.append(Spacer(1, 0.2 * inch))

            if 'key_questions' in overview_data:
                content.append(Paragraph('Key Questions', subtitle_style))
                questions = [Paragraph(q, list_style) for q in overview_data['key_questions']]
                content.append(ListFlowable(questions, bulletType='bullet'))
                content.append(Spacer(1, 0.2 * inch))

        # Add Transcript Summary
        summary_path = folder_path / 'summary.txt'
        if summary_path.exists():
            content.append(Paragraph('Transcript Summary', title_style))
            content.append(Spacer(1, 0.2 * inch))
            summary_text = self._read_file(summary_path)
            content.append(Paragraph(summary_text, normal_style))
            content.append(Spacer(1, 0.3 * inch))

        # Add Chapters
        chapters_path = folder_path / 'chapters.json'
        if chapters_path.exists():
            chapters_data = self._read_json(chapters_path)
            content.append(Paragraph('Chapters', title_style))
            content.append(Spacer(1, 0.2 * inch))
            
            for chapter in chapters_data:
                if 'title' in chapter:
                    content.append(Paragraph(chapter['title'], subtitle_style))
                    content.append(Spacer(1, 0.3 * inch))
                if 'summary' in chapter:
                    content.append(Paragraph('CHAPTER SUMMARY', normal_style))
                    content.append(Paragraph(chapter['summary'], normal_style))
                    content.append(Spacer(1, 0.3 * inch))
                if 'text' in chapter:
                    content.append(Paragraph('CHAPTER TEXT', normal_style))
                    content.append(Paragraph(chapter['text'], normal_style))
                    content.append(Spacer(1, 0.3 * inch))
                content.append(Spacer(1, 0.2 * inch))


        # Add Full Transcript
        transcript_path = folder_path / 'transcript.txt'
        if transcript_path.exists():
            content.append(Paragraph('Full Transcript', title_style))
            content.append(Spacer(1, 0.2 * inch))
            transcript_text = self._read_file(transcript_path)
            for line in transcript_text.split('\n'):
                if line.strip():
                    content.append(Paragraph(line, normal_style))
                    content.append(Spacer(1, 0.1 * inch))

        # Build PDF
        doc.build(content) 