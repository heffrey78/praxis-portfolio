Below is a comprehensive reference of the API endpoints defined in **`backend/app.py`**. Each section lists:

1. **HTTP Method & Endpoint**  
2. **Purpose / Description**  
3. **Request Format** (query parameters, path parameters, JSON or form data properties)  
4. **Response Format** (object schema, success and error outcomes)  
5. **Relevant Source Code References**  

All code references/citations point to **`backend/app.py`** in your repository (the main Flask application). Where possible, function names are given to help locate the relevant sections of code.

---

## 1. **POST** `/api/youtube/process`
**Purpose**  
- Starts asynchronous processing of a YouTube (or YouTube-like) video.  
- Returns a unique `task_id` to track processing status.

**Request Format**  
- **Content-Type:** `multipart/form-data`  
- **Form Fields:**
  - `url`: (string) The YouTube or AVCT video URL.  
  - `options`: (JSON string, optional) A JSON object of additional processing options. Example:
    ```json
    {
      "model": "gpt-4o",
      "whisper_model": "base",
      "chapters": true,
      "transcriptSummary": true
    }
    ```
  - If `options` is omitted, defaults are used.

**Response Format**  
- **Status**: `200 OK` on success  
- **Body** (JSON):
  ```json
  {
    "task_id": "<uuid>"
  }
  ```
  - `task_id` – A UUID string identifying the new task.

**Error Cases**  
- **`400 Bad Request`** if `url` is missing or form data is absent.  
- **`500 Internal Server Error`** if any server-side failure occurs.

**Source References**  
- *Function:* `process_youtube()`  
- *File:* **`backend/app.py`**, search for `@app.route('/api/youtube/process', methods=['POST'])`

---

## 2. **GET** `/api/tasks/<task_id>`
**Purpose**  
- Checks the status (e.g., `pending`, `processing`, `completed`, `failed`) of an asynchronous task.

**Path Parameter**  
- `task_id`: (string) The UUID returned by the previous `/api/youtube/process` or `/api/scrape` calls.

**Response Format**  
- **Status**: `200 OK`  
- **Body** (JSON):
  ```json
  {
    "id": "<task_id>",
    "status": "pending|processing|completed|failed",
    "progress": 0.0,
    "error": null | "<error_message>",
    "result": { /* depends on the completed task */ }
  }
  ```
  - `status` can be `pending`, `processing`, `completed`, or `failed`.
  - `progress` is a float from `0.0` to `1.0`.
  - `error` is non-null only if `status` is `failed`.
  - `result` may hold processing output if `status` == `completed`.

**Error Cases**  
- **`404 Not Found`** if the `task_id` does not exist.

**Source References**  
- *Function:* `get_task_status(task_id)`  
- *File:* **`backend/app.py`**, search for `@app.route('/api/tasks/<task_id>', methods=['GET'])`

---

## 3. **GET** `/api/models`
**Purpose**  
- Returns a list of available AI models (Whisper, OpenAI, Ollama, etc.).

**Response Format**  
- **Status**: `200 OK`  
- **Body** (JSON array):
  ```json
  [
    {
      "id": "tiny",
      "name": "Whisper Tiny",
      "provider": "whisper"
    },
    {
      "id": "base",
      "name": "Whisper Base",
      "provider": "whisper"
    },
    ...
    {
      "id": "gpt-4o",
      "name": "GPT-4o",
      "provider": "openai"
    },
    {
      "id": "llama3.1",
      "name": "llama3.1",
      "provider": "ollama"
    }
  ]
  ```

**Error Cases**  
- **`500 Internal Server Error`** if models cannot be retrieved or no models are available.

**Source References**  
- *Function:* `get_models()`  
- *File:* **`backend/app.py`**, search for `@app.route('/api/models', methods=['GET'])`

---

## 4. **GET** `/api/download/<path:filename>`
**Purpose**  
- Downloads a file from the server’s `downloads` folder.

**Path Parameter**  
- `filename`: Path-like string relative to `backend/downloads`.  
  - Typically returned by other endpoints as a `download_url`.

**Response Format**  
- **Binary file** or text file streaming to the client.

