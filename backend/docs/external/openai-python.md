TITLE: Installing OpenAI Python Library
DESCRIPTION: This command installs the OpenAI Python library from PyPI, making it available for use in Python 3.8+ applications. It is the first step required to set up the library in your development environment.
SOURCE: https://github.com/openai/openai-python/blob/main/README.md#_snippet_0

LANGUAGE: sh
CODE:
```
pip install openai
```

----------------------------------------

TITLE: Auto-parsing Response Content with Pydantic Models (Python)
DESCRIPTION: This snippet demonstrates how to use `client.beta.chat.completions.parse()` with Pydantic models to automatically define and parse structured JSON responses from the OpenAI API. It shows how to define a `MathResponse` model with nested `Step` objects, send a math problem to the model, and then access the parsed steps and final answer from the completion message.
SOURCE: https://github.com/openai/openai-python/blob/main/helpers.md#_snippet_0

LANGUAGE: Python
CODE:
```
from typing import List
from pydantic import BaseModel
from openai import OpenAI

class Step(BaseModel):
    explanation: str
    output: str

class MathResponse(BaseModel):
    steps: List[Step]
    final_answer: str

client = OpenAI()
completion = client.beta.chat.completions.parse(
    model="gpt-4o-2024-08-06",
    messages=[
        {"role": "system", "content": "You are a helpful math tutor."},
        {"role": "user", "content": "solve 8x + 31 = 2"},
    ],
    response_format=MathResponse,
)

message = completion.choices[0].message
if message.parsed:
    print(message.parsed.steps)
    print("answer: ", message.parsed.final_answer)
else:
    print(message.refusal)
```

----------------------------------------

TITLE: Generating Text with OpenAI Responses API (Python)
DESCRIPTION: This Python snippet demonstrates how to generate text using the new OpenAI Responses API. It initializes an OpenAI client, sets a model and instructions, and then sends a text input to the model to receive a generated response. The API key is retrieved from environment variables for security.
SOURCE: https://github.com/openai/openai-python/blob/main/README.md#_snippet_1

LANGUAGE: python
CODE:
```
import os
from openai import OpenAI

client = OpenAI(
    # This is the default and can be omitted
    api_key=os.environ.get("OPENAI_API_KEY"),
)

response = client.responses.create(
    model="gpt-4o",
    instructions="You are a coding assistant that talks like a pirate.",
    input="How do I check if a Python object is an instance of a class?",
)

print(response.output_text)
```

----------------------------------------

TITLE: Handling OpenAI API Errors with Try-Except (Python)
DESCRIPTION: This snippet demonstrates robust error handling for OpenAI API calls. It catches specific exceptions like `APIConnectionError` for network issues, `RateLimitError` for 429 responses, and `APIStatusError` for other non-success HTTP status codes, providing different handling logic for each.
SOURCE: https://github.com/openai/openai-python/blob/main/README.md#_snippet_16

LANGUAGE: Python
CODE:
```
import openai
from openai import OpenAI

client = OpenAI()

try:
    client.fine_tuning.jobs.create(
        model="gpt-4o",
        training_file="file-abc123",
    )
except openai.APIConnectionError as e:
    print("The server could not be reached")
    print(e.__cause__)  # an underlying Exception, likely raised within httpx.
except openai.RateLimitError as e:
    print("A 429 status code was received; we should back off a bit.")
except openai.APIStatusError as e:
    print("Another non-200-range status code was received")
    print(e.status_code)
    print(e.response)
```

----------------------------------------

TITLE: Generating Text with OpenAI Chat Completions API (Python)
DESCRIPTION: This Python example illustrates text generation using the legacy Chat Completions API, which is still supported. It initializes an OpenAI client and sends a list of messages with different roles to the specified model to get a conversational response. The generated content is then printed from the completion object.
SOURCE: https://github.com/openai/openai-python/blob/main/README.md#_snippet_2

LANGUAGE: python
CODE:
```
from openai import OpenAI

client = OpenAI()

completion = client.chat.completions.create(
    model="gpt-4o",
    messages=[
        {"role": "developer", "content": "Talk like a pirate."},
        {
            "role": "user",
            "content": "How do I check if a Python object is an instance of a class?",
        },
    ],
)

print(completion.choices[0].message.content)
```

----------------------------------------

TITLE: API: OpenAI Embeddings Resource Methods
DESCRIPTION: Documents the API methods for generating text embeddings.
SOURCE: https://github.com/openai/openai-python/blob/main/api.md#_snippet_8

LANGUAGE: APIDOC
CODE:
```
client.embeddings.create(**params) -> CreateEmbeddingResponse
  Method: POST /embeddings
  Description: Creates new text embeddings.
  Parameters:
    params: Dictionary of parameters for embedding creation.
  Returns:
    CreateEmbeddingResponse: The response object containing the created embeddings.
```

----------------------------------------

TITLE: Using Nested Parameters with OpenAI Chat Completions (Python)
DESCRIPTION: This snippet demonstrates how to pass nested dictionary parameters, specifically for the `input` field in a chat completion request. It shows how to define user and content roles within the input list, and how to specify a `response_format` for JSON output.
SOURCE: https://github.com/openai/openai-python/blob/main/README.md#_snippet_14

LANGUAGE: Python
CODE:
```
from openai import OpenAI

client = OpenAI()

response = client.chat.responses.create(
    input=[
        {
            "role": "user",
            "content": "How much ?",
        }
    ],
    model="gpt-4o",
    response_format={"type": "json_object"},
)
```

----------------------------------------

TITLE: Streaming Chat Completions with AsyncOpenAI Python SDK
DESCRIPTION: This asynchronous Python snippet demonstrates how to use the `AsyncOpenAI` client's `beta.chat.completions.stream()` method within a context manager to receive streamed chat completion events. It iterates through the stream, specifically printing `content.delta` events as they arrive, providing real-time output. This method ensures proper resource closure and offers a granular event API for processing different types of stream updates.
SOURCE: https://github.com/openai/openai-python/blob/main/helpers.md#_snippet_2

LANGUAGE: Python
CODE:
```
from openai import AsyncOpenAI

client = AsyncOpenAI()

async with client.beta.chat.completions.stream(
    model='gpt-4o-2024-08-06',
    messages=[...],
) as stream:
    async for event in stream:
        if event.type == 'content.delta':
            print(event.content, flush=True, end='')
```

----------------------------------------

TITLE: Performing Vision Tasks with Image URL (Python)
DESCRIPTION: This Python snippet demonstrates how to use the OpenAI Responses API for vision tasks by providing an image URL. It constructs an input array containing both text and an image URL, then sends it to a vision-capable model like gpt-4o-mini to get a description of the image content.
SOURCE: https://github.com/openai/openai-python/blob/main/README.md#_snippet_3

LANGUAGE: python
CODE:
```
prompt = "What is in this image?"
img_url = "https://upload.wikimedia.org/wikipedia/commons/thumb/d/d5/2023_06_08_Raccoon1.jpg/1599px-2023_06_08_Raccoon1.jpg"

response = client.responses.create(
    model="gpt-4o-mini",
    input=[
        {
            "role": "user",
            "content": [
                {"type": "input_text", "text": prompt},
                {"type": "input_image", "image_url": f"{img_url}"},
            ],
        }
    ],
)
```

----------------------------------------

TITLE: API: OpenAI Chat Completions Resource Methods
DESCRIPTION: Documents the API methods for managing chat completions, including creation, retrieval, updates, listing, and deletion of chat completion objects.
SOURCE: https://github.com/openai/openai-python/blob/main/api.md#_snippet_5

LANGUAGE: APIDOC
CODE:
```
client.chat.completions.create(**params) -> ChatCompletion
  Method: POST /chat/completions
  Description: Creates a new chat completion.
  Parameters:
    params: Dictionary of parameters for chat completion creation.
  Returns:
    ChatCompletion: The created chat completion object.

client.chat.completions.retrieve(completion_id) -> ChatCompletion
  Method: GET /chat/completions/{completion_id}
  Description: Retrieves a specific chat completion by its ID.
  Parameters:
    completion_id: The unique identifier of the chat completion.
  Returns:
    ChatCompletion: The retrieved chat completion object.

client.chat.completions.update(completion_id, **params) -> ChatCompletion
  Method: POST /chat/completions/{completion_id}
  Description: Updates an existing chat completion.
  Parameters:
    completion_id: The unique identifier of the chat completion.
    params: Dictionary of parameters for updating the chat completion.
  Returns:
    ChatCompletion: The updated chat completion object.

client.chat.completions.list(**params) -> SyncCursorPage[ChatCompletion]
  Method: GET /chat/completions
  Description: Lists chat completions, optionally filtered by parameters.
  Parameters:
    params: Dictionary of parameters for listing chat completions.
  Returns:
    SyncCursorPage[ChatCompletion]: A paginated list of chat completion objects.

client.chat.completions.delete(completion_id) -> ChatCompletionDeleted
  Method: DELETE /chat/completions/{completion_id}
  Description: Deletes a specific chat completion by its ID.
  Parameters:
    completion_id: The unique identifier of the chat completion.
  Returns:
    ChatCompletionDeleted: Confirmation of the deletion.
```

----------------------------------------

TITLE: Streaming OpenAI Responses Asynchronously (Python)
DESCRIPTION: This Python snippet demonstrates how to stream responses from the OpenAI API using the asynchronous client. Similar to the synchronous version, setting stream=True returns an asynchronous stream that can be iterated over with async for, allowing for non-blocking processing of streamed events.
SOURCE: https://github.com/openai/openai-python/blob/main/README.md#_snippet_7

LANGUAGE: python
CODE:
```
import asyncio
from openai import AsyncOpenAI

client = AsyncOpenAI()


async def main():
    stream = await client.responses.create(
        model="gpt-4o",
        input="Write a one-sentence bedtime story about a unicorn.",
        stream=True,
    )

    async for event in stream:
        print(event)


asyncio.run(main())
```

----------------------------------------

TITLE: OpenAI Threads API Methods
DESCRIPTION: Defines the available methods for interacting with the OpenAI Threads API, including operations for creating, retrieving, updating, deleting, and running threads.
SOURCE: https://github.com/openai/openai-python/blob/main/api.md#_snippet_58

