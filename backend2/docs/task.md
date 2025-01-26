Below is a description of a task that needs to be completed.

---

Below is a **step‐by‐step guide** to extending the AVCT system so that **multiple videos** or **multiple web URLs** can be processed *in one pipeline run*, culminating in **combined** artifacts (e.g., a unified transcript, overview, Q&A). The solution draws on the **development guidelines** you already have (see `development.md`) and uses the existing DAG/plugin architecture. 

---
## High-Level Overview

1. **New Pipeline Parameter**  
   - Instead of a single `video_url` or `url`, define a *list* parameter (e.g., `video_urls` or `web_urls`).  
   - The pipeline can then handle *N* items in a single run.

2. **Looping or Aggregation Approach**  
   - Two main strategies for dealing with multiple items:
     1. **"Loop in a Single Plugin"**: Write a *multi-* plugin that iterates through each URL internally, producing partial outputs, then merges them.
     2. **"Sub-Pipeline with Aggregation Step"**: Dynamically spawn steps (or do repeated steps) for each item, then have a final aggregator plugin merge results.

3. **Merged Artifacts**  
   - After partial results are generated (e.g., transcripts for each item), use a new aggregator plugin or function to unify them into a single transcript, a single overview, etc.

4. **Keep Simplicity**  
   - We want to ensure code remains easy to reason about, so we'll follow your existing guidelines:
     - **Functional approach** with "pure function + small plugin class"
     - **No** complicated sub-DAG expansions if we can help it
     - Keep aggregator logic in a separate plugin or step

---

## Example Workflow (Multi-Video)

Below is one *possible* approach for **multiple video URLs** in a single pipeline:

**1. Pipeline Parameter**  
```yaml
params:
  - name: video_urls
    type: string   # or "list" if we add a new param type
    required: true
    description: "List of YouTube video URLs, separated by commas or passed as a JSON array"
```

**2. Single Step that Handles Multiple**  
- Create a plugin named `multi_video_download` that:  
  1. Reads `video_urls` from `context`.  
  2. Loops over them, downloading each video to a subfolder or with a naming pattern.  
  3. Stores each downloaded path in an *array* in `context["video_paths"]`.  

**3. Downstream Steps**  
- We can then have a *second plugin* `multi_audio_extract` that loops over all `video_paths`, extracting audio into `audio_paths`.  
- Similarly, a `multi_transcribe` plugin merges transcripts into a single final transcript.  

**4. Aggregation**  
- After we have N partial transcripts, we unify them in a single aggregator plugin (e.g., `merge_transcripts`):
  - Takes the array of partial transcripts (or transcript text)  
  - Concatenates or merges them  
  - Saves the single combined transcript to `context["combined_transcript"]`.

**5. Summaries / QA**  
- Finally, run the standard `content_summarize`, `content_overview`, `content_qa`, **but** point them to `combined_transcript` as their input.  

**6. Artifacts**  
- Each "sub transcript" can be saved to a subdirectory for traceability, while the aggregator writes a "combined" version at the top level.  
- The aggregator can produce a final `combined_overview.json`, `combined_qa_pairs.json`, etc.

### Potential Pipeline Steps (for multi-video)
```yaml
steps:
  - name: multi_download
    plugin: multi_video_download
    depends_on: []
    fail_on_error: true

  - name: multi_extract
    plugin: multi_audio_extract
    depends_on: [multi_download]
    fail_on_error: true

  - name: multi_transcribe
    plugin: multi_audio_transcribe
    depends_on: [multi_extract]
    fail_on_error: true

  - name: merge_transcripts
    plugin: transcripts_merge
    depends_on: [multi_transcribe]
    fail_on_error: false

  - name: summarize
    plugin: content_summarize
    depends_on: [merge_transcripts]
    fail_on_error: false

  - name: overview
    plugin: content_overview
    depends_on: [merge_transcripts]
    fail_on_error: false

  - name: chapters
    plugin: chapter_detect
    depends_on: [merge_transcripts]
    fail_on_error: false

  - name: qa
    plugin: content_qa
    depends_on: [chapters]
    fail_on_error: false
```

---

## Deep Dive: Code Changes

Below are the **key modifications** and **sample code** you'd introduce. The approach is consistent with the **"Functional + PluginBase" style from `development.md`.

### 1. Expand Pipeline Parameter Handling