**Error Cases**  
- **`404 Not Found`** if the file does not exist.
- **`400 Bad Request`** if the path is a directory, not a file.
- **`500 Internal Server Error`** on server failure.

**Source References**  
- *Function:* `download_file(filename)`  
- *File:* **`backend/app.py`**, search for `@app.route('/api/download/<path:filename>')`

---

## 5. **GET** `/api/processed`
**Purpose**  
- Lists all processed folders and their known files (transcripts, summaries, etc.).

**Response Format**  
- **Status**: `200 OK`  
- **Body** (JSON array):
  ```json
  [
    {
      "name": "<folder_name>",
      "files": {
        "transcript_path": "/api/download/<folder_name>/transcript.txt",
        "summary_path": "/api/download/<folder_name>/transcript_summary.txt",
        "chapters_path": "/api/download/<folder_name>/chapters.json",
        "chapter_summaries_path": "/api/download/<folder_name>/chapter_summaries.json",
        "metadata_path": "/api/download/<folder_name>/video_metadata.json",
        "screenshots_metadata": "/api/download/<folder_name>/screenshots.json"
      },
      "title": "<video_title_or_folder_name>",
      "lastModified": 1691660951000  // example, in milliseconds
    },
    ...
  ]
  ```

**Error Cases**  
- **`500 Internal Server Error`** on server failure or unreadable directory.

**Source References**  
- *Function:* `list_processed()`  
- *File:* **`backend/app.py`**, search for `@app.route('/api/processed', methods=['GET'])`

---

## 6. **POST** `/api/audio/process`
**Purpose**  
- Processes an audio file (local upload) with specified options (e.g., transcription, summarization).

**Request Format**  
- **Content-Type:** `multipart/form-data`  
- **Form Fields:**
  - `audio_file`: (File) The audio file uploaded.
  - `options`: (JSON string, optional) Similar structure to video processing options:
    ```json
    {
      "model": "gpt-4o",
      "whisper_model": "small",
      "transcriptSummary": true,
      "chapters": false
    }
    ```

**Response Format**  
- **Status**: `200 OK`  
- **Body** (JSON):
  ```json
  {
    "name": "<relative_folder>",
    "transcript_path": "/api/download/...",
    "chapters_path": "/api/download/...",
    "summary_path": "...",
    ...
  }
  ```
  - The object keys vary depending on what was actually processed and saved.

**Error Cases**  
- **`400 Bad Request`** if the file is not provided or has an empty filename.
- **`500 Internal Server Error`** if processing fails or the OpenAI key is not configured.

**Source References**  
- *Function:* `process_audio()`  
- *File:* **`backend/app.py`**, search for `@app.route('/api/audio/process', methods=['POST'])`

---

## 7. **DELETE** `/api/processed/<path:folder_name>`  
   **(also** `OPTIONS` **method allowed)**
**Purpose**  
- Deletes a processed folder and its contents.  
- Typically used for cleanup.

**Path Parameter**  
- `folder_name`: The folder (under `backend/downloads`) to delete.

**Response Format**  
- **Status**: `200 OK`  
- **Body** (JSON):
  ```json
  {
    "message": "Folder deleted successfully"
  }
  ```

**Error Cases**  
- **`404 Not Found`** if folder does not exist.
- **`400 Bad Request`** if the path is not a directory.
- **`500 Internal Server Error`** on server failure.

**Source References**  
- *Function:* `delete_processed_folder(folder_name)`  
- *File:* **`backend/app.py`**, search for `@app.route('/api/processed/<path:folder_name>', methods=['DELETE', 'OPTIONS'])`

---

## 8. **GET** `/api/test`  
   **(also** `OPTIONS` **method allowed)**
**Purpose**  
- Simple test endpoint to confirm the backend is alive and reachable.

**Response Format**  
- **Status**: `200 OK`  
- **Body**:
  ```json
  {
    "status": "ok",
    "message": "Backend is running"
  }
  ```

**Source References**  
- *Function:* `test_connection()`  
- *File:* **`backend/app.py`**, search for `@app.route('/api/test', methods=['GET', 'OPTIONS'])`

---

## 9. **POST** `/api/chat`
**Purpose**  
- Runs a Retrieval-Augmented Generation (RAG)-style chat.  
- Uses previously generated embeddings to find relevant content, then queries an LLM to answer a user’s question.

