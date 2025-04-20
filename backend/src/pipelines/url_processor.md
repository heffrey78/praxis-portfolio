# Pipeline: URL Processor

**ID:** `url_processor`

## Description

This pipeline extracts URLs from a given block of text, then iterates through each valid URL to scrape its content and generate a summary using an AI provider.

## Parameters

-   **`text_input`** (string, required):
    A block of text containing one or more URLs that need to be processed.
-   **`provider`** (string, optional, default: `openai`):
    Specifies the AI provider service (e.g., `openai`, `azure`) to be used for the data extraction and content summarization steps.

## Workflow Steps

1.  **`extract_urls_from_text`** (Plugin: `data_extractor`):
    -   Takes the input `text_input`.
    -   Uses the configured AI provider and a JSON schema to identify and extract a list of URLs.
    -   Outputs the extracted list into the context variable `url_list`.

2.  **`process_each_url`** (Loop):
    -   Iterates over the `url_list` obtained from the previous step.
    -   For each URL in the list (available as `current_url` in the context for the iteration):
        1.  **`check_url_format`** (Plugin: `condition_if`):
            -   Checks if the `current_url` starts with either `http://` or `https://`.
            -   Allows the next step (`scrape_web_content`) to run only if this condition is true.
        2.  **`scrape_web_content`** (Plugin: `web_scrape`):
            -   Runs only if `check_url_format` passes.
            -   Takes the `current_url` as input.
            -   Scrapes the content of the webpage.
            -   Outputs the scraped text into the context variable `transcript` (and also saves `text_{index}.txt` and `metadata_{index}.json` artifacts).
        3.  **`check_content_exists`** (Plugin: `condition_if`):
            -   Runs after `scrape_web_content`.
            -   Checks if the `transcript` variable exists in the context and is not empty.
            -   Allows the next step (`summarize_scraped_content`) to run only if this condition is true.
        4.  **`summarize_scraped_content`** (Plugin: `content_summarize`):
            -   Runs only if `check_content_exists` passes.
            -   Takes the `transcript` as input (implicitly mapped from `text`).
            -   Uses the configured AI provider to generate a summary, key points, and themes.
            -   Outputs `summary`, `key_points`, `themes` to context and saves corresponding artifacts (`summary_{index}.json`, `key_points_{index}.json`, etc.).

## Artifacts

This pipeline generates several artifacts:

-   `extracted_data.json`: Contains the full JSON output from the `data_extractor` step (which includes the `url_list`).
-   Within the loop, for each iteration `i` where scraping and summarization succeed:
    -   `text/text_{i}.txt`: The scraped text content.
    -   `json/metadata_{i}.json`: Metadata from the web scrape.
    -   `json/summary_{i}.json`: JSON containing the summary.
    -   `json/key_points_{i}.json`: JSON containing extracted key points.
    -   `json/themes_{i}.json`: JSON containing identified themes.
    -   `text/summary_{i}.txt`: Plain text summary.

*Note: The _{index} suffix is automatically added by the system for artifacts generated within loops to prevent overwriting.*

## Example Usage

```bash
pdm run praxis pipeline run url_processor --param 'text_input="Please check these sites: https://www.google.com and https://github.com/features/copilot for info."' --param 'provider=openai'
``` 