**File**: `avct/core/pipeline_definition.py` (or `cli.py` depending on your param parsing logic)

- If you want to treat `video_urls` as a *list*, you might add a new param type `"list"` or parse a CSV/JSON string:
  
  ```python
  def parse_param_value(value: str, param_type: str) -> Any:
      if param_type == "list":
          # Example approach: assume user passes a comma-separated string
          return [item.strip() for item in value.split(",")]
      # existing logic for string, integer, boolean...
  ```

- Or you can *still* store it as a string and parse inside the plugin, but a direct list type is cleaner.

### 2. Create "Multi" Plugins

#### 2.1 Multi-Video Download Plugin

<details>
<summary><em>multi_video_download.py (example partial code)</em></summary>

```python
from avct.plugins.plugin_base import PluginBase
from avct.core.context import AVCTContext
import os, json
import yt_dlp

class MultiVideoDownloadPlugin(PluginBase):
    """
    This plugin handles multiple video URLs in one step.
    Requirements:
      - video_urls: list of video URLs
    Outputs:
      - video_paths: list of local file paths to downloaded videos
    """

    requirements = ["video_urls"]
    outputs = ["video_paths"]

    async def run(self, context: AVCTContext) -> None:
        self.validate_requirements(context)
        
        # get the list of URLs
        urls = context["video_urls"]
        if isinstance(urls, str):
            # fallback parse if user passed a string
            urls = [u.strip() for u in urls.split(",")]
        
        video_paths = []
        for i, url in enumerate(urls):
            output_path = os.path.join(context.artifacts_dir, f"video_{i}.mp4")
            ydl_opts = {
                'format': 'best',
                'outtmpl': output_path,
                'quiet': True
            }
            try:
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    info = ydl.extract_info(url, download=True)
                video_paths.append(output_path)
            except Exception as e:
                self.logger.error(f"Failed to download {url}: {str(e)}")
                # optionally raise or continue
                raise
            
        context["video_paths"] = video_paths
        # Optionally save metadata or an index file
        context.save_artifact("multi_video_metadata.json",
            json.dumps({"downloaded_videos": video_paths}, indent=2)
        )
```
</details>

- **Notes**:
  - We store an array of downloaded paths in `context["video_paths"]`.
  - This plugin is basically the "loop" for multiple URLs.

#### 2.2 Multi-Audio Extract Plugin

<details>
<summary><em>multi_audio_extract.py (example partial code)</em></summary>

```python
from avct.plugins.plugin_base import PluginBase
from avct.core.context import AVCTContext
import os, json
import subprocess

class MultiAudioExtractPlugin(PluginBase):
    """
    Iterates over the array of video_paths, extracts audio from each,
    and populates an 'audio_paths' array.
    """
    requirements = ["video_paths"]
    outputs = ["audio_paths"]

    async def run(self, context: AVCTContext) -> None:
        self.validate_requirements(context)

        video_paths = context["video_paths"]
        audio_paths = []
        
        for i, vp in enumerate(video_paths):
            audio_out = os.path.join(context.artifacts_dir, f"audio_{i}.mp3")
            # ffmpeg call
            try:
                subprocess.run(
                    ["ffmpeg", "-i", vp, "-vn", "-acodec", "mp3", "-y", audio_out],
                    check=True, capture_output=True
                )
                audio_paths.append(audio_out)
            except subprocess.CalledProcessError as e:
                self.logger.error(f"FFmpeg error: {e.stderr}")
                raise

        context["audio_paths"] = audio_paths
        context.save_artifact("multi_audio_metadata.json",
            json.dumps({"audios": audio_paths}, indent=2)
        )
```
</details>

#### 2.3 Multi-Transcribe Plugin

<details>
<summary><em>multi_audio_transcribe.py (example partial code)</em></summary>

```python
from avct.plugins.plugin_base import PluginBase
from avct.core.context import AVCTContext
import whisper
import os, json

class MultiAudioTranscribePlugin(PluginBase):
    """
    Transcribes each audio file individually, generating partial transcripts,
    then stores them in 'partial_transcripts' or merges them if desired.
    """
    requirements = ["audio_paths"]
    outputs = ["partial_transcripts"]  # or directly "combined_transcript"

    async def run(self, context: AVCTContext) -> None:
        self.validate_requirements(context)
        
        audio_paths = context["audio_paths"]
        partial_results = []
        
        model = whisper.load_model("base")  # or from config
        for i, audio_file in enumerate(audio_paths):
            result = model.transcribe(audio_file)
            text = result["text"]
            transcript_path = os.path.join(context.artifacts_dir, f"transcript_{i}.txt")
            with open(transcript_path, "w") as f:
                f.write(text)
            partial_results.append({
                "audio_file": audio_file,
                "text": text,
                "transcript_path": transcript_path
            })
        
        context["partial_transcripts"] = partial_results
        # Optionally do early merge here or let aggregator handle it
        context.save_artifact("partial_transcripts.json", json.dumps(partial_results, indent=2))
```
</details>