LANGUAGE: APIDOC
CODE:
```
client.beta.threads.create(**params) -> Thread
  HTTP Method: POST
  Endpoint: /threads
  Description: Creates a new thread.

client.beta.threads.retrieve(thread_id) -> Thread
  HTTP Method: GET
  Endpoint: /threads/{thread_id}
  Description: Retrieves a specific thread by ID.

client.beta.threads.update(thread_id, **params) -> Thread
  HTTP Method: POST
  Endpoint: /threads/{thread_id}
  Description: Updates an existing thread by ID.

client.beta.threads.delete(thread_id) -> ThreadDeleted
  HTTP Method: DELETE
  Endpoint: /threads/{thread_id}
  Description: Deletes a specific thread by ID.

client.beta.threads.create_and_run(**params) -> Run
  HTTP Method: POST
  Endpoint: /threads/runs
  Description: Creates a new thread and immediately runs it.

client.beta.threads.create_and_run_poll(*args) -> Run
  Description: Creates and runs a thread, then polls for its completion.

client.beta.threads.create_and_run_stream(*args) -> AssistantStreamManager[AssistantEventHandler] | AssistantStreamManager[AssistantEventHandlerT]
  Description: Creates and runs a thread, streaming events.
```

----------------------------------------

TITLE: Using OpenAI Responses API Asynchronously (Python)
DESCRIPTION: This Python snippet demonstrates asynchronous interaction with the OpenAI API using AsyncOpenAI. It initializes an asynchronous client and uses await for API calls within an async function, enabling non-blocking operations suitable for concurrent applications. The asyncio.run() function executes the main asynchronous task.
SOURCE: https://github.com/openai/openai-python/blob/main/README.md#_snippet_5

LANGUAGE: python
CODE:
```
import os
import asyncio
from openai import AsyncOpenAI

client = AsyncOpenAI(
    # This is the default and can be omitted
    api_key=os.environ.get("OPENAI_API_KEY"),
)


async def main() -> None:
    response = await client.responses.create(
        model="gpt-4o", input="Explain disestablishmentarianism to a smart five year old."
    )
    print(response.output_text)


asyncio.run(main())
```

----------------------------------------

TITLE: Configuring Retry Behavior for OpenAI API Requests (Python)
DESCRIPTION: This example shows how to configure the `max_retries` setting for OpenAI API requests. It demonstrates setting a global default for the client and overriding it for specific requests using `with_options`, controlling how many times certain errors are automatically retried.
SOURCE: https://github.com/openai/openai-python/blob/main/README.md#_snippet_19

LANGUAGE: Python
CODE:
```
from openai import OpenAI

# Configure the default for all requests:
client = OpenAI(
    # default is 2
    max_retries=0,
)

# Or, configure per-request:
client.with_options(max_retries=5).chat.completions.create(
    messages=[
        {
            "role": "user",
            "content": "How can I get the name of the current day in JavaScript?",
        }
    ],
    model="gpt-4o",
)
```

----------------------------------------

TITLE: OpenAI Vector Stores API Methods
DESCRIPTION: This section details the API methods for managing Vector Stores, including operations for creation, retrieval, updating, listing, deletion, and searching. Each method specifies its HTTP endpoint, required parameters, and the expected return type, enabling comprehensive interaction with vector store resources through the OpenAI Python client.
SOURCE: https://github.com/openai/openai-python/blob/main/api.md#_snippet_45

LANGUAGE: APIDOC
CODE:
```
client.vector_stores.create(**params) -> VectorStore
  HTTP Method: POST
  Endpoint: /vector_stores
  Description: Creates a new vector store.
  Parameters:
    params (dict) - Parameters for creating the vector store.
  Returns: VectorStore

client.vector_stores.retrieve(vector_store_id) -> VectorStore
  HTTP Method: GET
  Endpoint: /vector_stores/{vector_store_id}
  Description: Retrieves a specific vector store by ID.
  Parameters:
    vector_store_id (str) - The ID of the vector store to retrieve.
  Returns: VectorStore

client.vector_stores.update(vector_store_id, **params) -> VectorStore
  HTTP Method: POST
  Endpoint: /vector_stores/{vector_store_id}
  Description: Updates an existing vector store.
  Parameters:
    vector_store_id (str) - The ID of the vector store to update.
    params (dict) - Parameters for updating the vector store.
  Returns: VectorStore

client.vector_stores.list(**params) -> SyncCursorPage[VectorStore]
  HTTP Method: GET
  Endpoint: /vector_stores
  Description: Lists all available vector stores.
  Parameters:
    params (dict, optional) - Parameters for filtering and pagination.
  Returns: SyncCursorPage[VectorStore]

client.vector_stores.delete(vector_store_id) -> VectorStoreDeleted
  HTTP Method: DELETE
  Endpoint: /vector_stores/{vector_store_id}
  Description: Deletes a specific vector store by ID.
  Parameters:
    vector_store_id (str) - The ID of the vector store to delete.
  Returns: VectorStoreDeleted

client.vector_stores.search(vector_store_id, **params) -> SyncPage[VectorStoreSearchResponse]
  HTTP Method: POST
  Endpoint: /vector_stores/{vector_store_id}/search
  Description: Performs a search within a specific vector store.
  Parameters:
    vector_store_id (str) - The ID of the vector store to search.
    params (dict) - Parameters for the search query.
  Returns: SyncPage[VectorStoreSearchResponse]
```

----------------------------------------

TITLE: Managing OpenAI HTTP Resources with Context Manager in Python
DESCRIPTION: This snippet demonstrates how to manage HTTP resources by using the `OpenAI` client as a context manager. This ensures that underlying HTTP connections are automatically closed when exiting the `with` block, preventing resource leaks and simplifying connection management.
SOURCE: https://github.com/openai/openai-python/blob/main/README.md#_snippet_29

LANGUAGE: python
CODE:
```
from openai import OpenAI

with OpenAI() as client:
  # make requests here
  ...

# HTTP client is now closed
```

----------------------------------------

TITLE: Handling Realtime API Error Events (Python)
DESCRIPTION: This snippet illustrates how to handle `error` events received from the OpenAI Realtime API. Since the SDK does not raise exceptions directly for these errors, developers must explicitly check for `event.type == 'error'` and process the error details (type, code, event ID, message) within the event loop to ensure robust error handling.
SOURCE: https://github.com/openai/openai-python/blob/main/README.md#_snippet_9

LANGUAGE: python
CODE:
```
client = AsyncOpenAI()

async with client.beta.realtime.connect(model="gpt-4o-realtime-preview") as connection:
    ...
    async for event in connection:
        if event.type == 'error':
            print(event.error.type)
            print(event.error.code)
            print(event.error.event_id)
            print(event.error.message)
```

----------------------------------------

TITLE: Connecting to Realtime API for Text Conversations (Python)
DESCRIPTION: This example demonstrates how to establish an asynchronous connection to the OpenAI Realtime API using `AsyncOpenAI` for text-based conversations. It shows how to update session modalities, send a user message, initiate a response, and stream text deltas until the conversation is complete. It requires the `openai` and `asyncio` libraries.
SOURCE: https://github.com/openai/openai-python/blob/main/README.md#_snippet_8

LANGUAGE: python
CODE:
```
import asyncio
from openai import AsyncOpenAI

async def main():
    client = AsyncOpenAI()

    async with client.beta.realtime.connect(model="gpt-4o-realtime-preview") as connection:
        await connection.session.update(session={'modalities': ['text']})

        await connection.conversation.item.create(
            item={
                "type": "message",
                "role": "user",
                "content": [{"type": "input_text", "text": "Say hello!"}],
            }
        )
        await connection.response.create()

        async for event in connection:
            if event.type == 'response.text.delta':
                print(event.delta, flush=True, end="")

            elif event.type == 'response.text.done':
                print()

            elif event.type == "response.done":
                break

asyncio.run(main())
```

----------------------------------------

TITLE: Handling Assistant API Stream Events with EventHandler (Python)
DESCRIPTION: This comprehensive example demonstrates how to create a custom `AssistantEventHandler` class to subscribe to and process various events from an OpenAI Assistant API stream, such as text creation, text deltas, and tool call details. It shows how to define overridden methods for specific event types and then use this handler with `client.beta.threads.runs.stream`.
SOURCE: https://github.com/openai/openai-python/blob/main/helpers.md#_snippet_5

LANGUAGE: Python
CODE:
```
from typing_extensions import override
from openai import AssistantEventHandler, OpenAI
from openai.types.beta.threads import Text, TextDelta
from openai.types.beta.threads.runs import ToolCall, ToolCallDelta

client = openai.OpenAI()

# First, we create a EventHandler class to define
# how we want to handle the events in the response stream.

class EventHandler(AssistantEventHandler):
  @override
  def on_text_created(self, text: Text) -> None:
    print(f"\nassistant > ", end="", flush=True)

  @override
  def on_text_delta(self, delta: TextDelta, snapshot: Text):
    print(delta.value, end="", flush=True)

  @override
  def on_tool_call_created(self, tool_call: ToolCall):
    print(f"\nassistant > {tool_call.type}\n", flush=True)

  @override
  def on_tool_call_delta(self, delta: ToolCallDelta, snapshot: ToolCall):
    if delta.type == "code_interpreter" and delta.code_interpreter:
      if delta.code_interpreter.input:
        print(delta.code_interpreter.input, end="", flush=True)
      if delta.code_interpreter.outputs:
        print(f"\n\noutput >", flush=True)
        for output in delta.code_interpreter.outputs:
          if output.type == "logs":
            print(f"\n{output.logs}", flush=True)

# Then, we use the `stream` SDK helper
# with the `EventHandler` class to create the Run
# and stream the response.

with client.beta.threads.runs.stream(
  thread_id="thread_id",
  assistant_id="assistant_id",
  event_handler=EventHandler(),
) as stream:
  stream.until_done()
```

----------------------------------------

TITLE: Retrieving Request IDs from OpenAI APIStatusError (Python)
DESCRIPTION: This snippet demonstrates how to access the `request_id` property from an `openai.APIStatusError` exception. This is essential for debugging failed API requests, allowing developers to log and report specific request identifiers.
SOURCE: https://github.com/openai/openai-python/blob/main/README.md#_snippet_18

LANGUAGE: Python
CODE:
```
import openai

try:
    completion = await client.chat.completions.create(
        messages=[{"role": "user", "content": "Say this is a test"}], model="gpt-4"
    )
except openai.APIStatusError as exc:
    print(exc.request_id)  # req_123
    raise exc
```

----------------------------------------

TITLE: OpenAI Assistants API Methods
DESCRIPTION: This section details the comprehensive set of API methods for managing assistants. It covers operations such as creating, retrieving, updating, listing, and deleting assistants, providing the HTTP method, endpoint, client call signature, and return type for each.
SOURCE: https://github.com/openai/openai-python/blob/main/api.md#_snippet_56

LANGUAGE: APIDOC
CODE:
```
POST /assistants
Client Call: client.beta.assistants.create(**params)
Returns: Assistant

GET /assistants/{assistant_id}
Client Call: client.beta.assistants.retrieve(assistant_id)
Returns: Assistant

POST /assistants/{assistant_id}
Client Call: client.beta.assistants.update(assistant_id, **params)
Returns: Assistant

GET /assistants
Client Call: client.beta.assistants.list(**params)
Returns: SyncCursorPage[Assistant]

DELETE /assistants/{assistant_id}
Client Call: client.beta.assistants.delete(assistant_id)
Returns: AssistantDeleted
```