**Request Format**  
- **Content-Type:** `application/json`  
- **Body** (JSON):
  ```json
  {
    "query": "What is the main point of the last section?",
    "folder_path": "<relative_folder_name>",
    "history": [
      {
        "user": "What is the summary?",
        "assistant": "It's about AI usage..."
      }
    ]
  }
  ```
  - `query`: The user question.  
  - `folder_path`: The name (relative to `backend/downloads`) that holds the processed content and embeddings.  
  - `history`: (optional) An array of past user/assistant messages to maintain conversation context.

**Response Format**  
- **Status**: `200 OK`  
- **Body** (JSON):
  ```json
  {
    "response": "Here is the requested information ...",
    "citations": [
      {
        "text": "Content from the transcript or summary ...",
        "timestamp": "[0:02:15.000000]",
        "similarity": 0.85123
      },
      ...
    ]
  }
  ```

**Error Cases**  
- **`400 Bad Request`** if `query` or `folder_path` is missing.
- **`404 Not Found`** if the folder does not exist.
- **`500 Internal Server Error`** if embeddings are missing or generation fails.

**Source References**  
- *Function:* `chat()`  
- *File:* **`backend/app.py`**, search for `@app.route('/api/chat', methods=['POST'])`

---

## 10. **POST** `/api/generate-embeddings/<path:folder_name>`  
   **(also** `OPTIONS` **method allowed)**
**Purpose**  
- Generates embeddings for a processed folder if not already present (or to re-generate).

**Path Parameter**  
- `folder_name`: The folder (under `backend/downloads`) containing processed content (e.g., transcripts).

**Response Format**  
- **Status**: `200 OK`  
- **Body** (JSON):
  ```json
  {
    "status": "success",
    "num_chunks": 38
  }
  ```
  - `num_chunks` indicates how many text chunks were embedded.

**Error Cases**  
- **`404 Not Found`** if the folder does not exist.
- **`500 Internal Server Error`** if something else fails.

**Source References**  
- *Function:* `generate_embeddings(folder_name)`  
- *File:* **`backend/app.py`**, search for `@app.route('/api/generate-embeddings/<path:folder_name>', methods=['POST', 'OPTIONS'])`

---

## 11. **GET** `/api/download/<path:folder_name>/combined.pdf`
**Purpose**  
- Dynamically generates a combined PDF containing all transcripts, summaries, chapters, etc.

**Path Parameter**  
- `folder_name`: The folder (under `backend/downloads`) for which to generate a PDF.

**Response Format**  
- **Status**: `200 OK`  
- **Content**: PDF binary data.

**Error Cases**  
- **`404 Not Found`** if the folder does not exist.
- **`400 Bad Request`** if the path is not a directory.
- **`500 Internal Server Error`** if PDF generation fails.

**Source References**  
- *Function:* `generate_combined_pdf(folder_name)`  
- *File:* **`backend/app.py`**, search for `@app.route('/api/download/<path:folder_name>/combined.pdf', methods=['GET'])`

---

## 12. **POST** `/api/generate-qa/<path:folder_name>`  
   **(also** `OPTIONS` **method allowed)**
**Purpose**  
- Generates Q&A pairs (quiz questions and answers) based on transcripts and chapters of a processed folder.

**Path Parameter**  
- `folder_name`: The folder (under `backend/downloads`) containing a `chapters.json`.

**Response Format**  
- **Status**: `200 OK`  
- **Body** (JSON array):
  ```json
  [
    {
      "type": "MULTIPLE_CHOICE",
      "question": "What is the main theme?",
      "chapter_title": "Introduction",
      "options": [
        {
          "answer": "Option A text",
          "isCorrect": true,
          "explanation": "Reasoning..."
        },
        ...
      ]
    },
    {
      "type": "FREE_RESPONSE",
      "question": "Explain the concept of X?",
      "chapter_title": "Chapter 2",
      "expectedAnswer": "Key points..."
    },
    ...
  ]
  ```

**Error Cases**  
- **`404 Not Found`** if folder or `chapters.json` is missing.
- **`500 Internal Server Error`** if Q&A generation fails or API key is missing.

