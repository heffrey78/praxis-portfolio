import { Plugin, NodeType } from '../types';

// Hardcoded plugin definitions for development/fallback
export const hardcodedPluginData = {
  plugins: [
    {
      type: 'transform' as NodeType,
      name: 'audio_extract',
      description: 'Extracts audio from video file',
      category: 'Media',
      inputTypes: [
        {
          name: 'video_path',
          description: 'Path to video file',
          type: 'string',
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: 'metadata',
          description: 'Additional metadata about the extraction',
          type: 'string',
          jsonSchema: null,
        },
        {
          name: 'audio_path',
          description: 'Path to extracted audio file',
          type: 'string',
          jsonSchema: null,
        },
      ],
      configFields: [],
    },
    {
      type: 'source' as NodeType,
      name: 'audio_open',
      description: 'Loads audio from local file',
      category: 'Media',
      inputTypes: [
        {
          name: 'file_path',
          description: 'Path to local audio file',
          type: 'string',
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: 'audio_metadata',
          description: 'Metadata about the audio file',
          type: 'string',
          jsonSchema: null,
        },
        {
          name: 'audio_file',
          description: 'Single audio file to process',
          type: 'string',
          jsonSchema: null,
        },
      ],
      configFields: [],
    },
    {
      type: 'transform' as NodeType,
      name: 'audio_transcribe',
      description: 'Transcribes audio to text',
      category: 'Media',
      inputTypes: [
        {
          name: 'audio_path',
          description: 'Path to audio file',
          type: 'string',
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: 'transcript',
          description: 'Plain transcribed text without timestamps',
          type: 'string',
          jsonSchema: null,
        },
        {
          name: 'timestamped_text',
          description: 'Transcribed text with timestamps',
          type: 'string',
          jsonSchema: null,
        },
        {
          name: 'segments',
          description: 'List of timed segments',
          type: 'array',
          jsonSchema: null,
        },
        {
          name: 'transcript_path',
          description: 'Path to the transcript file',
          type: 'string',
          jsonSchema: null,
        },
        {
          name: 'segments_path',
          description: 'Path to the segments JSON file',
          type: 'string',
          jsonSchema: null,
        },
        {
          name: 'metadata',
          description: 'Additional metadata about the transcription',
          type: 'object',
          jsonSchema: null,
        },
      ],
      configFields: [
        {
          name: 'model',
          description: 'Transcription model to use',
          type: 'string',
          required: true,
          default: 'whisper-large-v3',
        },
        {
          name: 'language',
          description: 'Language of audio (leave blank for auto-detection)',
          type: 'string',
          required: false,
        },
        {
          name: 'temperature',
          description: 'Temperature for model sampling',
          type: 'number',
          required: false,
          default: 0,
        },
        {
          name: 'include_timestamps',
          description: 'Include word-level timestamps',
          type: 'boolean',
          required: false,
          default: true,
        },
      ],
    },
    {
      type: 'transform' as NodeType,
      name: 'chapter_detect',
      description: 'Detects chapters in text',
      category: 'Text Analysis',
      inputTypes: [
        {
          name: 'transcript',
          description: 'Single text transcript to analyze',
          type: 'string',
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: 'chapters',
          description: 'Detected chapter segments with titles and timestamps',
          type: 'array', // Type was string in GQL response, assuming array based on description
          jsonSchema: null,
        },
      ],
      configFields: [],
    },
    {
      type: 'transform' as NodeType,
      name: 'code_structure',
      description: 'Analyzes code structure',
      category: 'Development',
      inputTypes: [
        {
          name: 'root_dir',
          description: 'Root directory to analyze',
          type: 'string',
          jsonSchema: null,
        },
        {
          name: 'output_dir',
          description: 'Directory to save output files',
          type: 'string',
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: 'uml_file',
          description: 'Path to the generated PlantUML file',
          type: 'string',
          jsonSchema: null,
        },
        {
          name: 'json_file',
          description: 'Path to the generated JSON structure file',
          type: 'string',
          jsonSchema: null,
        },
      ],
      configFields: [],
    },
    {
      type: 'interaction' as NodeType, // Type was transform in GQL response, assuming interaction based on name/category
      name: 'commit_confirmation',
      description: 'Confirms and executes git commit',
      category: 'Version Control',
      inputTypes: [
        {
          name: 'commit_message',
          description: 'The commit message to use for the git commit',
          type: 'string',
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: 'confirmation',
          description: 'Boolean indicating whether the commit was confirmed by user',
          type: 'boolean', // Type was string in GQL response, assuming boolean
          jsonSchema: null,
        },
        {
          name: 'result',
          description: 'Result message from the git commit operation',
          type: 'string',
          jsonSchema: null,
        },
      ],
      configFields: [],
    },
    {
      type: 'transform' as NodeType,
      name: 'commit_message_generation',
      description: 'Generates git commit message from diff',
      category: 'Version Control',
      inputTypes: [
        {
          name: 'git_diff',
          description: 'The diff of the staged changes in the git repository.',
          type: 'string',
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: 'commit_message',
          description: 'The generated commit message based on the git diff.',
          type: 'string',
          jsonSchema: null,
        },
      ],
      configFields: [],
    },
    {
      type: 'transform' as NodeType,
      name: 'content_overview',
      description: 'Generates overview, key points, and questions from text',
      category: 'Text Analysis',
      inputTypes: [
        {
          name: 'transcript',
          description: 'Single text transcript to analyze',
          type: 'string',
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: 'overview',
          description: 'High-level overview of the content',
          type: 'string',
          jsonSchema: null,
        },
        {
          name: 'key_questions',
          description: 'Important questions raised in the content',
          type: 'string',
          jsonSchema: null,
        },
        {
          name: 'key_points',
          description: 'Main points and takeaways from the content',
          type: 'string', // Type was different in GQL, keeping consistent with other text outputs
          jsonSchema: null,
        },
      ],
      configFields: [],
    },
    {
      type: 'transform' as NodeType,
      name: 'content_qa',
      description: 'Generates Q&A pairs from text',
      category: 'Text Analysis',
      inputTypes: [
        {
          name: 'transcript',
          description: 'Single text transcript to analyze',
          type: 'string',
          jsonSchema: null,
        },
        {
          name: 'chapters',
          description: 'Chapter segments to structure Q&A around',
          type: 'array',
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: 'qa_pairs',
          description: 'Generated question-answer pairs from the content',
          type: 'array',
          jsonSchema: null,
        },
      ],
      configFields: [],
    },
    {
      type: 'transform' as NodeType,
      name: 'content_summarize',
      description: 'Generates summary, key points, and themes from text',
      category: 'Text Analysis',
      inputTypes: [
        {
          name: 'text',
          description: 'Text content to summarize',
          type: 'string',
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: 'summary',
          description: 'High-level summary of the content',
          type: 'string',
          jsonSchema: null,
        },
        {
          name: 'key_points',
          description: 'List of key points from the content',
          type: 'array',
          jsonSchema: null,
        },
        {
          name: 'themes',
          description: 'List of identified themes',
          type: 'array',
          jsonSchema: null,
        },
        {
          name: 'metadata',
          description: 'Additional metadata about the summarization',
          type: 'object',
          jsonSchema: null,
        },
      ],
      configFields: [],
    },
    {
      type: 'interaction' as NodeType,
      name: 'display_message',
      description: 'Displays a message to the user',
      category: 'User Interaction',
      inputTypes: [
        // GQL response had empty array, assuming it needs a message input
        {
          name: 'message',
          description: 'Message to display',
          type: 'string',
          jsonSchema: null,
        },
      ],
      outputTypes: [],
      configFields: [],
    },
    {
      type: 'transform' as NodeType,
      name: 'documentation_updater',
      description: 'Updates documentation based on git diff',
      category: 'Development',
      inputTypes: [
        {
          name: 'git_diff',
          description: 'The git diff showing staged changes',
          type: 'string',
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: 'confirmation',
          description: 'Boolean indicating whether the documentation was updated',
          type: 'boolean', // Type was string in GQL response, assuming boolean
          jsonSchema: null,
        },
      ],
      configFields: [],
    },
    {
      type: 'source' as NodeType,
      name: 'git_diff_handling',
      description: 'Gets the current git diff',
      category: 'Version Control',
      inputTypes: [],
      outputTypes: [
        {
          name: 'git_diff',
          description: 'The diff of the staged changes in the git repository.',
          type: 'string',
          jsonSchema: null,
        },
      ],
      configFields: [],
    },
    {
      type: 'interaction' as NodeType,
      name: 'interactive_prompt',
      description: 'Prompts the user for input',
      category: 'User Interaction',
      inputTypes: [
        // GQL response had empty array, assuming it needs a prompt input
        {
          name: 'prompt',
          description: 'Prompt message to display',
          type: 'string',
          jsonSchema: null,
        },
      ],
      outputTypes: [
        // GQL response had empty array, assuming it returns a response
        {
          name: 'response',
          description: 'User response to the prompt',
          type: 'string',
          jsonSchema: null,
        },
      ],
      configFields: [],
    },
    {
      type: 'source' as NodeType,
      name: 'load_transcript',
      description: 'Loads a transcript from a file',
      category: 'Text',
      inputTypes: [
        {
          name: 'file_path',
          description: 'Transcript file to load',
          type: 'string',
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: 'transcript',
          description: 'Full text transcript',
          type: 'string',
          jsonSchema: null,
        },
      ],
      configFields: [],
    },
    {
      type: 'flow-loop' as NodeType, // Type was flow in GQL response, assuming flow-loop based on PRD
      name: 'loop_controller',
      description: 'Controls looping over items',
      category: 'Flow Control',
      inputTypes: [
        // GQL response had empty array, assuming it needs items
        {
          name: 'items',
          description: 'Items to loop over',
          type: 'array',
          jsonSchema: null,
        },
      ],
      outputTypes: [
        // GQL response had empty array, assuming loop body/exit
        {
          name: 'loop_body',
          description: 'Executes for each item',
          type: 'unknown', // Special type for flow control?
          jsonSchema: null,
        },
        {
          name: 'loop_exit',
          description: 'Executes after loop finishes',
          type: 'unknown', // Special type for flow control?
          jsonSchema: null,
        },
      ],
      configFields: [],
    },
    {
      type: 'transform' as NodeType,
      name: 'madlibs_generator',
      description: 'Generates Mad Libs template',
      category: 'Fun',
      inputTypes: [
        // GQL had empty, assuming topic input
        {
          name: 'topic',
          description: 'Topic for Mad Libs',
          type: 'string',
          jsonSchema: null,
        },
      ],
      outputTypes: [
        // GQL had empty, assuming template output
        {
          name: 'template',
          description: 'Mad Libs template text',
          type: 'string',
          jsonSchema: null,
        },
      ],
      configFields: [],
    },
    {
      type: 'transform' as NodeType,
      name: 'madlibs_processor',
      description: 'Fills Mad Libs template',
      category: 'Fun',
      inputTypes: [
        // GQL had empty, assuming template/answers input
        {
          name: 'template',
          description: 'Mad Libs template',
          type: 'string',
          jsonSchema: null,
        },
        {
          name: 'answers',
          description: 'User answers for blanks',
          type: 'object',
          jsonSchema: null,
        },
      ],
      outputTypes: [
        // GQL had empty, assuming filled story output
        {
          name: 'filled_story',
          description: 'Completed Mad Libs story',
          type: 'string',
          jsonSchema: null,
        },
      ],
      configFields: [],
    },
    {
      type: 'transform' as NodeType,
      name: 'multi_audio_extract',
      description: 'Extracts audio from multiple videos',
      category: 'Media',
      inputTypes: [
        {
          name: 'video_files',
          description: 'List of video files to process',
          type: 'array', // Type was string in GQL, assuming array
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: 'audio_files',
          description: 'List of extracted audio files',
          type: 'array', // Type was string in GQL, assuming array
          jsonSchema: null,
        },
        {
          name: 'audio_metadata',
          description: 'Metadata about the extracted audio files',
          type: 'array', // Type was string in GQL, assuming array
          jsonSchema: null,
        },
      ],
      configFields: [],
    },
    {
      type: 'transform' as NodeType,
      name: 'multi_audio_transcribe',
      description: 'Transcribes multiple audio files',
      category: 'Media',
      inputTypes: [
        {
          name: 'audio_files',
          description: 'List of audio files to transcribe',
          type: 'array', // Type was string in GQL, assuming array
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: 'transcripts',
          description: 'List of transcription results',
          type: 'array', // Type was string in GQL, assuming array
          jsonSchema: null,
        },
        {
          name: 'metadata',
          description: 'Additional metadata about the transcription process',
          type: 'array', // Type was string in GQL, assuming array
          jsonSchema: null,
        },
      ],
      configFields: [],
    },
    {
      type: 'source' as NodeType,
      name: 'multi_feed_reader',
      description: 'Reads multiple RSS feeds',
      category: 'Web',
      inputTypes: [
        {
          name: 'feed_urls',
          description: 'List of RSS feed URLs to process',
          type: 'array', // Type was string in GQL, assuming array
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: 'feed_items',
          description: 'List of processed feed items',
          type: 'array', // Type was string in GQL, assuming array
          jsonSchema: null,
        },
        {
          name: 'text',
          description: 'Combined feed content in text format',
          type: 'string',
          jsonSchema: null,
        },
        {
          name: 'feed_metadata',
          description: 'Metadata about the feed processing',
          type: 'array', // Type was string in GQL, assuming array
          jsonSchema: null,
        },
      ],
      configFields: [],
    },
    {
      type: 'source' as NodeType,
      name: 'multi_video_download',
      description: 'Downloads multiple videos from URLs',
      category: 'Media',
      inputTypes: [
        {
          name: 'urls',
          description: 'List of video URLs to download',
          type: 'array', // Type was string in GQL, assuming array
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: 'video_files',
          description: 'List of downloaded video files',
          type: 'array', // Type was string in GQL, assuming array
          jsonSchema: null,
        },
        {
          name: 'video_metadata',
          description: 'Metadata about the downloaded videos',
          type: 'array', // Type was string in GQL, assuming array
          jsonSchema: null,
        },
      ],
      configFields: [],
    },
    {
      type: 'interaction' as NodeType, // Type was transform in GQL, assuming interaction
      name: 'nano_editor',
      description: 'Opens text in nano editor',
      category: 'User Interaction',
      inputTypes: [
        {
          name: 'text',
          description: 'Text content to edit in nano editor',
          type: 'string',
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: 'edited_text', // Output name was 'text' in GQL, clarifying
          description: 'Edited text content',
          type: 'string',
          jsonSchema: null,
        },
      ],
      configFields: [],
    },
    {
      type: 'transform' as NodeType, // Type was source in GQL, assuming transform
      name: 'pdf_to_markdown',
      description: 'Converts PDF to Markdown',
      category: 'Document',
      inputTypes: [
        {
          name: 'file_path',
          description: 'Path to PDF file',
          type: 'string',
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: 'markdown_text',
          description: 'Extracted text in Markdown format',
          type: 'string',
          jsonSchema: null,
        },
        {
          name: 'document_metadata',
          description: 'Metadata about the PDF document',
          type: 'object', // Type was string in GQL, assuming object
          jsonSchema: null,
        },
      ],
      configFields: [
        // Adding config field from original hardcoded data
        {
          name: 'preserve_tables',
          description: 'Attempt to preserve tables',
          type: 'boolean',
          required: false,
          default: true,
        },
      ],
    },
    {
      type: 'transform' as NodeType,
      name: 'text_categorizer',
      description: 'Categorizes text content',
      category: 'Text Analysis',
      inputTypes: [
        {
          name: 'text',
          description: 'Text content to categorize',
          type: 'string',
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: 'categories',
          description: 'List of identified categories',
          type: 'array', // Type was string in GQL, assuming array
          jsonSchema: null,
        },
        {
          name: 'confidence_scores',
          description: 'Dictionary mapping categories to confidence scores',
          type: 'object', // Type was string in GQL, assuming object
          jsonSchema: null,
        },
      ],
      configFields: [],
    },
    {
      type: 'transform' as NodeType,
      name: 'transcripts_merge',
      description: 'Merges multiple transcripts',
      category: 'Text',
      inputTypes: [
        {
          name: 'transcripts',
          description: 'List of transcripts to merge',
          type: 'array', // Type was string in GQL, assuming array
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: 'merge_metadata',
          description: 'Information about the merge operation',
          type: 'object', // Type was string in GQL, assuming object
          jsonSchema: null,
        },
        {
          name: 'transcript',
          description: 'Combined transcript text',
          type: 'string',
          jsonSchema: null,
        },
      ],
      configFields: [],
    },
    {
      type: 'transform' as NodeType,
      name: 'vector_store',
      description: 'Stores text in vector database',
      category: 'Data',
      inputTypes: [
        // GQL had multiple options, keeping 'text_content' from original
        {
          name: 'text_content',
          description: 'Text content to vectorize',
          type: 'string',
          jsonSchema: null,
        },
      ],
      outputTypes: [
        // GQL had multiple options, keeping original ones + metadata
        {
          name: 'collection_reference', // Renamed from GQL for clarity
          description: 'Reference to the vector store collection',
          type: 'string',
          jsonSchema: null,
        },
        {
          name: 'metadata',
          description: 'Metadata about the vectorization process (counts, etc.)',
          type: 'object', // Added based on original data
          jsonSchema: null,
        },
      ],
      configFields: [
        // Adding config field from original hardcoded data
        {
          name: 'chunk_size',
          description: 'Size of text chunks',
          type: 'number',
          required: false,
          default: 512,
        },
      ],
    },
    {
      type: 'source' as NodeType,
      name: 'video_download',
      description: 'Downloads a video from URL',
      category: 'Media',
      inputTypes: [
        {
          name: 'video_url',
          description: 'Single video URL to process',
          type: 'string',
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: 'video_path', // Output name was 'video_file' in GQL, using original name
          description: 'Path to downloaded video file',
          type: 'string',
          jsonSchema: null,
        },
        {
          name: 'video_metadata',
          description: 'Metadata about the downloaded video',
          type: 'object', // Type was string in GQL, assuming object
          jsonSchema: null,
        },
      ],
      configFields: [],
    },
    {
      type: 'source' as NodeType,
      name: 'video_open',
      description: 'Loads video from local file',
      category: 'Media',
      inputTypes: [
        {
          name: 'file_path',
          description: 'Path to local video file',
          type: 'string',
          jsonSchema: null,
        },
      ],
      outputTypes: [
        // GQL had audio_file, video_file, keeping original video_path
        {
          name: 'video_path', // Using original name
          description: 'Path to the video file',
          type: 'string',
          jsonSchema: null,
        },
        {
          name: 'video_metadata',
          description: 'Metadata about the video file',
          type: 'object', // Type was string in GQL, assuming object
          jsonSchema: null,
        },
      ],
      configFields: [],
    },
    {
      type: 'source' as NodeType,
      name: 'web_scrape',
      description: 'Scrapes content from a web page',
      category: 'Web',
      inputTypes: [
        {
          name: 'url', // Input name was 'web_url' in GQL, using original name
          description: 'URL of a webpage to process',
          type: 'string',
          jsonSchema: null,
        },
      ],
      outputTypes: [
        {
          name: 'metadata',
          description: 'Metadata about the scraped webpage',
          type: 'object', // Type was string in GQL, assuming object
          jsonSchema: null,
        },
        {
          name: 'content', // Output name was 'transcript' in GQL, using original name
          description: 'Processed text content extracted from the webpage',
          type: 'string',
          jsonSchema: null,
        },
      ],
      configFields: [],
    },
  ] as Plugin[],
};

/*
Note: There were several discrepancies between the original hardcoded data
and the GraphQL response structure/types (e.g., `type` field values,
input/output names, data types like string vs. array/boolean/object, missing fields).
I've prioritized keeping the structure closer to the original hardcoded data
and the implied types from the `src/types.ts` file for consistency within the frontend application,
adding comments where significant assumptions were made.
You might need to adjust the GraphQL schema/resolvers or the frontend types/logic
to ensure perfect alignment between the backend and frontend.
*/