----------------------------------------

TITLE: Performing Vision Tasks with Base64 Image (Python)
DESCRIPTION: This Python example shows how to perform vision tasks by encoding an image as a base64 string. It reads an image file, converts it to base64, and then includes it in the input_image field of the Responses API call, allowing the model to process local image files.
SOURCE: https://github.com/openai/openai-python/blob/main/README.md#_snippet_4

LANGUAGE: python
CODE:
```
import base64
from openai import OpenAI

client = OpenAI()

prompt = "What is in this image?"
with open("path/to/image.png", "rb") as image_file:
    b64_image = base64.b64encode(image_file.read()).decode("utf-8")

response = client.responses.create(
    model="gpt-4o-mini",
    input=[
        {
            "role": "user",
            "content": [
                {"type": "input_text", "text": prompt},
                {"type": "input_image", "image_url": f"data:image/png;base64,{b64_image}"},
            ],
        }
    ],
)
```

----------------------------------------

TITLE: Streaming OpenAI Responses Synchronously (Python)
DESCRIPTION: This Python example shows how to stream responses from the OpenAI API using the synchronous client. By setting stream=True, the API returns a stream object that can be iterated over to receive events as they become available, which is useful for real-time output or long-running generations.
SOURCE: https://github.com/openai/openai-python/blob/main/README.md#_snippet_6

LANGUAGE: python
CODE:
```
from openai import OpenAI

client = OpenAI()

stream = client.responses.create(
    model="gpt-4o",
    input="Write a one-sentence bedtime story about a unicorn.",
    stream=True,
)

for event in stream:
    print(event)
```

----------------------------------------

TITLE: Auto-parsing Function Tool Calls with Pydantic and `pydantic_function_tool` (Python)
DESCRIPTION: This example illustrates how `client.beta.chat.completions.parse()` can automatically parse function tool calls. It defines a `Query` Pydantic model for database queries, uses `openai.pydantic_function_tool()` to register it as a tool, and then demonstrates how the model's response, including tool call arguments, is automatically parsed into the `Query` object.
SOURCE: https://github.com/openai/openai-python/blob/main/helpers.md#_snippet_1

LANGUAGE: Python
CODE:
```
from enum import Enum
from typing import List, Union
from pydantic import BaseModel
import openai

class Table(str, Enum):
    orders = "orders"
    customers = "customers"
    products = "products"

class Column(str, Enum):
    id = "id"
    status = "status"
    expected_delivery_date = "expected_delivery_date"
    delivered_at = "delivered_at"
    shipped_at = "shipped_at"
    ordered_at = "ordered_at"
    canceled_at = "canceled_at"

class Operator(str, Enum):
    eq = "="
    gt = ">"
    lt = "<"
    le = "<="
    ge = ">="
    ne = "!="

class OrderBy(str, Enum):
    asc = "asc"
    desc = "desc"

class DynamicValue(BaseModel):
    column_name: str

class Condition(BaseModel):
    column: str
    operator: Operator
    value: Union[str, int, DynamicValue]

class Query(BaseModel):
    table_name: Table
    columns: List[Column]
    conditions: List[Condition]
    order_by: OrderBy

client = openai.OpenAI()
completion = client.beta.chat.completions.parse(
    model="gpt-4o-2024-08-06",
    messages=[
        {
            "role": "system",
            "content": "You are a helpful assistant. The current date is August 6, 2024. You help users query for the data they are looking for by calling the query function.",
        },
        {
            "role": "user",
            "content": "look up all my orders in may of last year that were fulfilled but not delivered on time",
        },
    ],
    tools=[
        openai.pydantic_function_tool(Query),
    ],
)

tool_call = (completion.choices[0].message.tool_calls or [])[0]
print(tool_call.function)
assert isinstance(tool_call.function.parsed_arguments, Query)
print(tool_call.function.parsed_arguments.table_name)
```

----------------------------------------

TITLE: Integrating with Azure OpenAI using AzureOpenAI Class in Python
DESCRIPTION: This snippet demonstrates how to initialize and use the `AzureOpenAI` client for interacting with Azure OpenAI services. It shows how to configure `api_version` and `azure_endpoint`, and then make a chat completion request, highlighting the use of `model` as a deployment name specific to Azure.
SOURCE: https://github.com/openai/openai-python/blob/main/README.md#_snippet_30

LANGUAGE: python
CODE:
```
from openai import AzureOpenAI

# gets the API Key from environment variable AZURE_OPENAI_API_KEY
client = AzureOpenAI(
    # https://learn.microsoft.com/azure/ai-services/openai/reference#rest-api-versioning
    api_version="2023-07-01-preview",
    # https://learn.microsoft.com/azure/cognitive-services/openai/how-to/create-resource?pivots=web-portal#create-a-resource
    azure_endpoint="https://example-endpoint.openai.azure.com",
)

completion = client.chat.completions.create(
    model="deployment-name",  # e.g. gpt-35-instant
    messages=[
        {
            "role": "user",
            "content": "How do I output all files in a directory using Python?"
        }
    ]
)
print(completion.to_json())
```

----------------------------------------

TITLE: Setting Timeouts for OpenAI API Requests (Python)
DESCRIPTION: This snippet demonstrates how to configure request timeouts for the OpenAI client. It shows setting a simple float for a global timeout and using an `httpx.Timeout` object (requires `httpx` library) for more granular control over connect, read, and write timeouts.
SOURCE: https://github.com/openai/openai-python/blob/main/README.md#_snippet_20

LANGUAGE: Python
CODE:
```
from openai import OpenAI

# Configure the default for all requests:
client = OpenAI(
    # 20 seconds (default is 10 minutes)
    timeout=20.0,
)

# More granular control:
client = OpenAI(
    timeout=httpx.Timeout(60.0, read=5.0, write=10.0, connect=2.0),
)
```

----------------------------------------

TITLE: API: Images - Generate Image
DESCRIPTION: Generates new images from a text prompt using the OpenAI API. This method is used for creating original images based on descriptive input.
SOURCE: https://github.com/openai/openai-python/blob/main/api.md#_snippet_20

LANGUAGE: APIDOC
CODE:
```
POST /images/generations
client.images.generate(**params)
  params: Parameters for generating new images
Returns: ImagesResponse
```

----------------------------------------

TITLE: Streaming API Response Body in OpenAI Python Client
DESCRIPTION: This Python snippet demonstrates how to stream the API response body using `.with_streaming_response` within a context manager. It allows processing the response incrementally, for example, by iterating over lines, without eagerly reading the full body.
SOURCE: https://github.com/openai/openai-python/blob/main/README.md#_snippet_25

LANGUAGE: python
CODE:
```
with client.chat.completions.with_streaming_response.create(
    messages=[
        {
            "role": "user",
            "content": "Say this is a test",
        }
    ],
    model="gpt-4o",
) as response:
    print(response.headers.get("X-My-Header"))

    for line in response.iter_lines():
        print(line)
```

----------------------------------------

TITLE: API: Audio Transcriptions - Create
DESCRIPTION: Transcribes audio into text using the OpenAI API. This method converts spoken language from an audio file into written text.
SOURCE: https://github.com/openai/openai-python/blob/main/api.md#_snippet_23

LANGUAGE: APIDOC
CODE:
```
POST /audio/transcriptions
client.audio.transcriptions.create(**params)
  params: Parameters for creating an audio transcription
Returns: TranscriptionCreateResponse
```

----------------------------------------

TITLE: Submitting Tool Outputs and Streaming (Python)
DESCRIPTION: This method is used to submit tool outputs to an Assistant API run that is currently waiting for them, and then continues to stream the run's response. It's essential for handling tool calls in a streaming context.
SOURCE: https://github.com/openai/openai-python/blob/main/helpers.md#_snippet_10

LANGUAGE: Python
CODE:
```
client.beta.threads.runs.submit_tool_outputs_stream()
```

----------------------------------------

TITLE: Polling Asynchronous API Operations (Python)
DESCRIPTION: These methods provide helper functions to poll the status of asynchronous API actions until they reach a terminal state, then return the resulting object. They simplify handling operations like creating runs or managing vector store files, which typically take time to complete. Polling frequency can be adjusted via poll_interval_ms.
SOURCE: https://github.com/openai/openai-python/blob/main/helpers.md#_snippet_22

LANGUAGE: python
CODE:
```
client.beta.threads.create_and_run_poll(...)
client.beta.threads.runs.create_and_poll(...)
client.beta.threads.runs.submit_tool_outputs_and_poll(...)
client.beta.vector_stores.files.upload_and_poll(...)
client.beta.vector_stores.files.create_and_poll(...)
client.beta.vector_stores.file_batches.create_and_poll(...)
client.beta.vector_stores.file_batches.upload_and_poll(...)
```

----------------------------------------

TITLE: Differentiating Null vs. Missing Fields in OpenAI Python Response
DESCRIPTION: This Python snippet demonstrates how to check if a field in an API response is explicitly `null` or entirely missing. It uses `response.model_fields_set` to determine if the field was present in the JSON, even if its value is `None`.
SOURCE: https://github.com/openai/openai-python/blob/main/README.md#_snippet_23

LANGUAGE: python
CODE:
```
if response.my_field is None:
  if 'my_field' not in response.model_fields_set:
    print('Got json like {}, without a "my_field" key present at all.')
  else:
    print('Got json like {"my_field": null}.')
```

----------------------------------------

TITLE: Handling Streaming Exception Event (Python)
DESCRIPTION: This method defines the event handler for exceptions that occur during the streaming process. It provides a mechanism to catch and manage errors, ensuring robust application behavior.
SOURCE: https://github.com/openai/openai-python/blob/main/helpers.md#_snippet_19

LANGUAGE: python
CODE:
```
def on_exception(self, exception: Exception)
```

----------------------------------------

TITLE: API: OpenAI Chat Completions Messages Resource Methods
DESCRIPTION: Documents the API methods for accessing messages within a specific chat completion.
SOURCE: https://github.com/openai/openai-python/blob/main/api.md#_snippet_6

LANGUAGE: APIDOC
CODE:
```
client.chat.completions.messages.list(completion_id, **params) -> SyncCursorPage[ChatCompletionStoreMessage]
  Method: GET /chat/completions/{completion_id}/messages
  Description: Lists messages associated with a specific chat completion.
  Parameters:
    completion_id: The unique identifier of the chat completion.
    params: Dictionary of parameters for listing messages.
  Returns:
    SyncCursorPage[ChatCompletionStoreMessage]: A paginated list of chat completion store messages.
```

----------------------------------------