- We could do the "merge" inside this plugin, or do it in a separate aggregator. 
- Following the "keep it simple" approach, a separate aggregator plugin is *cleaner*.

#### 2.4 Merge Transcripts Plugin

<details>
<summary><em>transcripts_merge.py (example partial code)</em></summary>

```python
from avct.plugins.plugin_base import PluginBase
from avct.core.context import AVCTContext
import json
import os

def merge_texts(partials):
    # simple functional approach:
    return "\n\n".join([p["text"] for p in partials])

class TranscriptsMergePlugin(PluginBase):
    """
    Aggregates multiple partial transcripts into a single 'combined_transcript'
    for downstream summarize/overview QA steps.
    """
    requirements = ["partial_transcripts"]
    outputs = ["combined_transcript"]

    async def run(self, context: AVCTContext) -> None:
        self.validate_requirements(context)
        
        partials = context["partial_transcripts"]
        combined = merge_texts(partials)
        
        # Save final
        merged_path = os.path.join(context.artifacts_dir, "combined_transcript.txt")
        with open(merged_path, "w", encoding="utf-8") as f:
            f.write(combined)
        
        context["combined_transcript"] = combined
        # for convenience, might also store a path
        context["combined_transcript_path"] = merged_path
```
</details>

#### 2.5 Summaries, Overviews, QA

- You can reuse the **existing** `content_summarize`, `content_overview`, `content_qa` plugins, but *point them* at the `combined_transcript`.
- So in your pipeline definition, make them depend on `merge_transcripts`, and let them read from `context["combined_transcript"]`.

---

### 3. Pipeline Definition Changes

Example **multi-video** pipeline definition (`pipelines/youtube_multi.yaml`):
```yaml
id: youtube_multi
name: "Multi-Video Pipeline"
description: "Download, extract, transcribe multiple YouTube videos, then combine"

params:
  - name: video_urls
    required: true
    type: list  # or string and parse inside plugin
    description: "Comma-separated or JSON list of YouTube URLs"

steps:
  - name: multi_download
    plugin: multi_video_download
    depends_on: []
    fail_on_error: true

  - name: multi_extract
    plugin: multi_audio_extract
    depends_on: [multi_download]
    fail_on_error: true

  - name: multi_transcribe
    plugin: multi_audio_transcribe
    depends_on: [multi_extract]
    fail_on_error: true

  - name: merge_transcripts
    plugin: transcripts_merge
    depends_on: [multi_transcribe]
    fail_on_error: false

  - name: summarize
    plugin: content_summarize
    depends_on: [merge_transcripts]
    fail_on_error: false

  - name: overview
    plugin: content_overview
    depends_on: [merge_transcripts]
    fail_on_error: false

  - name: chapters
    plugin: chapter_detect
    depends_on: [merge_transcripts]
    fail_on_error: false

  - name: qa
    plugin: content_qa
    depends_on: [chapters]
    fail_on_error: false
```

This pipeline:
- Relies on the new "multi_" plugins plus a final aggregator.
- Then uses standard transformations (summarize, overview, etc.) on the combined transcript.

---

## Multiple Web URLs: Same Pattern

- If you want to handle multiple web pages, the approach is identical:
  1. A `multi_web_scrape` plugin that loops over `context["web_urls"]`, saves partial transcripts.  
  2. An aggregator plugin merges them.  
  3. Summaries, QA, etc. run on the merged content.

---

## Keeping Code Simple

Following the guidelines in `development.md`:

1. **Functional logic**: Each plugin has a small "pure function" for the core logic (e.g., merge text). The plugin class just orchestrates reading from context and writing back.
2. **Small, single-purpose classes**:  
   - `multi_video_download` does *only* downloads, no extraneous logic  
   - `multi_audio_extract` does *only* audio extraction  
