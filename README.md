# AudioVideo Compression Toolkit Content Optimizer

![E2E Tests](https://github.com/avcompressiontoolkit/avct/actions/workflows/playwright.yml/badge.svg)
![Unit Tests](https://github.com/avcompressiontoolkit/avct/actions/workflows/unit-tests.yml/badge.svg)

A comprehensive suite of tools for optimizing AudioVideo Compression Toolkit content for different learning styles and accessibility needs. This package transforms video content into rich, multi-modal learning experiences tailored to individual learning preferences.

## Features

- **Audio Extraction & Transcription**
  - High-quality transcription using OpenAI's Whisper model
  - Automatic segment detection and timestamping
  - Support for multiple languages

- **Visual Content Analysis**
  - Automatic screenshot capture at key moments
  - Scene change detection
  - Visual content description
  - Important visual element identification

- **Enhanced Summarization**
  - Learning style-specific summaries
  - Key points extraction
  - Main concepts identification
  - Visual and textual organization

- **Learning Style Optimization**
  - Support for Visual, Auditory, Reading/Writing, and Kinesthetic learning styles
  - Customizable learning style preferences
  - Adaptive content presentation
  - Multi-modal learning materials

## Installation

```bash
# Install backend dependencies
pip install -r backend/requirements.txt
pip install -e .

# Install frontend dependencies
cd frontend && npm install
```

## Development

### Running the Application

1. Start the backend server:
```bash
make run-backend
```

2. In a separate terminal, start the frontend development server:
```bash
make run-frontend
```

The application will be available at:
- Frontend: http://localhost:3000
- Backend API: http://localhost:8888

### Docker Deployment

For production deployment, use Docker Compose:

```bash
# Build and start services
docker compose up --build

# Run in detached mode
docker compose up -d

# View logs
docker compose logs -f

# Stop services
docker compose down
```

## Environment Setup

Create a `.env` file in the project root:

```bash
OPENAI_API_KEY=your_api_key_here
```

## Usage

The application provides two main ways to process content:

1. **AudioVideo Compression Toolkit Videos**
   - Enter a AudioVideo Compression Toolkit URL
   - Select desired processing options
   - Get transcripts, summaries, and visual analysis

2. **Audio Files**
   - Upload an audio file
   - Choose processing options
   - Get transcripts and analysis

All processed content is saved and accessible through the history view.

## Output

The optimizer generates:

1. **Detailed JSON Results**
   - Transcripts with timestamps
   - Summaries optimized for learning styles
   - Screenshots of key moments

2. **Markdown Summary**
   - Easy-to-read overview
   - Organized by video segments
   - Learning objectives and key points
   - Links to visual materials

## Requirements

- Python 3.8 or higher
- OpenAI API key
- FFmpeg (for audio processing)
- OpenCV (for visual processing)

## Dependencies

- pytube: AudioVideo Compression Toolkit video download
- openai: GPT-4 integration
- whisper: Audio transcription
- langchain: Content processing
- opencv-python: Visual analysis
- numpy: Numerical processing

## Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

## License

This project is licensed under the MIT License - see the LICENSE file for details.

## Acknowledgments

- OpenAI for GPT-4 and Whisper models
- The AudioVideo Compression Toolkit-DL team for video processing inspiration
- The educational technology community for learning style insights

## Future Enhancements

- Real-time video processing
- Interactive visualization tools
- Collaborative learning features
- Mobile app integration
- API endpoint for web services
- Integration with learning management systems


## Quick Start with Docker Compose

### Prerequisites
- Docker and Docker Compose installed
- OpenAI API key

### 1. Environment Setup
Create a `.env` file in the project root:

```bash
OPENAI_API_KEY=your_api_key_here
```

### 2. Build and Run

First time build (will take several minutes)
```bash
make docker-build
make run-backend
```

Start the services
```bash
docker compose up
```
Or run in detached mode
```bash
docker compose up -d
```

The services will be available at:
- Frontend: http://localhost:3000
- Backend API: http://localhost:8888


View logs from all services
```bash
docker compose logs -f
```

Stop the services
```bash
docker compose down
```
Rebuild and start services
```bash
docker compose up --build
```
Remove all containers and volumes
```bash
docker compose down -v
```