**Source References**  
- *Function:* `generate_qa(folder_name)`  
- *File:* **`backend/app.py`**, search for `@app.route('/api/generate-qa/<path:folder_name>', methods=['POST', 'OPTIONS'])`

---

## 13. **POST** `/api/evaluate-answer`
**Purpose**  
- Evaluates a user’s free-response answer against an expected answer using an LLM.  
- Intended for providing feedback / grading in a quiz context.

**Request Format**  
- **Content-Type:** `application/json`  
- **Body** (JSON):
  ```json
  {
    "question": "Explain how embeddings work?",
    "user_answer": "They represent texts as vectors ...",
    "expected_answer": "They transform tokens to numeric vectors..."
  }
  ```

**Response Format**  
- **Status**: `200 OK`  
- **Body** (JSON):
  ```json
  {
    "score": 85,
    "feedback": "Your explanation was good ...",
    "is_correct": true
  }
  ```
  - `score`: an integer 0–100  
  - `feedback`: LLM-provided text feedback  
  - `is_correct`: boolean, `true` if `score >= 70` by default

**Error Cases**  
- **`400 Bad Request`** if missing any required fields (`question`, `user_answer`, `expected_answer`).  
- **`500 Internal Server Error`** if evaluation fails or the OpenAI API key is not configured.

**Source References**  
- *Function:* `evaluate_answer()`  
- *File:* **`backend/app.py`**, search for `@app.route('/api/evaluate-answer', methods=['POST'])`

---

## 14. **POST** `/api/scrape`
**Purpose**  
- Starts asynchronous scraping of a URL (e.g., a webpage).  
- Returns a `task_id` to track status via `/api/tasks/<task_id>`.

**Request Format**  
- **Content-Type:** `multipart/form-data` or `application/x-www-form-urlencoded` (as code checks `request.form`).  
- **Form Fields:**
  - `url`: (string) The web page URL to scrape.
  - `options`: (JSON string, optional) Additional processing instructions, same shape as other “options”.

**Response Format**  
- **Status**: `202 Accepted`  
- **Body** (JSON):
  ```json
  {
    "task_id": "<uuid>"
  }
  ```
  - Asynchronous task ID. Check status with `GET /api/tasks/<task_id>`.

**Error Cases**  
- **`400 Bad Request`** if `url` is missing.  
- **`500 Internal Server Error`** if environment issues (OpenAI key missing, etc.) or scraping fails.

**Source References**  
- *Function:* `scrape_url()`  
- *File:* **`backend/app.py`**, search for `@app.route('/api/scrape', methods=['POST'])`

---

# Summary of Expected Objects

Many endpoints return a JSON object with top-level keys like:

- **`error`**: error message if any.  
- **`result`** / **`results`**: an object with processing data.  
- **`task_id`**: a UUID for async tasks.  
- **`transcript_path`**, **`summary_path`**, **`chapters_path`**, **`metadata_path`**, etc.: file download URLs or paths.  
- **`status`**: in tasks, or for success/fail indicators.  
- **`citations`**: array of text snippet references with timestamps (in RAG-based endpoints).

Depending on which options are enabled (`chapters`, `transcriptSummary`, etc.), the result object or array can include different sets of keys.

---

# Relevant Source Files

- **`backend/app.py`**: Primary Flask server with all endpoints.  
- **`backend/task_queue.py`**: Task queue logic (stores tasks, statuses).  
- **`src/avct/processors/*.py`**: Classes for audio/video/web processing.  
- **`src/avct/core/*.py`**: Core pipeline, AI client interfaces, resilience, pipeline context.  

For deeper implementation details, see the docstrings in each function within `app.py` and the relevant processor files.

---

**Citations**

- **`app.py`**: All endpoint definitions are located in this file:
  - `process_youtube()`  
  - `get_task_status()`  
  - `get_models()`  
  - `download_file()`  
  - `list_processed()`  
  - `process_audio()`  
  - `delete_processed_folder()`  
  - `test_connection()`  
  - `chat()`  
  - `generate_embeddings()`  
  - `generate_combined_pdf()`  
  - `generate_qa()`  
  - `evaluate_answer()`  
  - `process_scrape_task()`  
  - `scrape_url()`  

These function names match the route decorators shown above.