TITLE: Iterating Over All Assistant API Stream Events (Python)
DESCRIPTION: This snippet demonstrates how to iterate directly over all events received from an OpenAI Assistant API stream. It provides a generic way to access different event types and their data, specifically showing how to extract text content from `thread.message.delta` events.
SOURCE: https://github.com/openai/openai-python/blob/main/helpers.md#_snippet_6

LANGUAGE: Python
CODE:
```
with client.beta.threads.runs.stream(
  thread_id=thread.id,
  assistant_id=assistant.id
) as stream:
    for event in stream:
        # Print the text from text delta events
        if event.event == "thread.message.delta" and event.data.delta.content:
            print(event.data.delta.content[0].text)
```

----------------------------------------

TITLE: Determining Installed OpenAI Library Version in Python
DESCRIPTION: This snippet provides a simple way to check the installed version of the OpenAI Python library at runtime. It imports the `openai` module and prints the value of its `__version__` attribute, which is useful for debugging environment issues or verifying upgrades.
SOURCE: https://github.com/openai/openai-python/blob/main/README.md#_snippet_31

LANGUAGE: python
CODE:
```
import openai
print(openai.__version__)
```

----------------------------------------

TITLE: Accessing Request IDs from OpenAI Async Responses (Python)
DESCRIPTION: This example shows how to retrieve the `_request_id` from an OpenAI API response. This ID, derived from the `x-request-id` header, is crucial for debugging and reporting issues to OpenAI, especially when using the async client.
SOURCE: https://github.com/openai/openai-python/blob/main/README.md#_snippet_17

LANGUAGE: Python
CODE:
```
response = await client.responses.create(
    model="gpt-4o-mini",
    input="Say 'this is a test'.",
)
print(response._request_id)  # req_123
```

----------------------------------------

TITLE: Add request_id property to OpenAI Errors
DESCRIPTION: The `request_id` property has been added to error objects, allowing for better tracking and debugging of API requests associated with specific operations.
SOURCE: https://github.com/openai/openai-python/blob/main/CHANGELOG.md#_snippet_0

LANGUAGE: APIDOC
CODE:
```
OpenAIError:
  properties:
    request_id: string  # Unique identifier for the API request
```

----------------------------------------

TITLE: OpenAI Beta Threads Messages API Methods
DESCRIPTION: API methods for managing messages within OpenAI's beta threads. Provides functionalities to create, retrieve, update, list, and delete messages.
SOURCE: https://github.com/openai/openai-python/blob/main/api.md#_snippet_64

LANGUAGE: APIDOC
CODE:
```
POST /threads/{thread_id}/messages
client.beta.threads.messages.create(thread_id, **params) -> Message
```

LANGUAGE: APIDOC
CODE:
```
GET /threads/{thread_id}/messages/{message_id}
client.beta.threads.messages.retrieve(message_id, *, thread_id) -> Message
```

LANGUAGE: APIDOC
CODE:
```
POST /threads/{thread_id}/messages/{message_id}
client.beta.threads.messages.update(message_id, *, thread_id, **params) -> Message
```

LANGUAGE: APIDOC
CODE:
```
GET /threads/{thread_id}/messages
client.beta.threads.messages.list(thread_id, **params) -> SyncCursorPage[Message]
```

LANGUAGE: APIDOC
CODE:
```
DELETE /threads/{thread_id}/messages/{message_id}
client.beta.threads.messages.delete(message_id, *, thread_id) -> MessageDeleted
```

----------------------------------------

TITLE: Subscribing to Text Content Events (Python)
DESCRIPTION: These methods allow subscription to events specifically for the creation, incremental updates (delta), and completion of text content within messages. The delta event provides both the incremental update and an accumulated snapshot of the text content for convenience.
SOURCE: https://github.com/openai/openai-python/blob/main/helpers.md#_snippet_14

LANGUAGE: python
CODE:
```
def on_text_created(self, text: Text)
def on_text_delta(self, delta: TextDelta, snapshot: Text)
def on_text_done(self, text: Text)
```

----------------------------------------

TITLE: Synchronous Auto-Pagination for List Methods (Python)
DESCRIPTION: This example demonstrates synchronous auto-pagination for list methods in the OpenAI Python SDK. By iterating directly over the result of `client.fine_tuning.jobs.list()`, the SDK automatically fetches subsequent pages as needed, simplifying the retrieval of large datasets without manual page requests. It uses the synchronous `OpenAI` client.
SOURCE: https://github.com/openai/openai-python/blob/main/README.md#_snippet_10

LANGUAGE: python
CODE:
```
from openai import OpenAI

client = OpenAI()

all_jobs = []
# Automatically fetches more pages as needed.
for job in client.fine_tuning.jobs.list(
    limit=20,
):
    # Do something with job here
    all_jobs.append(job)
print(all_jobs)
```

----------------------------------------

TITLE: Setting Per-Request Timeout in OpenAI Python Client
DESCRIPTION: This snippet shows how to override the default timeout for a specific API request using the `with_options` method. It sets a 5-second timeout for a chat completion request, throwing an `APITimeoutError` if exceeded.
SOURCE: https://github.com/openai/openai-python/blob/main/README.md#_snippet_21

LANGUAGE: python
CODE:
```
client.with_options(timeout=5.0).chat.completions.create(
    messages=[
        {
            "role": "user",
            "content": "How can I list all files in a directory using Python?",
        }
    ],
    model="gpt-4o",
)
```

----------------------------------------

TITLE: API: Models - List Models
DESCRIPTION: Lists all available models from the OpenAI API. This method provides an overview of all models accessible to the user.
SOURCE: https://github.com/openai/openai-python/blob/main/api.md#_snippet_32

LANGUAGE: APIDOC
CODE:
```
GET /models
client.models.list()
Returns: SyncPage[Model]
```

----------------------------------------

TITLE: Configuring HTTP Client with Proxies and Custom Transport in Python
DESCRIPTION: This snippet demonstrates how to configure the `httpx` client used by the OpenAI Python library. It shows how to set a custom `base_url`, specify a proxy, and define a custom transport using `DefaultHttpxClient` and `httpx.HTTPTransport` for advanced network control.
SOURCE: https://github.com/openai/openai-python/blob/main/README.md#_snippet_27

LANGUAGE: python
CODE:
```
import httpx
from openai import OpenAI, DefaultHttpxClient

client = OpenAI(
    # Or use the `OPENAI_BASE_URL` env var
    base_url="http://my.test.server.example.com:8083/v1",
    http_client=DefaultHttpxClient(
        proxy="http://my.test.proxy.example.com",
        transport=httpx.HTTPTransport(local_address="0.0.0.0"),
    ),
)
```

----------------------------------------

TITLE: Add Batch API Support
DESCRIPTION: Introduces a new API for processing requests in batches, improving efficiency for multiple operations by allowing them to be submitted and managed collectively.
SOURCE: https://github.com/openai/openai-python/blob/main/CHANGELOG.md#_snippet_1

LANGUAGE: APIDOC
CODE:
```
Batch API:
  /v1/batches:
    POST: Create a new batch request
    GET: Retrieve batch requests
  BatchRequest:
    id: string
    status: string
    input_file_id: string
    # ... other batch request properties
```

----------------------------------------

TITLE: Iterating Over Assistant API Text Deltas (Python)
DESCRIPTION: This snippet illustrates how to specifically iterate over only the text delta events from an OpenAI Assistant API stream using the `stream.text_deltas` helper. This simplifies processing when only the generated text content is of interest.
SOURCE: https://github.com/openai/openai-python/blob/main/helpers.md#_snippet_7

LANGUAGE: Python
CODE:
```
with client.beta.threads.runs.stream(
  thread_id=thread.id,
  assistant_id=assistant.id
) as stream:
    for text in stream.text_deltas:
        print(text)
```

----------------------------------------

TITLE: Python: Import Chat Completions Types
DESCRIPTION: Imports a comprehensive set of data types used for chat completions, covering messages, content parts, tool calls, and various message parameters for different roles.
SOURCE: https://github.com/openai/openai-python/blob/main/api.md#_snippet_4

LANGUAGE: python
CODE:
```
from openai.types.chat import (
    ChatCompletion,
    ChatCompletionAssistantMessageParam,
    ChatCompletionAudio,
    ChatCompletionAudioParam,
    ChatCompletionChunk,
    ChatCompletionContentPart,
    ChatCompletionContentPartImage,
    ChatCompletionContentPartInputAudio,
    ChatCompletionContentPartRefusal,
    ChatCompletionContentPartText,
    ChatCompletionDeleted,
    ChatCompletionDeveloperMessageParam,
    ChatCompletionFunctionCallOption,
    ChatCompletionFunctionMessageParam,
    ChatCompletionMessage,
    ChatCompletionMessageParam,
    ChatCompletionMessageToolCall,
    ChatCompletionModality,
    ChatCompletionNamedToolChoice,
    ChatCompletionPredictionContent,
    ChatCompletionRole,
    ChatCompletionStoreMessage,
    ChatCompletionStreamOptions,
    ChatCompletionSystemMessageParam,
    ChatCompletionTokenLogprob,
    ChatCompletionTool,
    ChatCompletionToolChoiceOption,
    ChatCompletionToolMessageParam,
    ChatCompletionUserMessageParam,
    ChatCompletionReasoningEffort,
)
```

----------------------------------------

TITLE: Customizing OpenAI HTTP Client Per-Request in Python
DESCRIPTION: This snippet illustrates how to apply custom HTTP client options on a per-request basis using the `with_options()` method. This allows for dynamic configuration of proxies, transports, or other `httpx` client settings for specific API calls without altering the global client instance.
SOURCE: https://github.com/openai/openai-python/blob/main/README.md#_snippet_28

LANGUAGE: python
CODE:
```
client.with_options(http_client=DefaultHttpxClient(...))
```

----------------------------------------

TITLE: Import OpenAI Beta Threads Messages Types in Python
DESCRIPTION: Imports various type definitions related to messages, annotations, and content blocks within OpenAI's beta threads API. These types are used for structuring and interpreting message content.
SOURCE: https://github.com/openai/openai-python/blob/main/api.md#_snippet_63

LANGUAGE: python
CODE:
```
from openai.types.beta.threads import (
    Annotation,
    AnnotationDelta,
    FileCitationAnnotation,
    FileCitationDeltaAnnotation,
    FilePathAnnotation,
    FilePathDeltaAnnotation,
    ImageFile,
    ImageFileContentBlock,
    ImageFileDelta,
    ImageFileDeltaBlock,
    ImageURL,
    ImageURLContentBlock,
    ImageURLDelta,
    ImageURLDeltaBlock,
    Message,
    MessageContent,
    MessageContentDelta,
    MessageContentPartParam,
    MessageDeleted,
    MessageDelta,
    MessageDeltaEvent,
    RefusalContentBlock,
    RefusalDeltaBlock,
    Text,
    TextContentBlock,
    TextContentBlockParam,
    TextDelta,
    TextDeltaBlock,
)
```