3. **Context keys**: Use consistent naming (e.g., "partial_transcripts" → "combined_transcript").
4. **Artifacts**:  
   - If you want *both* individual transcripts and the combined final, store each partial transcript as `transcript_{i}.txt`, then aggregator merges them into `combined_transcript.txt`.

---

## Detailed Checklist

1. **Parameter Parsing**  
   - If you want a new param type `list`, add the logic in `cli.py` → `parse_param_value()`.  
   - Or parse inside the plugin from a CSV string.

2. **Add New Plugins**  
   - `multi_video_download.py`  
   - `multi_audio_extract.py`  
   - `multi_audio_transcribe.py`  
   - `transcripts_merge.py`  
   - (Similarly for web scraping if you do `multi_web_scrape.py`)

3. **Register Plugins**  
   - In `step_registry.py` (or rely on `PluginDiscovery` automatically finding them if they're in the `plugins` folder).  
   - Example:
     ```python
     # step_registry.py
     from .source.multi_video_download import MultiVideoDownloadPlugin
     PLUGINS = {
       "multi_video_download": MultiVideoDownloadPlugin,
       # ...
     }
     ```
   
4. **Create a new pipeline** (`pipelines/youtube_multi.yaml`)  
   - Or adapt an existing pipeline by adding new steps.  
   - Reference these new "multi" plugins.

5. **Test**  
   - Use a short list of 2 or 3 YouTube URLs.  
   - Confirm that you get partial transcripts for each, plus a final combined transcript, plus combined summarization.

6. **Optional**: 
   - If you want advanced logic (like generating a separate summary for each video, then an aggregator that merges summaries), you can do that with a second aggregator plugin. 
   - For example, `summaries_merge.py` that merges partial summaries.  

---

## Example Commands

```bash
# Example usage with new pipeline:
avct pipeline youtube_multi \
  --video_urls="https://www.youtube.com/watch?v=abc, https://www.youtube.com/watch?v=def"
```

- This runs the pipeline `youtube_multi.yaml` with the list of two URLs. 
- The orchestrator will produce a single `combined_transcript.txt`, `summary.txt`, etc., in the artifact folder.

---

## Final Thoughts

This **multi-item approach** aligns well with your existing code style:

1. **Minimal changes** to the core orchestrator or pipeline logic—just define new plugins that can handle arrays.  
2. **Functional aggregator** step keeps merging logic clean.  
3. **Simplicity**: We avoid complicated sub-DAG expansions or repeated step duplication. Instead, each "multi" plugin loops internally.

**Result**: You can handle multiple videos (or web pages) in a single pipeline run, producing combined final outputs in a straightforward, maintainable, and test-friendly way.



Below is a **more granular, incremental approach** to implementing multi-item processing (for multiple videos or multiple web pages) in AVCT. Each step is **testable** on its own. This breakdown identifies:

1. **Which new files** to create (e.g., `multi_video_download.py`)
2. **Which existing files** to modify (e.g., `cli.py`, `step_registry.py`)
3. **The minimal code changes** in each file

---

# Incremental Implementation Plan

## Step 0: Preparation & Project Layout

**Summary**  
- Make sure your local dev environment is set up and you can run existing pipelines successfully.  
- Create a feature branch for the multi-item feature.

**Testing**  
- Verify existing pipelines (like `youtube_basic`) still work:  
  ```bash
  avct pipeline youtube_basic --video_url="https://www.youtube.com/watch?v=EXAMPLE"
  ```
- Confirm you have passing tests:
  ```bash
  poetry run pytest
  ```

---

## Step 1: Add a New Parameter Type `"list"` (Optional)

**Goal**: Allow pipeline params to be typed as `list`, so multi URLs can be specified easily.

1. **File**: `avct/cli.py` (or `avct/core/cli.py` if you separated them)
2. **Function**: `parse_param_value(value: str, param_type: str) -> Any`
3. **Change**: Add handling for the `"list"` type

<details>
<summary><em>Example diff</em></summary>

```diff
--- a/avct/cli.py
+++ b/avct/cli.py
@@ -150,6 +150,14 @@ def parse_param_value(value: str, param_type: str) -> Any:
     if param_type == "string":
         return value
     elif param_type == "integer":
         return int(value)
     elif param_type == "boolean":
         return value.lower() in ("true", "1", "yes", "y")
+    elif param_type == "list":
+        # Simple approach: assume user passes comma-separated values
+        items = [part.strip() for part in value.split(",")]
+        return items
     else:
         return value
```
</details>

**Testing**  
- **Unit test** the function directly:
  ```python
  assert parse_param_value("a, b, c", "list") == ["a", "b", "c"]
  assert parse_param_value("only_one", "list") == ["only_one"]
  ```

If you prefer not to add a new param type, you can parse in the plugin. (But the above approach is more general.)

---

## Step 2: Create a Pipeline Definition for Multi-Item Processing

**Goal**: Introduce a new pipeline YAML (e.g., `youtube_multi.yaml`) that expects a list param (`video_urls` or `web_urls`).

1. **File**: `avct/pipelines/youtube_multi.yaml`
2. **Content**: Minimal example:

<details>
<summary><em>Sample youtube_multi.yaml</em></summary>

```yaml
id: youtube_multi
name: "Multiple YouTube Videos"
description: "Download, extract, transcribe multiple YouTube videos, then combine"

params:
  - name: video_urls
    type: list
    required: true
    description: "Comma-separated list of YouTube URLs"

steps:
  - name: multi_download
    plugin: multi_video_download
    depends_on: []
    fail_on_error: true

  - name: multi_extract
    plugin: multi_audio_extract
    depends_on: [multi_download]
    fail_on_error: true

  - name: multi_transcribe
    plugin: multi_audio_transcribe
    depends_on: [multi_extract]
    fail_on_error: true

  - name: merge_transcripts
    plugin: transcripts_merge
    depends_on: [multi_transcribe]
    fail_on_error: false

  - name: summarize
    plugin: content_summarize
    depends_on: [merge_transcripts]
    fail_on_error: false

  - name: overview
    plugin: content_overview
    depends_on: [merge_transcripts]
    fail_on_error: false

  - name: chapters
    plugin: chapter_detect
    depends_on: [merge_transcripts]
    fail_on_error: false

  - name: qa
    plugin: content_qa
    depends_on: [chapters]
    fail_on_error: false
```
</details>

**Testing**  
- You can't run it yet, since we haven't created the new "multi_" plugins. But ensure no YAML syntax errors:
  ```bash
  yamllint avct/pipelines/youtube_multi.yaml
  ```

---

## Step 3: Create Multi-Video Download Plugin

**Goal**: Download multiple videos in one step.

1. **File**: `avct/plugins/source/multi_video_download.py` (in the same folder as `video_download.py`).
2. **Class**: `MultiVideoDownloadPlugin(PluginBase)`
3. **Code** (outline below):

<details>
<summary><em>multi_video_download.py</em></summary>

```python
import os
import json
import yt_dlp
from avct.plugins.plugin_base import PluginBase
from avct.core.context import AVCTContext

class MultiVideoDownloadPlugin(PluginBase):
    """
    Loops over context["video_urls"], downloads each, and stores paths in 'video_paths'.
    """
    requirements = ["video_urls"]
    outputs = ["video_paths"]

    async def run(self, context: AVCTContext) -> None:
        self.validate_requirements(context)

        urls = context["video_urls"]
        # if user passed comma string, parse here or rely on the param type 'list'
        if isinstance(urls, str):
            urls = [u.strip() for u in urls.split(",")]

        video_paths = []
        for i, url in enumerate(urls):
            out_path = os.path.join(context.artifacts_dir, f"video_{i}.mp4")
            ydl_opts = {
                'format': 'best',
                'outtmpl': out_path,
                'quiet': True
            }
            try:
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    ydl.extract_info(url, download=True)
                video_paths.append(out_path)
            except Exception as e:
                self.logger.error(f"Failed to download {url}: {str(e)}")
                raise

        context["video_paths"] = video_paths
        # optional: save metadata
        context.save_artifact("multi_video_metadata.json",
                              json.dumps({"videos": video_paths}, indent=2))
```
</details>

### Register the Plugin

**File**: `avct/plugins/__init__.py` or `avct/core/step_registry.py`  
- Ensure the new plugin is discoverable.

<details>
<summary><em>Minimal step_registry registration</em></summary>

```python
# step_registry.py (within discover_and_register or PLUGINS dict)
from .source.multi_video_download import MultiVideoDownloadPlugin

PLUGINS = {
    "multi_video_download": MultiVideoDownloadPlugin,
    # ...
}
```
</details>

**Testing**  
1. **Unit test** just the plugin in isolation. You can mock out `yt_dlp` or run a real small download test.  
2. Create a test:
   ```python
   async def test_multi_video_download():
       plugin = MultiVideoDownloadPlugin()
       context = AVCTContext("test_task", artifact_manager=some_artifact_mgr)
       context["video_urls"] = ["https://youtube.com/watch?v=abc", "https://youtube.com/watch?v=def"]
       await plugin.run(context)
       assert "video_paths" in context
       assert len(context["video_paths"]) == 2
   ```

---

## Step 4: Create Multi-Audio Extract Plugin

**Goal**: Extract audio from each downloaded video.

1. **File**: `avct/plugins/transform/multi_audio_extract.py`
2. **Class**: `MultiAudioExtractPlugin(PluginBase)`

<details>
<summary><em>multi_audio_extract.py</em></summary>

```python
import os
import json
import subprocess
from avct.plugins.plugin_base import PluginBase
from avct.core.context import AVCTContext

class MultiAudioExtractPlugin(PluginBase):
    requirements = ["video_paths"]
    outputs = ["audio_paths"]

    async def run(self, context: AVCTContext) -> None:
        self.validate_requirements(context)

        video_paths = context["video_paths"]
        audio_paths = []

        for i, vp in enumerate(video_paths):
            audio_out = os.path.join(context.artifacts_dir, f"audio_{i}.mp3")
            cmd = [
                "ffmpeg", "-i", vp, "-vn",
                "-acodec", "mp3", "-y", audio_out
            ]
            try:
                subprocess.run(cmd, check=True, capture_output=True)
                audio_paths.append(audio_out)
            except subprocess.CalledProcessError as e:
                self.logger.error(f"Failed to extract audio for {vp}: {e.stderr}")
                raise

        context["audio_paths"] = audio_paths
        context.save_artifact("multi_audio_metadata.json",
                              json.dumps({"audios": audio_paths}, indent=2))
```
</details>

### Register the Plugin
Add to the plugin registry as well:

<details>
<summary><em>step_registry.py snippet</em></summary>

```python
from .transform.multi_audio_extract import MultiAudioExtractPlugin

PLUGINS = {
    # ...
    "multi_audio_extract": MultiAudioExtractPlugin,
    # ...
}
```
</details>

**Testing**  
- Write a small test that supplies a fake list of `video_paths`. You can mock `subprocess.run` to avoid real ffmpeg calls:
  ```python
  async def test_multi_audio_extract(mocker):
      mocker.patch("subprocess.run", return_value=MockCompletedProcess(0))
      plugin = MultiAudioExtractPlugin()
      context = ...
      context["video_paths"] = ["mock_video_0.mp4", "mock_video_1.mp4"]
      await plugin.run(context)
      assert "audio_paths" in context
      assert len(context["audio_paths"]) == 2
  ```

---

## Step 5: Create Multi-Audio Transcribe Plugin

**Goal**: Transcribe each audio file individually. We store partial transcripts.

1. **File**: `avct/plugins/transform/multi_audio_transcribe.py`
2. **Class**: `MultiAudioTranscribePlugin(PluginBase)`

<details>
<summary><em>multi_audio_transcribe.py</em></summary>

```python
import os
import json
import whisper
from avct.plugins.plugin_base import PluginBase
from avct.core.context import AVCTContext

class MultiAudioTranscribePlugin(PluginBase):
    requirements = ["audio_paths"]
    outputs = ["partial_transcripts"]

    async def run(self, context: AVCTContext) -> None:
        self.validate_requirements(context)

        audio_paths = context["audio_paths"]
        partials = []

        model = whisper.load_model("tiny")  # or from config

        for i, audio_file in enumerate(audio_paths):
            result = model.transcribe(audio_file)
            text = result["text"]
            partials.append({
                "index": i,
                "audio_file": audio_file,
                "text": text
            })
            # Optionally save each to a file
            transcript_path = os.path.join(context.artifacts_dir, f"transcript_{i}.txt")
            with open(transcript_path, "w", encoding="utf-8") as f:
                f.write(text)

        context["partial_transcripts"] = partials
        context.save_artifact("partial_transcripts.json",
                              json.dumps(partials, indent=2))
```
</details>

### Register

<details>
<summary><em>step_registry.py snippet</em></summary>

```python
from .transform.multi_audio_transcribe import MultiAudioTranscribePlugin

PLUGINS = {
    # ...
    "multi_audio_transcribe": MultiAudioTranscribePlugin,
    # ...
}
```
</details>

**Testing**  
- A test can mock `whisper.load_model` and `model.transcribe`.

---

## Step 6: Create "Merge Transcripts" Plugin

**Goal**: Combine partial transcripts into a single text for downstream summarization.

1. **File**: `avct/plugins/transform/transcripts_merge.py`
2. **Class**: `TranscriptsMergePlugin(PluginBase)`

<details>
<summary><em>transcripts_merge.py</em></summary>

```python
import os
from avct.plugins.plugin_base import PluginBase
from avct.core.context import AVCTContext

def merge_texts(partials):
    return "\n\n".join([p["text"] for p in partials])

class TranscriptsMergePlugin(PluginBase):
    requirements = ["partial_transcripts"]
    outputs = ["combined_transcript"]

    async def run(self, context: AVCTContext) -> None:
        self.validate_requirements(context)

        partials = context["partial_transcripts"]
        combined = merge_texts(partials)

        merged_path = os.path.join(context.artifacts_dir, "combined_transcript.txt")
        with open(merged_path, "w", encoding="utf-8") as f:
            f.write(combined)

        context["combined_transcript"] = combined
        context["combined_transcript_path"] = merged_path
```
</details>

### Register

<details>
<summary><em>step_registry.py snippet</em></summary>

```python
from .transform.transcripts_merge import TranscriptsMergePlugin

PLUGINS = {
    # ...
    "transcripts_merge": TranscriptsMergePlugin,
    # ...
}
```
</details>

**Testing**  
- Supply a fake `partial_transcripts` list, run the plugin, and confirm `combined_transcript` is correct.

---

## Step 7: Reuse Summaries, Overviews, QA Steps

**Goal**: Let existing `content_summarize`, `content_overview`, `content_qa` operate on `combined_transcript`.

1. **No code changes** needed inside those plugins if they read from `context["transcript"]`.  
   - **But** we do want them to read from `combined_transcript` instead. So a small fix in each plugin to do `context.get("combined_transcript", context["transcript"])` might help, or you just rename your aggregator output to `transcript`.
2. **Alternatively**: rename the aggregator's output key to `context["transcript"]`. Then all standard plugins run unmodified.

**Example**: In `transcripts_merge.py`, you can do:
```python
context["transcript"] = combined
```
Then everything that looks for `transcript` will just find the combined version.

---

## Step 8: Final Pipeline Test

**Goal**: Test the full pipeline from YAML config to final artifact creation.

1. **Command**:  
   ```bash
   avct pipeline youtube_multi --video_urls="https://youtu.be/abc, https://youtu.be/def"
   ```
2. **Expected**:
   - Steps run in order:
     1. `multi_download` → creates multiple video files
     2. `multi_extract` → creates multiple audio files
     3. `multi_transcribe` → partial transcripts
     4. `merge_transcripts` → one combined transcript
     5. `summarize`, `overview`, `chapters`, `qa` → final artifacts (e.g., `summary.txt`, `overview.txt`, etc.)
   - Check `artifacts/<task_id>` for:
     - `video_0.mp4`, `video_1.mp4`
     - `audio_0.mp3`, `audio_1.mp3`
     - `transcript_0.txt`, `transcript_1.txt`
     - `combined_transcript.txt`
     - Summaries, overviews, etc.

**Testing**  
- **Integration test**: 
  1. Provide 2 short test URLs.  
  2. Confirm pipeline completes successfully, final combined transcript is in place.  
  3. Optionally parse final summary or QA to ensure it's not empty.

---

## Optional Step: Multi-Web Pipeline

- Same pattern:
  1. `multi_web_scrape.py` → loops over `context["web_urls"]`, saves partial transcripts.  
  2. `merge_transcripts.py` to unify.  
  3. Summaries, overviews, QA.  

**YAML**: `avct/pipelines/web_multi.yaml`.

---

## Summary of File Changes

Below is a **consolidated** reference of what's added/modified:

1. **`avct/cli.py`** (or wherever `parse_param_value` lives)  
   - Add `"list"` param type logic (optional).

2. **`avct/pipelines/youtube_multi.yaml`**  
   - New pipeline definition referencing multi-step approach.

3. **New Plugin Files**  
   - `avct/plugins/source/multi_video_download.py`
   - `avct/plugins/transform/multi_audio_extract.py`
   - `avct/plugins/transform/multi_audio_transcribe.py`
   - `avct/plugins/transform/transcripts_merge.py`

4. **`avct/core/step_registry.py`** (or `avct/plugins/__init__.py`)  
   - Register each new plugin:
     ```python
     PLUGINS = {
       "multi_video_download": MultiVideoDownloadPlugin,
       "multi_audio_extract": MultiAudioExtractPlugin,
       "multi_audio_transcribe": MultiAudioTranscribePlugin,
       "transcripts_merge": TranscriptsMergePlugin,
       # ...
     }
     ```

5. **Minimal Adjustments** to existing summarizer/overview/QA plugins  
   - Possibly none, unless you want them to read `combined_transcript` specifically. Or rename aggregator output to `transcript`.

---

## Conclusion

Following these **eight incremental steps** ensures each piece is testable:

1. **(Optional)** Introduce `"list"` param type.  
2. Add a **new pipeline** YAML for multi-items.  
3. **Multi-Video Download** plugin + registry.  
4. **Multi-Audio Extract** plugin + registry.  
5. **Multi-Audio Transcribe** plugin + registry.  
6. **Transcripts Merge** aggregator plugin + registry.  
7. Reuse existing Summaries/Overview/QA steps (optionally adjust them).  
8. **Full pipeline integration test** with the new YAML.  

This approach keeps code modifications minimal and each new plugin simple, in line with your `development.md` guidelines.
---

## Progress Updates

### 2024-01-24
- Added support for list parameter type in `parse_param_value`
- Created new `youtube_batch_analysis` pipeline definition for processing multiple videos
- Added comprehensive tests for list parameter handling:
  - Single URL input
  - Multiple comma-separated URLs
  - Whitespace handling
  - Empty string cases
- Verified that all tests pass, including existing functionality
- Learnings:
  - The list parameter type provides a clean way to handle multiple inputs
  - Comma-separated string parsing works well for CLI input
  - Test coverage is essential for parameter type changes
  - Existing plugin architecture supports batch processing without modification

### Next Steps:
1. Implement multi-video download plugin to handle URL arrays
2. Create aggregator plugins for merging results
3. Add support for parallel processing of videos
4. Update documentation for list parameter usage

## Completed Changes: (must be completed after each update)

## Additional Improvements: (must be completed after each update)

## Learnings and Notes: (must be completed after each update)

# Task: Improve Plugin Organization, Parameter Definitions, and Step Behavior

## Overview

# Progress Update 2024-01-24

## Changes Made
- Added support for list parameter type in CLI parser
- Created new youtube_batch_analysis pipeline definition
- Implemented MultiVideoDownloadPlugin for handling multiple video URLs
- Reused core functionality from VideoDownloadPlugin to minimize code duplication
- Added comprehensive tests for the multi-video download functionality

## Key Learnings
- Importance of reusing existing functionality to avoid code duplication
- Benefits of proper parameter validation and error handling
- Value of comprehensive test coverage for new features
- Effectiveness of the plugin architecture in supporting new functionality

## Next Steps
1. Implement multi-URL support in WebScrapePlugin
2. Add support for parallel processing of multiple videos
3. Add progress tracking for batch operations
4. Update documentation with new multi-video capabilities

# Progress Update (2024-01-25)

## Changes Made
- Implemented `MultiAudioExtractPlugin` for processing multiple videos
- Added comprehensive test suite with 6 test cases covering:
  - Single video extraction
  - Multiple video extraction
  - Missing video paths
  - Empty video paths list
  - Custom audio format
  - Metadata file generation
- Fixed audio format handling in base `audio_extract.py` to use configured format in output filenames
- Ensured consistent error handling and logging across plugins
- Maintained code reuse by leveraging existing audio extraction functions

## Key Learnings
- Importance of consistent parameter naming across plugins (e.g., "format" vs "audio_format")
- Value of thorough test coverage for edge cases and configuration options
- Benefits of reusing existing functionality through composition
- Need for careful handling of file extensions and formats

## Next Steps
1. Implement multi-URL support in WebScrapePlugin
2. Add parallel processing for multiple videos
3. Add progress tracking for batch operations
4. Update documentation with new multi-video capabilities