----------------------------------------

TITLE: Subscribing to Message Lifecycle Events (Python)
DESCRIPTION: These methods provide event handlers for the creation, incremental updates (delta), and completion of messages exchanged with the Assistant API. The delta event conveniently includes both the incremental update and an accumulated snapshot of the message content.
SOURCE: https://github.com/openai/openai-python/blob/main/helpers.md#_snippet_13

LANGUAGE: python
CODE:
```
def on_message_created(self, message: Message)
def on_message_delta(self, delta: MessageDelta, snapshot: Message)
def on_message_done(self, message: Message)
```

----------------------------------------

TITLE: Handling Request Timeout Event (Python)
DESCRIPTION: This method defines the event handler for when a streaming request times out. It allows for custom logic to be executed in response to a network or processing timeout.
SOURCE: https://github.com/openai/openai-python/blob/main/helpers.md#_snippet_18

LANGUAGE: python
CODE:
```
def on_timeout(self)
```

----------------------------------------

TITLE: OpenAI Batches API Methods
DESCRIPTION: API methods for managing batch operations in OpenAI. Includes functionalities to create, retrieve, list, and cancel batches.
SOURCE: https://github.com/openai/openai-python/blob/main/api.md#_snippet_66

LANGUAGE: APIDOC
CODE:
```
POST /batches
client.batches.create(**params) -> Batch
```

LANGUAGE: APIDOC
CODE:
```
GET /batches/{batch_id}
client.batches.retrieve(batch_id) -> Batch
```

LANGUAGE: APIDOC
CODE:
```
GET /batches
client.batches.list(**params) -> SyncCursorPage[Batch]
```

LANGUAGE: APIDOC
CODE:
```
POST /batches/{batch_id}/cancel
client.batches.cancel(batch_id) -> Batch
```

----------------------------------------

TITLE: Retrieving Final Accumulated Objects from Assistant Stream (Python)
DESCRIPTION: These methods are convenience functions to collect and return the final accumulated objects (Run, RunSteps, Messages) after a stream has completed. Calling them will consume the entire stream until its completion, then provide the full, final state of the requested objects.
SOURCE: https://github.com/openai/openai-python/blob/main/helpers.md#_snippet_21

LANGUAGE: python
CODE:
```
def get_final_run(self) -> Run
def get_final_run_steps(self) -> List[RunStep]
def get_final_messages(self) -> List[Message]
```

----------------------------------------

TITLE: OpenAI Assistants API Types
DESCRIPTION: This snippet imports various types related to the OpenAI Assistants API. These types define the structure for assistants, their tools (code interpreter, file search, function), and different stream events for managing assistant interactions.
SOURCE: https://github.com/openai/openai-python/blob/main/api.md#_snippet_55

LANGUAGE: python
CODE:
```
from openai.types.beta import (
    Assistant,
    AssistantDeleted,
    AssistantStreamEvent,
    AssistantTool,
    CodeInterpreterTool,
    FileSearchTool,
    FunctionTool,
    MessageStreamEvent,
    RunStepStreamEvent,
    RunStreamEvent,
    ThreadStreamEvent,
)
```

----------------------------------------

TITLE: Accessing Current Context in Assistant Stream (Python)
DESCRIPTION: These methods provide convenient access to the current state or snapshot of various objects (event, run, message, run step) from within event handlers. They allow retrieval of additional context beyond what is directly passed in the event arguments, returning None if no relevant context exists.
SOURCE: https://github.com/openai/openai-python/blob/main/helpers.md#_snippet_20

LANGUAGE: python
CODE:
```
def current_event() -> AssistantStreamEvent | None
def current_run() -> Run | None
def current_message_snapshot() -> Message | None
def current_run_step_snapshot() -> RunStep | None
```

----------------------------------------

TITLE: Accessing Paginated Data Directly (Python)
DESCRIPTION: This snippet shows how to access paginated response data directly from the `first_page` object. It demonstrates retrieving the `after` cursor for manual pagination and iterating through the `data` attribute to process items on the current page. This approach is useful when only the current page's items are needed or for building custom pagination logic. This snippet is designed for asynchronous usage but notes its applicability to synchronous contexts by removing `await`.
SOURCE: https://github.com/openai/openai-python/blob/main/README.md#_snippet_13

LANGUAGE: python
CODE:
```
first_page = await client.fine_tuning.jobs.list(
    limit=20,
)

print(f"next page cursor: {first_page.after}")  # => "next page cursor: ..."
for job in first_page.data:
    print(job.id)

# Remove `await` for non-async usage.
```

----------------------------------------

TITLE: Python: Import OpenAI Thread Run-related Types
DESCRIPTION: Imports various type definitions related to OpenAI Assistant Runs from the `openai.types.beta.threads` module, including types for required action tool calls, run objects, and run statuses.
SOURCE: https://github.com/openai/openai-python/blob/main/api.md#_snippet_59

LANGUAGE: python
CODE:
```
from openai.types.beta.threads import RequiredActionFunctionToolCall, Run, RunStatus
```

----------------------------------------

TITLE: Creating and Running a Stream with New Message (Python)
DESCRIPTION: This method combines adding a message to a thread, starting a new Assistant API run, and then streaming the response. It's a convenience method for initiating a new interaction with streaming.
SOURCE: https://github.com/openai/openai-python/blob/main/helpers.md#_snippet_9

LANGUAGE: Python
CODE:
```
client.beta.threads.create_and_run_stream()
```

----------------------------------------

TITLE: Subscribing to ToolCall Lifecycle Events (Python)
DESCRIPTION: These methods enable subscription to events related to the creation, incremental updates (delta), and completion of tool calls made by the Assistant. They are essential for monitoring and interacting with the assistant's use of external tools.
SOURCE: https://github.com/openai/openai-python/blob/main/helpers.md#_snippet_16

LANGUAGE: python
CODE:
```
def on_tool_call_created(self, tool_call: ToolCall)
def on_tool_call_delta(self, delta: ToolCallDelta, snapshot: ToolCall)
def on_tool_call_done(self, tool_call: ToolCall)
```

----------------------------------------

TITLE: Manual Pagination Control with `has_next_page` (Python)
DESCRIPTION: This example demonstrates how to manually control pagination using methods like `has_next_page()`, `next_page_info()`, and `get_next_page()`. It allows developers to explicitly check for the existence of subsequent pages and retrieve them, providing more granular control over the pagination process compared to automatic iteration. This snippet is designed for asynchronous usage but notes its applicability to synchronous contexts by removing `await`.
SOURCE: https://github.com/openai/openai-python/blob/main/README.md#_snippet_12

LANGUAGE: python
CODE:
```
first_page = await client.fine_tuning.jobs.list(
    limit=20,
)
if first_page.has_next_page():
    print(f"will fetch next page using these details: {first_page.next_page_info()}")
    next_page = await first_page.get_next_page()
    print(f"number of items we just fetched: {len(next_page.data)}")

# Remove `await` for non-async usage.
```

----------------------------------------

TITLE: API: Images - Edit Image
DESCRIPTION: Edits an image by applying a mask and a text prompt, allowing for inpainting or outpainting. This method enables precise modifications to existing images.
SOURCE: https://github.com/openai/openai-python/blob/main/api.md#_snippet_19

LANGUAGE: APIDOC
CODE:
```
POST /images/edits
client.images.edit(**params)
  params: Parameters for editing an image
Returns: ImagesResponse
```

----------------------------------------

TITLE: API: Audio Translations - Create
DESCRIPTION: Translates audio into text in a specified language using the OpenAI API. This method converts spoken language from an audio file into written text in a target language.
SOURCE: https://github.com/openai/openai-python/blob/main/api.md#_snippet_25

LANGUAGE: APIDOC
CODE:
```
POST /audio/translations
client.audio.translations.create(**params)
  params: Parameters for creating an audio translation
Returns: TranslationCreateResponse
```

----------------------------------------

TITLE: OpenAI Python Client Response Types
DESCRIPTION: Defines the various data types used for handling responses from the OpenAI API, including different event types, tool calls, and content structures.
SOURCE: https://github.com/openai/openai-python/blob/main/api.md#_snippet_71

LANGUAGE: python
CODE:
```
from openai.types.responses import (
    ComputerTool,
    EasyInputMessage,
    FileSearchTool,
    FunctionTool,
    Response,
    ResponseAudioDeltaEvent,
    ResponseAudioDoneEvent,
    ResponseAudioTranscriptDeltaEvent,
    ResponseAudioTranscriptDoneEvent,
    ResponseCodeInterpreterCallCodeDeltaEvent,
    ResponseCodeInterpreterCallCodeDoneEvent,
    ResponseCodeInterpreterCallCompletedEvent,
    ResponseCodeInterpreterCallInProgressEvent,
    ResponseCodeInterpreterCallInterpretingEvent,
    ResponseCodeInterpreterToolCall,
    ResponseComputerToolCall,
    ResponseComputerToolCallOutputItem,
    ResponseComputerToolCallOutputScreenshot,
    ResponseContent,
    ResponseContentPartAddedEvent,
    ResponseContentPartDoneEvent,
    ResponseCreatedEvent,
    ResponseError,
    ResponseErrorEvent,
    ResponseFailedEvent,
    ResponseFileSearchCallCompletedEvent,
    ResponseFileSearchCallInProgressEvent,
    ResponseFileSearchCallSearchingEvent,
    ResponseFileSearchToolCall,
    ResponseFormatTextConfig,
    ResponseFormatTextJSONSchemaConfig,
    ResponseFunctionCallArgumentsDeltaEvent,
    ResponseFunctionCallArgumentsDoneEvent,
    ResponseFunctionToolCall,
    ResponseFunctionToolCallItem,
    ResponseFunctionToolCallOutputItem,
    ResponseFunctionWebSearch,
    ResponseImageGenCallCompletedEvent,
    ResponseImageGenCallGeneratingEvent,
    ResponseImageGenCallInProgressEvent,
    ResponseImageGenCallPartialImageEvent,
    ResponseInProgressEvent,
    ResponseIncludable,
    ResponseIncompleteEvent,
    ResponseInput,
    ResponseInputAudio,
    ResponseInputContent,
    ResponseInputFile,
    ResponseInputImage,
    ResponseInputItem,
    ResponseInputMessageContentList,
    ResponseInputMessageItem,
    ResponseInputText,
    ResponseItem,
    ResponseMcpCallArgumentsDeltaEvent,
    ResponseMcpCallArgumentsDoneEvent,
    ResponseMcpCallCompletedEvent,
    ResponseMcpCallFailedEvent,
    ResponseMcpCallInProgressEvent,
    ResponseMcpListToolsCompletedEvent,
    ResponseMcpListToolsFailedEvent,
    ResponseMcpListToolsInProgressEvent,
    ResponseOutputAudio,
    ResponseOutputItem,
    ResponseOutputItemAddedEvent,
    ResponseOutputItemDoneEvent,
    ResponseOutputMessage,
    ResponseOutputRefusal,
    ResponseOutputText,
    ResponseOutputTextAnnotationAddedEvent,
    ResponsePrompt,
    ResponseQueuedEvent,
    ResponseReasoningDeltaEvent,
    ResponseReasoningDoneEvent,
    ResponseReasoningItem,
    ResponseReasoningSummaryDeltaEvent,
    ResponseReasoningSummaryDoneEvent,
    ResponseReasoningSummaryPartAddedEvent,
    ResponseReasoningSummaryPartDoneEvent,
    ResponseReasoningSummaryTextDeltaEvent,
    ResponseReasoningSummaryTextDoneEvent,
    ResponseRefusalDeltaEvent,
    ResponseRefusalDoneEvent,
    ResponseStatus,
    ResponseStreamEvent,
    ResponseTextConfig,
    ResponseTextDeltaEvent,
    ResponseTextDoneEvent,
    ResponseUsage,
    ResponseWebSearchCallCompletedEvent,
    ResponseWebSearchCallInProgressEvent,
    ResponseWebSearchCallSearchingEvent,
    Tool,
    ToolChoiceFunction,
    ToolChoiceOptions,
    ToolChoiceTypes,
    WebSearchTool,
)
```

----------------------------------------

TITLE: API: Models - Retrieve Model
DESCRIPTION: Retrieves information about a specific model by its ID from the OpenAI API. This method provides details such as the model's capabilities and availability.
SOURCE: https://github.com/openai/openai-python/blob/main/api.md#_snippet_31

LANGUAGE: APIDOC
CODE:
```
GET /models/{model}
client.models.retrieve(model)
  model: The ID of the model to retrieve
Returns: Model
```

----------------------------------------

TITLE: Asynchronous Auto-Pagination for List Methods (Python)
DESCRIPTION: This snippet shows asynchronous auto-pagination for OpenAI API list methods using `AsyncOpenAI`. Similar to its synchronous counterpart, iterating with `async for` over the list response automatically handles fetching all pages, making it suitable for non-blocking applications. It requires `asyncio` for execution.
SOURCE: https://github.com/openai/openai-python/blob/main/README.md#_snippet_11

LANGUAGE: python
CODE:
```
import asyncio
from openai import AsyncOpenAI

client = AsyncOpenAI()


async def main() -> None:
    all_jobs = []
    # Iterate through items across all pages, issuing requests as needed.
    async for job in client.fine_tuning.jobs.list(
        limit=20,
    ):
        all_jobs.append(job)
    print(all_jobs)


asyncio.run(main())
```

----------------------------------------

TITLE: Retrieving Final Chat Completion (Python)
DESCRIPTION: This snippet demonstrates how to retrieve the accumulated `ParsedChatCompletion` object from a chat completions stream after it has finished processing. It requires an active `client.beta.chat.completions.stream` instance.
SOURCE: https://github.com/openai/openai-python/blob/main/helpers.md#_snippet_3

LANGUAGE: Python
CODE:
```
async with client.beta.chat.completions.stream(...) as stream:
    ...

completion = await stream.get_final_completion()
print(completion.choices[0].message)
```

----------------------------------------

TITLE: API: OpenAI Completions Resource Methods
DESCRIPTION: Documents the API methods available for interacting with the OpenAI completions endpoint. It details how to create new text completions.
SOURCE: https://github.com/openai/openai-python/blob/main/api.md#_snippet_2

LANGUAGE: APIDOC
CODE:
```
client.completions.create(**params) -> Completion
  Method: POST /completions
  Description: Creates a new text completion.
  Parameters:
    params: Dictionary of parameters for completion creation.
  Returns:
    Completion: The created completion object.
```

----------------------------------------

TITLE: API: Files - Create File
DESCRIPTION: Creates a new file object on the OpenAI platform. This method accepts various parameters to define the file's content and purpose, returning a FileObject upon successful creation.
SOURCE: https://github.com/openai/openai-python/blob/main/api.md#_snippet_10

LANGUAGE: APIDOC
CODE:
```
POST /files
client.files.create(**params)
  params: Parameters for file creation (e.g., file content, purpose)
Returns: FileObject
```

----------------------------------------

TITLE: Creating a Run Stream for Existing Thread (Python)
DESCRIPTION: This method initiates a stream for an existing Assistant API run associated with a populated thread. It's used when you have an ongoing run and want to stream its response.
SOURCE: https://github.com/openai/openai-python/blob/main/helpers.md#_snippet_8

LANGUAGE: Python
CODE:
```
client.beta.threads.runs.stream()
```

----------------------------------------

TITLE: Subscribing to All Assistant Stream Events (Python)
DESCRIPTION: This method allows subscription to all raw events sent by the OpenAI streaming API for the Assistant. It provides a comprehensive way to monitor the entire lifecycle of an assistant's interaction, offering granular control over event handling.
SOURCE: https://github.com/openai/openai-python/blob/main/helpers.md#_snippet_11

LANGUAGE: python
CODE:
```
def on_event(self, event: AssistantStreamEvent)
```

----------------------------------------

TITLE: Python: Import Top-Level Chat Model Type
DESCRIPTION: Imports the base ChatModel type, which represents a model specifically designed for chat interactions.
SOURCE: https://github.com/openai/openai-python/blob/main/api.md#_snippet_3

LANGUAGE: python
CODE:
```
from openai.types import ChatModel
```

----------------------------------------

TITLE: OpenAI Vector Store Files API Reference
DESCRIPTION: API methods for managing individual files within a specific vector store. This includes operations like creating, retrieving, updating, listing, deleting, and accessing file content, as well as polling and uploading utilities.
SOURCE: https://github.com/openai/openai-python/blob/main/api.md#_snippet_47

LANGUAGE: APIDOC
CODE:
```
client.vector_stores.files:
  create(vector_store_id, **params) -> VectorStoreFile
    Method: POST /vector_stores/{vector_store_id}/files
  retrieve(file_id, *, vector_store_id) -> VectorStoreFile
    Method: GET /vector_stores/{vector_store_id}/files/{file_id}
  update(file_id, *, vector_store_id, **params) -> VectorStoreFile
    Method: POST /vector_stores/{vector_store_id}/files/{file_id}
  list(vector_store_id, **params) -> SyncCursorPage[VectorStoreFile]
    Method: GET /vector_stores/{vector_store_id}/files
  delete(file_id, *, vector_store_id) -> VectorStoreFileDeleted
    Method: DELETE /vector_stores/{vector_store_id}/files/{file_id}
  content(file_id, *, vector_store_id) -> SyncPage[FileContentResponse]
    Method: GET /vector_stores/{vector_store_id}/files/{file_id}/content
  create_and_poll(*args) -> VectorStoreFile
  poll(*args) -> VectorStoreFile
  upload(*args) -> VectorStoreFile
  upload_and_poll(*args) -> VectorStoreFile
```

----------------------------------------

TITLE: Handling Stream End Event (Python)
DESCRIPTION: This method defines the event handler for the conclusion of a streaming operation. It is the final event sent, signaling that the stream has completed its transmission.
SOURCE: https://github.com/openai/openai-python/blob/main/helpers.md#_snippet_17

LANGUAGE: python
CODE:
```
def on_end(self)
```

----------------------------------------

TITLE: API: Files - Retrieve File
DESCRIPTION: Retrieves a specific file object by its ID from the OpenAI platform. This method provides details about the file, such as its purpose and status.
SOURCE: https://github.com/openai/openai-python/blob/main/api.md#_snippet_11

LANGUAGE: APIDOC
CODE:
```
GET /files/{file_id}
client.files.retrieve(file_id)
  file_id: The ID of the file to retrieve
Returns: FileObject
```

----------------------------------------

TITLE: Waiting for Chat Completion Stream to Finish (Python)
DESCRIPTION: This snippet shows how to use the `.until_done()` method on a chat completions stream to pause execution until the stream has fully completed. It ensures all data has been processed before proceeding.
SOURCE: https://github.com/openai/openai-python/blob/main/helpers.md#_snippet_4

LANGUAGE: Python
CODE:
```
async with client.beta.chat.completions.stream(...) as stream:
    await stream.until_done()
    # stream is now finished
```

----------------------------------------

TITLE: Uploading Files to OpenAI with PathLike (Python)
DESCRIPTION: This example illustrates how to upload a file to the OpenAI API using a `PathLike` object. It uses `pathlib.Path` to specify the file and sets the `purpose` for the upload, such as 'fine-tune'.
SOURCE: https://github.com/openai/openai-python/blob/main/README.md#_snippet_15

LANGUAGE: Python
CODE:
```
from pathlib import Path
from openai import OpenAI

client = OpenAI()

client.files.create(
    file=Path("input.jsonl"),
    purpose="fine-tune",
)
```

----------------------------------------

TITLE: API: Files - Wait for Processing
DESCRIPTION: Utility method to wait for a file to finish processing on the OpenAI platform. This is useful for operations that require a file to be fully processed before further use.
SOURCE: https://github.com/openai/openai-python/blob/main/api.md#_snippet_16

LANGUAGE: APIDOC
CODE:
```
client.files.wait_for_processing(*args)
  args: Arguments for waiting on file processing
Returns: FileObject
```

----------------------------------------

TITLE: Accessing Raw HTTP Response Data in OpenAI Python Client
DESCRIPTION: This Python example illustrates how to access the raw HTTP response object, including headers, by prefixing API calls with `.with_raw_response`. It then demonstrates parsing the response to get the standard completion object.
SOURCE: https://github.com/openai/openai-python/blob/main/README.md#_snippet_24

LANGUAGE: python
CODE:
```
from openai import OpenAI

client = OpenAI()
response = client.chat.completions.with_raw_response.create(
    messages=[{
        "role": "user",
        "content": "Say this is a test",
    }],
    model="gpt-4o",
)
print(response.headers.get('X-My-Header'))

completion = response.parse()  # get the object that `chat.completions.create()` would have returned
print(completion)
```

----------------------------------------

TITLE: API: Moderations - Create
DESCRIPTION: Classifies content to detect harmful text or images using the OpenAI moderation API. This method helps ensure content adheres to safety guidelines.
SOURCE: https://github.com/openai/openai-python/blob/main/api.md#_snippet_29

LANGUAGE: APIDOC
CODE:
```
POST /moderations
client.moderations.create(**params)
  params: Parameters for creating a moderation request
Returns: ModerationCreateResponse
```

----------------------------------------

TITLE: OpenAI Container Files API Methods
DESCRIPTION: Defines the API endpoints and client methods for managing files associated with a specific container. This includes operations to create new files within a container, retrieve specific files by ID, list all files in a container, and delete files.
SOURCE: https://github.com/openai/openai-python/blob/main/api.md#_snippet_84

LANGUAGE: APIDOC
CODE:
```
client.containers.files.create(container_id, **params) -> FileCreateResponse (POST /containers/{container_id}/files)
client.containers.files.retrieve(file_id, *, container_id) -> FileRetrieveResponse (GET /containers/{container_id}/files/{file_id})
client.containers.files.list(container_id, **params) -> SyncCursorPage[FileListResponse] (GET /containers/{container_id}/files)
client.containers.files.delete(file_id, *, container_id) -> None (DELETE /containers/{container_id}/files/{file_id})
```

----------------------------------------

TITLE: Subscribing to RunStep Lifecycle Events (Python)
DESCRIPTION: These methods enable subscription to specific events related to the creation, incremental updates (delta), and completion of a RunStep. They are useful for tracking the progress and state changes of individual steps within an assistant's execution run.
SOURCE: https://github.com/openai/openai-python/blob/main/helpers.md#_snippet_12

LANGUAGE: python
CODE:
```
def on_run_step_created(self, run_step: RunStep)
def on_run_step_delta(self, delta: RunStepDelta, snapshot: RunStep)
def on_run_step_done(self, run_step: RunStep)
```

----------------------------------------

TITLE: API: Audio Speech - Create
DESCRIPTION: Generates audio from text using the OpenAI API's text-to-speech capabilities. This method converts written text into spoken audio.
SOURCE: https://github.com/openai/openai-python/blob/main/api.md#_snippet_27

LANGUAGE: APIDOC
CODE:
```
POST /audio/speech
client.audio.speech.create(**params)
  params: Parameters for creating audio speech
Returns: HttpxBinaryResponseContent
```

----------------------------------------

TITLE: OpenAI Python Client Responses API Methods
DESCRIPTION: Provides an overview of the API methods available for managing OpenAI responses, including creating, retrieving, deleting, and canceling responses.
SOURCE: https://github.com/openai/openai-python/blob/main/api.md#_snippet_72

LANGUAGE: APIDOC
CODE:
```
client.responses.create:
  Method: POST /responses
  Parameters:
    **params: (from src/openai/types/responses/response_create_params.py)
  Returns: Response (from ./src/openai/types/responses/response.py)
client.responses.retrieve:
  Method: GET /responses/{response_id}
  Parameters:
    response_id: The ID of the response
    **params: (from src/openai/types/responses/response_retrieve_params.py)
  Returns: Response (from ./src/openai/types/responses/response.py)
client.responses.delete:
  Method: DELETE /responses/{response_id}
  Parameters:
    response_id: The ID of the response
  Returns: None
client.responses.cancel:
  Method: POST /responses/{response_id}/cancel
  Parameters:
    response_id: The ID of the response
  Returns: Response (from ./src/openai/types/responses/response.py)
```

----------------------------------------

TITLE: Add to_dict and to_json Helper Methods to Models
DESCRIPTION: Helper methods `to_dict()` and `to_json()` have been added to model objects, facilitating easy conversion of model instances to dictionary and JSON string representations for serialization or inspection.
SOURCE: https://github.com/openai/openai-python/blob/main/CHANGELOG.md#_snippet_4

LANGUAGE: APIDOC
CODE:
```
ModelObject:
  methods:
    to_dict() -> dict: Converts the model instance to a dictionary.
    to_json() -> str: Converts the model instance to a JSON string.
```

----------------------------------------

TITLE: API: Images - Create Variation
DESCRIPTION: Creates a variation of a given image using the OpenAI API. This method allows generating new images based on an existing one, often used for creative iterations.
SOURCE: https://github.com/openai/openai-python/blob/main/api.md#_snippet_18

LANGUAGE: APIDOC
CODE:
```
POST /images/variations
client.images.create_variation(**params)
  params: Parameters for creating image variations
Returns: ImagesResponse
```

----------------------------------------

TITLE: OpenAI Evals Runs API Methods
DESCRIPTION: This section details the API methods for managing specific runs within an evaluation. It covers operations such as creating, retrieving, listing, deleting, and canceling evaluation runs, specifying their client calls, HTTP methods, and return types.
SOURCE: https://github.com/openai/openai-python/blob/main/api.md#_snippet_78

LANGUAGE: APIDOC
CODE:
```
client.evals.runs.create(eval_id, **params) -> RunCreateResponse
  HTTP Method: POST
  Path: /evals/{eval_id}/runs

client.evals.runs.retrieve(run_id, *, eval_id) -> RunRetrieveResponse
  HTTP Method: GET
  Path: /evals/{eval_id}/runs/{run_id}

client.evals.runs.list(eval_id, **params) -> SyncCursorPage[RunListResponse]
  HTTP Method: GET
  Path: /evals/{eval_id}/runs

client.evals.runs.delete(run_id, *, eval_id) -> RunDeleteResponse
  HTTP Method: DELETE
  Path: /evals/{eval_id}/runs/{run_id}

client.evals.runs.cancel(run_id, *, eval_id) -> RunCancelResponse
  HTTP Method: POST
  Path: /evals/{eval_id}/runs/{run_id}
```

----------------------------------------

TITLE: Increase Default HTTP Connection Limits
DESCRIPTION: The default `max_connections` for HTTP clients has been increased to 1000 and `max_keepalive_connections` to 100, improving performance and concurrency for API requests.
SOURCE: https://github.com/openai/openai-python/blob/main/CHANGELOG.md#_snippet_10

LANGUAGE: APIDOC
CODE:
```
DefaultHttpxClient / DefaultAsyncHttpxClient:
  configuration:
    max_connections: 1000 (default)
    max_keepalive_connections: 100 (default)
```

----------------------------------------

TITLE: Add Temperature Parameter to API Endpoints
DESCRIPTION: A `temperature` parameter has been added to relevant API endpoints, allowing control over the randomness of model outputs, with higher values yielding more diverse results.
SOURCE: https://github.com/openai/openai-python/blob/main/CHANGELOG.md#_snippet_9

LANGUAGE: APIDOC
CODE:
```
API Endpoint:
  parameters:
    temperature: float (optional) - Controls randomness. Higher values mean more random outputs. Range: 0.0 to 2.0.
```

----------------------------------------

TITLE: Making Custom/Undocumented HTTP Requests with OpenAI Python Client
DESCRIPTION: This Python example shows how to make requests to undocumented API endpoints using generic HTTP methods like `client.post`. It demonstrates sending a custom body and casting the response to an `httpx.Response` object, respecting client options like retries.
SOURCE: https://github.com/openai/openai-python/blob/main/README.md#_snippet_26

LANGUAGE: python
CODE:
```
import httpx

response = client.post(
    "/foo",
    cast_to=httpx.Response,
    body={"my_param": True},
)

print(response.headers.get("x-foo"))
```

----------------------------------------

TITLE: OpenAI Vector Store File Batches API Reference
DESCRIPTION: API methods for managing batches of files within a specific vector store. This includes operations like creating, retrieving, canceling, and listing files within a batch, as well as polling utilities.
SOURCE: https://github.com/openai/openai-python/blob/main/api.md#_snippet_49

LANGUAGE: APIDOC
CODE:
```
client.vector_stores.file_batches:
  create(vector_store_id, **params) -> VectorStoreFileBatch
    Method: POST /vector_stores/{vector_store_id}/file_batches
  retrieve(batch_id, *, vector_store_id) -> VectorStoreFileBatch
    Method: GET /vector_stores/{vector_store_id}/file_batches/{batch_id}
  cancel(batch_id, *, vector_store_id) -> VectorStoreFileBatch
    Method: POST /vector_stores/{vector_store_id}/file_batches/{batch_id}/cancel
  list_files(batch_id, *, vector_store_id, **params) -> SyncCursorPage[VectorStoreFile]
    Method: GET /vector_stores/{vector_store_id}/file_batches/{batch_id}/files
  create_and_poll(*args) -> VectorStoreFileBatch
  poll(*args) -> VectorStoreFileBatch
  upload_and_poll(*args) -> VectorStoreFileBatch
```

----------------------------------------

TITLE: OpenAI Evals Run Output Items API Methods
DESCRIPTION: This section describes the API methods for accessing individual output items from an evaluation run. It includes operations for retrieving a specific output item and listing all output items for a given run, detailing their client calls, HTTP methods, and return types.
SOURCE: https://github.com/openai/openai-python/blob/main/api.md#_snippet_80

LANGUAGE: APIDOC
CODE:
```
client.evals.runs.output_items.retrieve(output_item_id, *, eval_id, run_id) -> OutputItemRetrieveResponse
  HTTP Method: GET
  Path: /evals/{eval_id}/runs/{run_id}/output_items/{output_item_id}

client.evals.runs.output_items.list(run_id, *, eval_id, **params) -> SyncCursorPage[OutputItemListResponse]
  HTTP Method: GET
  Path: /evals/{eval_id}/runs/{run_id}/output_items
```

----------------------------------------

TITLE: Subscribing to Image File Completion Event (Python)
DESCRIPTION: This method provides an event handler specifically for when an image file is fully available. Unlike text, image files are not streamed incrementally, so this event signals their completion and readiness for use.
SOURCE: https://github.com/openai/openai-python/blob/main/helpers.md#_snippet_15

LANGUAGE: python
CODE:
```
def on_image_file_done(self, image_file: ImageFile)
```

----------------------------------------

TITLE: OpenAI Thread Runs API Methods
DESCRIPTION: Defines the available methods for interacting with the OpenAI Thread Runs API, including operations for creating, retrieving, updating, listing, canceling, and submitting tool outputs for runs.
SOURCE: https://github.com/openai/openai-python/blob/main/api.md#_snippet_60

LANGUAGE: APIDOC
CODE:
```
client.beta.threads.runs.create(thread_id, **params) -> Run
  HTTP Method: POST
  Endpoint: /threads/{thread_id}/runs
  Description: Creates a new run for a given thread.

client.beta.threads.runs.retrieve(run_id, *, thread_id) -> Run
  HTTP Method: GET
  Endpoint: /threads/{thread_id}/runs/{run_id}
  Description: Retrieves a specific run by ID for a given thread.

client.beta.threads.runs.update(run_id, *, thread_id, **params) -> Run
  HTTP Method: POST
  Endpoint: /threads/{thread_id}/runs/{run_id}
  Description: Updates an existing run by ID for a given thread.

client.beta.threads.runs.list(thread_id, **params) -> SyncCursorPage[Run]
  HTTP Method: GET
  Endpoint: /threads/{thread_id}/runs
  Description: Lists all runs for a given thread.

client.beta.threads.runs.cancel(run_id, *, thread_id) -> Run
  HTTP Method: POST
  Endpoint: /threads/{thread_id}/runs/{run_id}/cancel
  Description: Cancels a specific run by ID for a given thread.

client.beta.threads.runs.submit_tool_outputs(run_id, *, thread_id, **params) -> Run
  HTTP Method: POST
  Endpoint: /threads/{thread_id}/runs/{run_id}/submit_tool_outputs
  Description: Submits tool outputs for a run that requires action.

client.beta.threads.runs.create_and_poll(*args) -> Run
  Description: Creates and runs a thread, then polls for its completion.

client.beta.threads.runs.create_and_stream(*args) -> AssistantStreamManager[AssistantEventHandler] | AssistantStreamManager[AssistantEventHandlerT]
  Description: Creates and runs a thread, streaming events.

client.beta.threads.runs.poll(*args) -> Run
  Description: Polls for the completion of a specific run.

client.beta.threads.runs.stream(*args) -> AssistantStreamManager[AssistantEventHandler] | AssistantStreamManager[AssistantEventHandlerT]
  Description: Streams events for a specific run.

client.beta.threads.runs.submit_tool_outputs_and_poll(*args) -> Run
  Description: Submits tool outputs for a run and then polls for its completion.

client.beta.threads.runs.submit_tool_outputs_stream(*args) -> AssistantStreamManager[AssistantEventHandler] | AssistantStreamManager[AssistantEventHandlerT]
  Description: Submits tool outputs for a run and streams events.
```

----------------------------------------

TITLE: OpenAI Beta Threads Runs Steps API Methods
DESCRIPTION: API methods for interacting with run steps within OpenAI's beta threads. Includes operations for retrieving a specific run step and listing all run steps for a given run.
SOURCE: https://github.com/openai/openai-python/blob/main/api.md#_snippet_62

LANGUAGE: APIDOC
CODE:
```
GET /threads/{thread_id}/runs/{run_id}/steps/{step_id}
client.beta.threads.runs.steps.retrieve(step_id, *, thread_id, run_id, **params) -> RunStep
```

LANGUAGE: APIDOC
CODE:
```
GET /threads/{thread_id}/runs/{run_id}/steps
client.beta.threads.runs.steps.list(run_id, *, thread_id, **params) -> SyncCursorPage[RunStep]
```

----------------------------------------

TITLE: OpenAI Fine-tuning Job Management API Methods
DESCRIPTION: API methods for creating, retrieving, listing, canceling, pausing, and resuming fine-tuning jobs within the OpenAI API. These methods interact with the `/fine_tuning/jobs` endpoint.
SOURCE: https://github.com/openai/openai-python/blob/main/api.md#_snippet_36

LANGUAGE: APIDOC
CODE:
```
client.fine_tuning.jobs.create(**params) -> FineTuningJob
  POST /fine_tuning/jobs
  params: Parameters for job creation (src/openai/types/fine_tuning/job_create_params.py)

client.fine_tuning.jobs.retrieve(fine_tuning_job_id) -> FineTuningJob
  GET /fine_tuning/jobs/{fine_tuning_job_id}
  fine_tuning_job_id: The ID of the fine-tuning job to retrieve

client.fine_tuning.jobs.list(**params) -> SyncCursorPage[FineTuningJob]
  GET /fine_tuning/jobs
  params: Parameters for listing jobs (src/openai/types/fine_tuning/job_list_params.py)

client.fine_tuning.jobs.cancel(fine_tuning_job_id) -> FineTuningJob
  POST /fine_tuning/jobs/{fine_tuning_job_id}/cancel
  fine_tuning_job_id: The ID of the fine-tuning job to cancel

client.fine_tuning.jobs.list_events(fine_tuning_job_id, **params) -> SyncCursorPage[FineTuningJobEvent]
  GET /fine_tuning/jobs/{fine_tuning_job_id}/events
  fine_tuning_job_id: The ID of the fine-tuning job
  params: Parameters for listing events (src/openai/types/fine_tuning/job_list_events_params.py)

client.fine_tuning.jobs.pause(fine_tuning_job_id) -> FineTuningJob
  POST /fine_tuning/jobs/{fine_tuning_job_id}/pause
  fine_tuning_job_id: The ID of the fine-tuning job to pause

client.fine_tuning.jobs.resume(fine_tuning_job_id) -> FineTuningJob
  POST /fine_tuning/jobs/{fine_tuning_job_id}/resume
  fine_tuning_job_id: The ID of the fine-tuning job to resume
```

----------------------------------------

TITLE: OpenAI Realtime Transcription Sessions API Methods
DESCRIPTION: This section outlines the API methods for managing real-time transcription sessions. It describes the `create` method, used to initiate new transcription sessions, including its HTTP method, endpoint, and return type.
SOURCE: https://github.com/openai/openai-python/blob/main/api.md#_snippet_54

LANGUAGE: APIDOC
CODE:
```
POST /realtime/transcription_sessions
Client Call: client.beta.realtime.transcription_sessions.create(**params)
Returns: TranscriptionSession
```

----------------------------------------

TITLE: Enabling Info-Level Logging via Environment Variable
DESCRIPTION: This shell command enables info-level logging for the OpenAI Python client by setting the `OPENAI_LOG` environment variable to `info`. This allows for basic operational logging output.
SOURCE: https://github.com/openai/openai-python/blob/main/README.md#_snippet_22

LANGUAGE: shell
CODE:
```
$ export OPENAI_LOG=info
```

----------------------------------------

TITLE: API: Files - Get File Content (Binary)
DESCRIPTION: Retrieves the raw binary content of a specific file by its ID. This method is suitable for handling files like images or audio.
SOURCE: https://github.com/openai/openai-python/blob/main/api.md#_snippet_14

LANGUAGE: APIDOC
CODE:
```
GET /files/{file_id}/content
client.files.content(file_id)
  file_id: The ID of the file to retrieve content for
Returns: HttpxBinaryResponseContent (Binary content of the file)
```

----------------------------------------

TITLE: API: Files - Get File Content (String)
DESCRIPTION: Retrieves the content of a specific file by its ID as a string. This method is typically used for text-based files.
SOURCE: https://github.com/openai/openai-python/blob/main/api.md#_snippet_15

LANGUAGE: APIDOC
CODE:
```
GET /files/{file_id}/content
client.files.retrieve_content(file_id)
  file_id: The ID of the file to retrieve content for
Returns: str (Content of the file as a string)
```

----------------------------------------

TITLE: API: Files - List Files
DESCRIPTION: Lists all file objects uploaded to the OpenAI platform, optionally filtered by purpose. This method returns a paginated list of FileObject instances.
SOURCE: https://github.com/openai/openai-python/blob/main/api.md#_snippet_12

LANGUAGE: APIDOC
CODE:
```
GET /files
client.files.list(**params)
  params: Optional parameters for listing files (e.g., purpose filter)
Returns: SyncCursorPage[FileObject]
```

----------------------------------------

TITLE: API: Models - Delete Model
DESCRIPTION: Deletes a fine-tuned model from the OpenAI API. This action is irreversible and removes the specified model from your account.
SOURCE: https://github.com/openai/openai-python/blob/main/api.md#_snippet_33

LANGUAGE: APIDOC
CODE:
```
DELETE /models/{model}
client.models.delete(model)
  model: The ID of the model to delete
Returns: ModelDeleted
```

----------------------------------------

TITLE: API: Files - Delete File
DESCRIPTION: Deletes a specific file object by its ID from the OpenAI platform. This action is irreversible and returns a confirmation of deletion.
SOURCE: https://github.com/openai/openai-python/blob/main/api.md#_snippet_13

LANGUAGE: APIDOC
CODE:
```
DELETE /files/{file_id}
client.files.delete(file_id)
  file_id: The ID of the file to delete
Returns: FileDeleted
```

----------------------------------------

TITLE: OpenAI Fine-tuning Job Checkpoints API Methods
DESCRIPTION: API methods for listing checkpoints associated with a specific fine-tuning job within the OpenAI API. These methods interact with the `/fine_tuning/jobs/{fine_tuning_job_id}/checkpoints` endpoint.
SOURCE: https://github.com/openai/openai-python/blob/main/api.md#_snippet_38

LANGUAGE: APIDOC
CODE:
```
client.fine_tuning.jobs.checkpoints.list(fine_tuning_job_id, **params) -> SyncCursorPage[FineTuningJobCheckpoint]
  GET /fine_tuning/jobs/{fine_tuning_job_id}/checkpoints
  fine_tuning_job_id: The ID of the fine-tuning job
  params: Parameters for listing checkpoints (src/openai/types/fine_tuning/jobs/checkpoint_list_params.py)
```

----------------------------------------

TITLE: OpenAI Upload Parts API Methods
DESCRIPTION: This section details the method for managing individual parts of a file upload through the OpenAI Python client. It includes the operation for creating upload parts, along with its HTTP method, endpoint, and return type.
SOURCE: https://github.com/openai/openai-python/blob/main/api.md#_snippet_70

LANGUAGE: APIDOC
CODE:
```
client.uploads.parts.create(upload_id, **params) -> UploadPart
  HTTP Method: POST
  Endpoint: /uploads/{upload_id}/parts
```

----------------------------------------

TITLE: Import Vector Store Types for OpenAI
DESCRIPTION: This Python snippet imports a comprehensive set of types related to Vector Stores from the `openai.types` module. These types define the structure for vector store objects, various file chunking strategies (auto, static, other), and responses for vector store operations like deletion and search, facilitating robust and type-safe interaction with the Vector Stores API.
SOURCE: https://github.com/openai/openai-python/blob/main/api.md#_snippet_44

LANGUAGE: python
CODE:
```
from openai.types import (
    AutoFileChunkingStrategyParam,
    FileChunkingStrategy,
    FileChunkingStrategyParam,
    OtherFileChunkingStrategyObject,
    StaticFileChunkingStrategy,
    StaticFileChunkingStrategyObject,
    StaticFileChunkingStrategyObjectParam,
    VectorStore,
    VectorStoreDeleted,
    VectorStoreSearchResponse,
)
```

----------------------------------------

TITLE: OpenAI Uploads API Methods
DESCRIPTION: This section outlines the available methods for managing file uploads through the OpenAI Python client. It includes operations for creating, canceling, and completing uploads, along with their respective HTTP methods, endpoints, and return types.
SOURCE: https://github.com/openai/openai-python/blob/main/api.md#_snippet_68

LANGUAGE: APIDOC
CODE:
```
client.uploads.create(**params) -> Upload
  HTTP Method: POST
  Endpoint: /uploads

client.uploads.cancel(upload_id) -> Upload
  HTTP Method: POST
  Endpoint: /uploads/{upload_id}/cancel

client.uploads.complete(upload_id, **params) -> Upload
  HTTP Method: POST
  Endpoint: /uploads/{upload_id}/complete
```