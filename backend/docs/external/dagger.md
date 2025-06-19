TITLE: Publish Dagger Container Image to Private Registry
DESCRIPTION: Shows how to publish a just-in-time container image to a private registry like Docker Hub or GitHub Container Registry. It includes Dagger Function implementations in Go, Python, and TypeScript, and command-line examples for publishing with username and environment variable-based passwords.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_70

LANGUAGE: go
CODE:
```
file=./snippets/publish-image/go/main.go
```

LANGUAGE: python
CODE:
```
file=./snippets/publish-image/python/main.py
```

LANGUAGE: typescript
CODE:
```
file=./snippets/publish-image/typescript/index.ts
```

LANGUAGE: shell
CODE:
```
dagger -c 'publish docker.io user env://PASSWORD'
```

LANGUAGE: shell
CODE:
```
publish docker.io user env://PASSWORD
```

LANGUAGE: shell
CODE:
```
dagger call publish --registry=docker.io --username=user --password=env://PASSWORD
```

LANGUAGE: shell
CODE:
```
dagger -c 'publish gchr.io user env://PASSWORD'
```

LANGUAGE: shell
CODE:
```
publish gchr.io user env://PASSWORD
```

LANGUAGE: shell
CODE:
```
dagger call publish --registry=gchr.io --username=user --password=env://PASSWORD
```

----------------------------------------

TITLE: Consume and call Dagger modules from GitHub
DESCRIPTION: This example demonstrates how Dagger allows consuming modules directly from GitHub repositories without local installation. It shows how to call a Dagger Function from a remote module, such as `scan-image` from the `trivy` module.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/clients-cli.mdx#_snippet_3

LANGUAGE: shell
CODE:
```
dagger <<EOF
github.com/jpadams/daggerverse/trivy@v0.5.0 |
  scan-image ubuntu:latest
EOF
```

LANGUAGE: shell
CODE:
```
github.com/jpadams/daggerverse/trivy@v0.5.0 | scan-image ubuntu:latest
```

LANGUAGE: shell
CODE:
```
dagger -m github.com/jpadams/daggerverse/trivy@v0.5.0 call \
  scan-image --image-ref=ubuntu:latest
```

----------------------------------------

TITLE: Container withMountedSecret Method
DESCRIPTION: Retrieves this container plus a secret mounted into a file at the given path. Allows specifying the secret source, mount path, ownership, and file permissions.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/api/reference/index.html#_snippet_123

LANGUAGE: APIDOC
CODE:
```
Container.withMountedSecret(
  path: String!,
  source: SecretID!,
  owner: String,
  mode: Int,
  expand: Boolean
): Container!
  path: Location of the secret file (e.g., "/tmp/secret.txt").
  source: Identifier of the secret to mount.
  owner: A user:group to set for the mounted secret. The user and group can either be an ID (1000:1000) or a name (foo:bar). If the group is omitted, it defaults to the same as the user.
  mode: Permission given to the mounted secret (e.g., 0600). This option requires an owner to be set to be active.
  expand: Replace "${VAR}" or "$VAR" in the value of path according to the current environment variables defined in the container (e.g. "/$VAR/foo").
```

----------------------------------------

TITLE: Using variables in LLM prompts with Dagger
DESCRIPTION: Illustrates how to use variables within LLM prompts to interpolate results from other Dagger operations. This example demonstrates passing a source directory and an environment to the LLM, then prompting it to read a file and return specific content. It showcases how Dagger can integrate external data into LLM interactions.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/llm.mdx#_snippet_3

LANGUAGE: shell
CODE:
```
dagger <<EOF
source=\$(container |
  from alpine |
  with-directory /src https://github.com/dagger/dagger |
  directory /src)
environment=\$(env |
  with-directory-input 'source' \$source 'a directory with source code')
llm |
  with-env \$environment |
  with-prompt "The directory also has some tools available." |
  with-prompt "Use the tools in the directory to read the first paragraph of the README.md file in the directory." |
  with-prompt "Reply with only the selected text." |
  last-reply
EOF
```

LANGUAGE: shell
CODE:
```
source=$(container |
  from alpine |
  with-directory /src https://github.com/dagger/dagger |
  directory /src)
environment=$(env |
  with-directory-input 'source' $source 'a directory with source code')
llm |
  with-env $environment |
  with-prompt "The directory also has some tools available." |
  with-prompt "Use the tools in the directory to read the first paragraph of the README.md file in the directory." |
  with-prompt "Reply with only the selected text." |
  last-reply
```

----------------------------------------

TITLE: APIDOC: Dagger Tool - list_methods
DESCRIPTION: Provides a high-level summary of available methods, including name, required arguments, and return type. Can be called with an object type argument to learn its specific methods. Avoid repeated calls for the same object type.
SOURCE: https://github.com/dagger/dagger/blob/main/core/llm_docs.md#_snippet_1

LANGUAGE: APIDOC
CODE:
```
list_methods(object_type: Optional[str] = None):
  description: Discover what methods can be called.
  parameters:
    object_type:
      type: string
      description: (Optional) The object type to inspect for methods.
  returns:
    type: list
    description: A formatted list of methods with each method's name, required arguments, and return type.
  usage_notes: When encountering a new object type, call with the object type as an argument. Do not make repeated calls for the same object type.
```

----------------------------------------

TITLE: Dagger CLI: Initialize New Module Command Syntax
DESCRIPTION: This snippet shows the basic syntax for the `dagger init` command, used to create a new Dagger module at a specified path. It creates a `dagger.json` file, marking the module's root.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/reference/cli.mdx#_snippet_15

LANGUAGE: bash
CODE:
```
dagger init [options] [path]
```

----------------------------------------

TITLE: Publish Container Image to Docker Hub with Dagger
DESCRIPTION: This snippet demonstrates how to tag and publish a just-in-time container image to Docker Hub. It uses a specified username and a password retrieved from an environment variable, showcasing different Dagger command-line interfaces.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_72

LANGUAGE: shell
CODE:
```
dagger -c 'publish docker.io user env://PASSWORD'
```

LANGUAGE: shell
CODE:
```
publish docker.io user env://PASSWORD
```

LANGUAGE: shell
CODE:
```
dagger call publish --registry=docker.io --username=user --password=env://PASSWORD
```

----------------------------------------

TITLE: Initialize and Develop Dagger Module
DESCRIPTION: This snippet demonstrates how to initialize a new Dagger module using `dagger init` and then set up the development environment for a specific SDK using `dagger develop`. The `dagger.json` configuration file is created, and sample source code is generated. Note that `dagger develop` regenerates code based on dependencies and API versions, which might lead to unexpected results if there are significant changes.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/clients-sdk.mdx#_snippet_0

LANGUAGE: Go
CODE:
```
dagger init --name=my-module
dagger develop --sdk=go
```

LANGUAGE: Python
CODE:
```
dagger init --name=my-module
dagger develop --sdk=python
```

LANGUAGE: TypeScript
CODE:
```
dagger init --name=my-module
dagger develop --sdk=typescript
```

LANGUAGE: PHP
CODE:
```
dagger init --name=my-module
dagger develop --sdk=php
```

LANGUAGE: Java
CODE:
```
dagger init --name=my-module
dagger develop --sdk=java
```

----------------------------------------

TITLE: Build and Publish Docker Image with OCI Labels using Dagger
DESCRIPTION: This snippet demonstrates how to build and publish a Docker image while adding OpenContainer Initiative (OCI) labels. Examples are provided for System shell, Dagger Shell, and Dagger CLI.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_50

LANGUAGE: shell
CODE:
```
dagger -c build
```

LANGUAGE: shell
CODE:
```
build
```

LANGUAGE: shell
CODE:
```
dagger call build
```

----------------------------------------

TITLE: Python Dagger Function for CI Workflow Orchestration
DESCRIPTION: This Python Dagger Function demonstrates a comprehensive CI workflow. It leverages a third-party Golang module for project setup, testing, and container image building. Subsequently, it publishes the built image using the core Dagger API and then performs a vulnerability scan on the image using a third-party Trivy module, showcasing cross-language module interoperability.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/features/modules.mdx#_snippet_0

LANGUAGE: python
CODE:
```
@function
async def ci(self, source: dagger.Directory) -> str:
    # Use third-party Golang module to configure project
    go_project = dag.golang().with_project(source)

    # Run Go tests using Golang module
    await go_project.test()

    # Get container with built binaries using Golang module
    image = await go_project.build_container()

    # Push image to a registry using core Dagger API
    ref = await image.publish("ttl.sh/demoapp:1h")

    # Scan image for vulnerabilites using third-party Trivy module
    return await dag.trivy().scan_container(dag.container().from_(ref))
```

----------------------------------------

TITLE: Container.publish Method
DESCRIPTION: Packages the current container state as an OCI image and publishes it to a specified registry. It returns the fully qualified address of the published image, including its digest.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/api/reference/index.html#_snippet_98

LANGUAGE: APIDOC
CODE:
```
Container.publish: String!
  Package the container state as an OCI image, and publish it to a registry
  Returns the fully qualified address of the published image, with digest
  Arguments:
    address: String!
      The OCI address to publish to
      Same format as "docker push". Example: "registry.example.com/user/repo:tag"
    platformVariants: [ContainerID!]
      Identifiers for other platform specific containers.
      Used for multi-platform image.
    forcedCompression: ImageLayerCompression
      Force each layer of the published image to use the specified compression algorithm.
      If this is unset, then if a layer already has a compressed blob in the engine's cache, that will be used (this can result in a mix of compression algorithms for different layers). If this is unset and a layer has no compressed blob in the engine's cache, then it will be compressed using Gzip.
```

----------------------------------------

TITLE: Clone Dagger example application with GitHub CLI
DESCRIPTION: This command uses the GitHub CLI to create a new public repository from the `dagger/hello-dagger-template` and then clones it, setting it as the current working directory. It's a quick way to get the example application setup.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/quickstart/ci/index.mdx#_snippet_0

LANGUAGE: shell
CODE:
```
gh repo create hello-dagger --template dagger/hello-dagger-template --public --clone
cd hello-dagger
```

----------------------------------------

TITLE: Configure LLM Environment and Prompt for Python Development
DESCRIPTION: These examples demonstrate how to configure a Dagger LLM environment to provision a container with Python development tools. The LLM is given an Alpine base container as input and prompted to install the necessary tools, with the resulting container available as an output. Two methods are shown: interactive Dagger Shell and a system shell heredoc.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/features/llm.mdx#_snippet_0

LANGUAGE: shell
CODE:
```
base=$(container | from alpine)
env=$(env | with-container-input 'base' $base 'a base container' | with-container-output 'python-dev' 'a container with python dev tools')
llm | with-env $env | with-prompt "You have an alpine container. Install tools to develop with Python." | env | output python-dev | as-container | terminal
```

LANGUAGE: shell
CODE:
```
dagger <<EOF
base=\$(container | from alpine)
env=\$(env |
  with-container-input 'base' \$base 'a base container' |
  with-container-output 'python-dev' 'a container with python dev tools')
llm |
  with-env \$env |
  with-prompt "You have an alpine container. Install tools to develop with Python." |
  env |
  output python-dev |
  as-container |
  terminal
EOF
```

----------------------------------------

TITLE: Publish Dagger Container to Registry
DESCRIPTION: This example demonstrates publishing a `Container` object as a new image to a specified container registry using the `Container.publish()` API method. The registry address is passed via the `--address` argument, and the return value is the image address in the registry. Here, a Wolfi container is published to `ttl.sh`.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/chaining.mdx#_snippet_15

LANGUAGE: System shell
CODE:
```
dagger -c 'github.com/dagger/dagger/modules/wolfi@v0.16.2 | container | publish ttl.sh/my-wolfi'
```

LANGUAGE: Dagger Shell
CODE:
```
github.com/dagger/dagger/modules/wolfi@v0.16.2 | container | publish ttl.sh/my-wolfi
```

LANGUAGE: Dagger CLI
CODE:
```
dagger -m github.com/dagger/dagger/modules/wolfi@v0.16.2 call container publish --address=ttl.sh/my-wolfi
```

----------------------------------------

TITLE: Build and Publish Docker Image with Dagger from Existing Dockerfile
DESCRIPTION: This snippet demonstrates how to build and publish a Docker image using Dagger, sourcing the build context from a remote Git repository containing a Dockerfile. Examples are provided for System shell, Dagger Shell, and Dagger CLI.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_47

LANGUAGE: shell
CODE:
```
dagger -c 'build https://github.com/dockersamples/python-flask-redis'
```

LANGUAGE: shell
CODE:
```
build https://github.com/dockersamples/python-flask-redis
```

LANGUAGE: shell
CODE:
```
dagger call build --src="https://github.com/dockersamples/python-flask-redis"
```

----------------------------------------

TITLE: Deploy Container to Google Cloud Run using Dagger CLI
DESCRIPTION: This example demonstrates the simplest option to deploy a containerized application on Google Cloud Run by directly calling the `create-service` Dagger Function using the Dagger CLI. It requires updating project, location, image, http-port, and credential arguments with the correct values and filesystem path.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/ci/integrations/google-cloud-run.mdx#_snippet_0

LANGUAGE: shell
CODE:
```
dagger -m github.com/vvaswani/daggerverse/google-cloud-run@v0.1.5 call create-service \
  --project=my-project \
  --location=us-central1 \
  --image=us-docker.pkg.dev/cloudrun/container/hello \
  --http-port=3000 \
  --credential=file://my-keyfile.json
```

----------------------------------------

TITLE: Pass Remote Git Repository (HTTPS) as Directory Argument
DESCRIPTION: Examples demonstrating how to use Dagger to access and process a remote Git repository over HTTPS by passing it as a Directory argument to a container. This showcases Dagger's ability to integrate external version-controlled sources directly into your pipelines.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/arguments.mdx#_snippet_11

LANGUAGE: shell
CODE:
```
dagger <<EOF
container |
  from alpine:latest |
  with-directory /src https://github.com/dagger/dagger |
  with-exec ls /src |
  stdout
EOF
```

LANGUAGE: shell
CODE:
```
container |
  from alpine:latest |
  with-directory /src https://github.com/dagger/dagger |
  with-exec ls /src |
  stdout
```

LANGUAGE: shell
CODE:
```
dagger core \
  container \
  from --address=alpine:latest \
  with-directory --path=/src --directory=https://github.com/dagger/dagger \
  with-exec --args="ls","/src" \
  stdout
```

----------------------------------------

TITLE: Publish container image using Dagger function chaining
DESCRIPTION: Illustrates chaining Dagger functions to pull an Alpine image, set an entrypoint, and publish it to a registry. This example uses `from`, `with-entrypoint`, and `publish`.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/index.mdx#_snippet_3

LANGUAGE: shell
CODE:
```
dagger <<EOF
container |
  from alpine:latest |
  with-entrypoint  cat /etc/os-release |
  publish ttl.sh/my-alpine
EOF
```

LANGUAGE: shell
CODE:
```
container |
  from alpine:latest |
  with-entrypoint  cat /etc/os-release |
  publish ttl.sh/my-alpine
```

LANGUAGE: shell
CODE:
```
dagger core container from --address="alpine:latest" \
  with-entrypoint --args="cat","/etc/os-release" \
  publish --address="ttl.sh/my-alpine"
```

----------------------------------------

TITLE: CLI: Copy, Modify, and List Directory Contents in Container
DESCRIPTION: Demonstrates copying a public GitHub repository to '/src' in a Dagger container, adding a file, and then listing the contents of the modified directory using Dagger CLI commands.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_11

LANGUAGE: shell
CODE:
```
dagger -c 'copy-and-modify-directory https://github.com/dagger/dagger#main | directory /src | entries'
```

LANGUAGE: shell
CODE:
```
copy-and-modify-directory https://github.com/dagger/dagger#main | directory /src | entries
```

LANGUAGE: shell
CODE:
```
dagger call \
  copy-and-modify-directory --source=https://github.com/dagger/dagger#main \
  directory --path=/src \
  entries
```

----------------------------------------

TITLE: Declare Dagger Interfaces (Go, Python, TypeScript)
DESCRIPTION: Learn how to define interfaces in Dagger SDKs for Go, Python, and TypeScript. Interfaces allow modules to accept arbitrary values from other modules without tight coupling to concrete types. This section provides examples of defining a `Fooer` interface with a `foo` function in each language, along with specific signature requirements for scalar/array returns (Go: `context.Context` and `error`; Python: `async`; TypeScript: `async` and `Promise<T>`). Argument names must translate to GraphQL field arguments.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/interfaces.mdx#_snippet_0

LANGUAGE: go
CODE:
```
package main

import (
	"context"
	"dagger.io/dagger"
)

type Fooer interface {
	DaggerObject
	Foo(ctx context.Context) (string, error)
}
```

LANGUAGE: python
CODE:
```
import dagger
from typing import Protocol

@dagger.interface
class Fooer(Protocol):
    async foo(self) -> str:
```

LANGUAGE: typescript
CODE:
```
import { DaggerObject } from "@dagger.io/dagger";

interface Fooer extends DaggerObject {
  foo(): Promise<string>;
}
```

----------------------------------------

TITLE: Install Dagger Golang Module
DESCRIPTION: Installs the `dagger-modules/golang` module, which provides functionality for building Go projects, as a dependency for a more complex Dagger Function.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/module-dependencies.mdx#_snippet_3

LANGUAGE: shell
CODE:
```
dagger install github.com/kpenfound/dagger-modules/golang@v0.2.0
```

----------------------------------------

TITLE: Pre-call File Exclusion with Dagger Ignore Annotations
DESCRIPTION: Demonstrates how to use pre-call ignore patterns with Dagger's annotations or functions to exclude specific files or directories from being uploaded to the Dagger Engine. This is useful for preventing unnecessary data transfer, such as test files, build artifacts, or dependency directories like 'node_modules' or '.git' metadata.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/fs-filters.mdx#_snippet_3

LANGUAGE: go
CODE:
```
// exclude Git metadata
Ignore([".git", "**/.gitignore"])
```

LANGUAGE: typescript
CODE:
```
// exclude Mocha tests
@argument({ ignore: ["**.spec.ts"] })

// exclude binaries
@argument({ ignore: ["bin"] })

// exclude Python dependencies
@argument({ ignore: ["**/.venv", "**/__pycache__"] })

// exclude Node.js dependencies
@argument({ ignore: ["**/node_modules"] })

// exclude Git metadata
@argument({ ignore: [".git", "**/.gitignore"] })
```

LANGUAGE: php
CODE:
```
// exclude PHPUnit tests and test data
#[Ignore('tests/', '.phpunit.cache', '.phpunit.result.cache')]

// exclude binaries
#[Ignore('bin')]

// exclude Composer dependencies
#[Ignore('vendor/')]

// exclude Node.js dependencies
#[Ignore('**/node_modules')]

// exclude Git metadata
#[Ignore('.git/', '**/.gitignore')]
```

LANGUAGE: java
CODE:
```
// exclude Java tests and test data
@Ignore({"src/test"})

// exclude binaries
@Ignore({"bin"})

// exclude Python dependencies
@Ignore({"**/.venv", "**/__pycache__"})

// exclude Node.js dependencies
@Ignore({"**/node_modules"})

// exclude Git metadata
@Ignore({".git", "**/.gitignore"})
```

----------------------------------------

TITLE: Append prompt to LLM context using LLM.withPrompt()
DESCRIPTION: Demonstrates how to append a simple text prompt to the LLM context using the `LLM.withPrompt()` API method. This method is used for direct, short prompts.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/llm.mdx#_snippet_0

LANGUAGE: shell
CODE:
```
dagger <<EOF
llm |
  with-prompt "What tools do you have available?"
EOF
```

LANGUAGE: shell
CODE:
```
llm |
  with-prompt "What tools do you have available?"
```

----------------------------------------

TITLE: Accessing Installed Dagger Module Functions
DESCRIPTION: Demonstrates how to call a function from an installed Dagger module (e.g., `hello`) using the pre-initialized `dag` Dagger client within your own module's code across various SDKs.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/module-dependencies.mdx#_snippet_2

LANGUAGE: go
CODE:
```
func (m *MyModule) Greeting(ctx context.Context) (string, error) {
  return dag.Hello().Hello(ctx)
}
```

LANGUAGE: python
CODE:
```
@function
async def greeting(self) -> str:
  return await dag.hello().hello()
```

LANGUAGE: typescript
CODE:
```
@func()
async greeting(): Promise<string> {
  return await dag.hello().hello()
}
```

LANGUAGE: php
CODE:
```
#[DaggerFunction]
public function greeting(): string
{
    return dag()->hello()->hello();
}
```

LANGUAGE: java
CODE:
```
@Function
public String greeting() throws ExecutionException, DaggerQueryException, InterruptedException {
    return dag().hello().hello();
}
```

----------------------------------------

TITLE: Dagger Container File System Mount and Copy Methods
DESCRIPTION: API documentation for Dagger's `Container` methods used to manage files and directories within containers. This includes methods for copying (`withDirectory`, `withFile`) and mounting (`withMountedDirectory`, `withMountedFile`) resources. Mounts are generally preferred for performance and resource efficiency, as they are not copied into the final image and changes are reflected only in the target directory.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/fs-filters.mdx#_snippet_9

LANGUAGE: APIDOC
CODE:
```
Container.withDirectory(): Returns a container plus a directory written at the given path
Container.withFile(): Returns a container plus a file written at the given path
Container.withMountedDirectory(): Returns a container plus a directory mounted at the given path
Container.withMountedFile(): Returns a container plus a file mounted at the given path
```

----------------------------------------

TITLE: Dagger Secret Type Definition
DESCRIPTION: The Secret type represents a reference to a sensitive value, such as an API key or password. It allows for handling secrets more securely than exposing the value directly.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger.html#_snippet_40

LANGUAGE: APIDOC
CODE:
```
Secret:
  description: A reference to a secret value, which can be handled more safely than the value itself.
```

----------------------------------------

TITLE: Update Dagger Module Dependency to Latest Version
DESCRIPTION: This command updates a dependency in your local Dagger module. You can specify the dependency by its name or its full GitHub path. If a branch or tag is specified (e.g., `github.com/path/name@branch/tag`), the command updates to the latest commit of that specific branch or tag. If no version is specified, it updates to the latest commit of the default branch.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/module-dependencies.mdx#_snippet_7

LANGUAGE: shell
CODE:
```
dagger update hello
dagger update github.com/shykes/daggerverse/hello
```

----------------------------------------

TITLE: Install PHP GraphQL client dependencies
DESCRIPTION: Commands to set up a new PHP project and install `gmostafa/php-graphql-client` using Composer for interacting with the Dagger API.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/clients-http.mdx#_snippet_2

LANGUAGE: shell
CODE:
```
mkdir my-project
cd my-project
composer require gmostafa/php-graphql-client
```

----------------------------------------

TITLE: Run Ollama with Dagger Function for AI Inference
DESCRIPTION: Demonstrates a more complex Dagger Function that sets up an Ollama server, pulls a model, and prompts it with a question. This function returns the response generated by the Ollama model based on the provided prompt.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/configuration/custom-runner.mdx#_snippet_7

LANGUAGE: shell
CODE:
```
dagger -m github.com/samalba/dagger-modules/nvidia-gpu call ollama-run --prompt "What color is the sky?"
```

----------------------------------------

TITLE: Append prompt from file using LLM.withPromptFile()
DESCRIPTION: Shows how to append a prompt to the LLM context by reading its content from a text file using the `LLM.withPromptFile()` API method. This is useful for longer or more complex prompts.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/llm.mdx#_snippet_1

LANGUAGE: shell
CODE:
```
dagger <<EOF
llm |
  with-prompt-file ./prompt.txt
EOF
```

LANGUAGE: shell
CODE:
```
llm |
  with-prompt-file ./prompt.txt
```

----------------------------------------

TITLE: Create Interdependent Dagger Services with Custom Hostnames
DESCRIPTION: Illustrates how to run two Dagger services that depend on each other, configuring them with custom hostnames (`svca`, `svcb`) for inter-service communication. Examples are provided for Go, Python, and TypeScript SDKs, along with Dagger CLI commands.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_69

LANGUAGE: go
CODE:
```
file=../api/snippets/services/create-interdependent-services/go/main.go
```

LANGUAGE: python
CODE:
```
file=../api/snippets/services/create-interdependent-services/python/main.py
```

LANGUAGE: typescript
CODE:
```
file=../api/snippets/services/create-interdependent-services/typescript/index.ts
```

LANGUAGE: shell
CODE:
```
dagger -c 'services | up --ports 8080:80'
```

LANGUAGE: shell
CODE:
```
services | up --ports 8080:80
```

LANGUAGE: shell
CODE:
```
dagger call services up --ports 8080:80
```

----------------------------------------

TITLE: Set Key in Persisted Redis Service with Dagger
DESCRIPTION: Demonstrates how to save data to a Redis service that uses a Dagger cache volume for persistence. This example sets the key 'foo' with the value '123' using different Dagger command-line interfaces.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_87

LANGUAGE: shell
CODE:
```
dagger -c 'set foo 123'
```

LANGUAGE: shell
CODE:
```
set foo 123
```

LANGUAGE: shell
CODE:
```
dagger call set --key=foo --value=123
```

----------------------------------------

TITLE: Create a simple Dagger workflow with core API
DESCRIPTION: This example demonstrates how to build a simple workflow using only the core Dagger API, without requiring a custom Dagger module. It shows how to fetch a base image, install Go, clone a repository, build an executable, and export the result.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/clients-cli.mdx#_snippet_0

LANGUAGE: shell
CODE:
```
dagger <<EOF
container |
  from cgr.dev/chainguard/wolfi-base |
  with-exec apk add go |
  with-directory /src https://github.com/golang/example#master |
  with-workdir /src/hello |
  with-exec -- go build -o hello . |
  file ./hello |
  export ./hello-from-dagger
EOF
```

LANGUAGE: shell
CODE:
```
container |
  from cgr.dev/chainguard/wolfi-base |
  with-exec apk add go |
  with-directory /src https://github.com/golang/example#master |
  with-workdir /src/hello |
  with-exec -- go build -o hello . |
  file ./hello |
  export ./hello-from-dagger
```

LANGUAGE: shell
CODE:
```
dagger core container from --address="cgr.dev/chainguard/wolfi-base" \
  with-exec --args="apk","add","go" \
  with-directory --path="/src" --directory="https://github.com/golang/example#master" \
  with-workdir --path="/src/hello" \
  with-exec --args="go","build","-o","hello","" \
  file --path="./hello" \
  export --path="./hello-from-dagger"
```

----------------------------------------

TITLE: Mount Local Host Directory to Container with Dagger
DESCRIPTION: This snippet demonstrates how to mount a local host directory (e.g., `/myapp`) into a Dagger container at the `/src` path. The command returns the modified container object. This is useful for providing local source code or assets to your containerized build or CI/CD pipeline.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_0

LANGUAGE: shell
CODE:
```
dagger -c 'mount-directory ./myapp/'
```

LANGUAGE: shell
CODE:
```
mount-directory ./myapp/
```

LANGUAGE: shell
CODE:
```
dagger call mount-directory --source=./myapp/
```

----------------------------------------

TITLE: Container withMountedFile Method
DESCRIPTION: Retrieves this container plus a file mounted at the given path. Allows specifying the source file, mount path, ownership, and environment variable expansion.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/api/reference/index.html#_snippet_122

LANGUAGE: APIDOC
CODE:
```
Container.withMountedFile(
  path: String!,
  source: FileID!,
  owner: String,
  expand: Boolean
): Container!
  path: Location of the mounted file (e.g., "/tmp/file.txt").
  source: Identifier of the mounted file.
  owner: A user or user:group to set for the mounted file. The user and group can either be an ID (1000:1000) or a name (foo:bar). If the group is omitted, it defaults to the same as the user.
  expand: Replace "${VAR}" or "$VAR" in the value of path according to the current environment variables defined in the container (e.g. "/$VAR/foo.txt").
```

----------------------------------------

TITLE: Install Dagger TypeScript SDK
DESCRIPTION: Installs the Dagger TypeScript SDK as a development dependency using npm, making it available for use in your project.
SOURCE: https://github.com/dagger/dagger/blob/main/sdk/typescript/README.md#_snippet_0

LANGUAGE: Shell
CODE:
```
npm install @dagger.io/dagger --save-dev
```

----------------------------------------

TITLE: Dagger CLI: Clone Private Git Repo as Directory Object
DESCRIPTION: This approach pre-resolves a private Git repository into a Dagger Directory object at the top-level call. This allows precise control over which repository, branch, or commit is made available to downstream modules, ensuring the module never directly accesses the SSH agent.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/remote-repositories.mdx#_snippet_2

LANGUAGE: bash
CODE:
```
dagger call clone --dir git@github.com:private/secret-repo@main
```

----------------------------------------

TITLE: Build Dagger CLI from source using function chaining
DESCRIPTION: Demonstrates how to chain Dagger functions to build the Dagger CLI from its source code and export the binary. This workflow uses `from`, `with-directory`, `with-workdir`, `with-exec`, `file`, and `export`.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/index.mdx#_snippet_2

LANGUAGE: shell
CODE:
```
dagger <<EOF
container |
  from golang:latest |
  with-directory /src https://github.com/dagger/dagger#main |
  with-workdir /src/cmd/dagger |
  with-exec -- go build -o dagger . |
  file ./dagger |
  export ./dagger.bin
EOF
```

LANGUAGE: shell
CODE:
```
container |
  from golang:latest |
  with-directory /src https://github.com/dagger/dagger#main |
  with-workdir /src/cmd/dagger |
  with-exec -- go build -o dagger . |
  file ./dagger |
  export ./dagger.bin
```

LANGUAGE: shell
CODE:
```
dagger core container from --address="golang:latest" \
  with-directory --path="/src" --directory="https://github.com/dagger/dagger#main" \
  with-workdir --path="/src/cmd/dagger" \
  with-exec --args="go","build","-o","dagger","." \
  file --path="./dagger" \
  export --path="./dagger.bin"
```

----------------------------------------

TITLE: Invoke Dagger with Alpine Example
DESCRIPTION: Demonstrates a basic Dagger invocation using a JSON input to build an Alpine image with 'curl' and execute a command to fetch 'https://dagger.io', outputting the first line of stdout.
SOURCE: https://github.com/dagger/dagger/blob/main/core/docs/2ku9n-getting_started.md#_snippet_1

LANGUAGE: console
CODE:
```
dagger -p examples/alpine/dagger.json do <<'EOF'
{
  alpine{
    build(pkgs:["curl"]) {
      exec(input: {args:["curl", "https://dagger.io"]}) {
        stdout(lines: 1)
      }
    }
  }
}
EOF
```

----------------------------------------

TITLE: Save Dagger Output to Filesystem
DESCRIPTION: This command exports the completed Dagger pipeline's output to the local filesystem, making the generated files accessible outside the Dagger environment.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/quickstart/agent/inproject.mdx#_snippet_15

LANGUAGE: shell
CODE:
```
$completed | export .
```

----------------------------------------

TITLE: Mount Private GitHub Repository to Container with Dagger
DESCRIPTION: This snippet illustrates how to mount a private GitHub repository (e.g., `user/foo`) into a Dagger container at `/src`. It uses an SSH URL for authentication, returning the modified container. Ensure your Dagger environment has the necessary SSH keys configured to access private repositories.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_2

LANGUAGE: shell
CODE:
```
dagger -c 'mount-directory ssh://git@github.com/user/foo#main'
```

LANGUAGE: shell
CODE:
```
mount-directory ssh://git@github.com/user/foo#main
```

LANGUAGE: shell
CODE:
```
dagger call mount-directory --source=ssh://git@github.com/user/foo#main
```

----------------------------------------

TITLE: Install and Scan Container with Dagger Modules
DESCRIPTION: This code snippet demonstrates how to install and use external Dagger modules, specifically the Wolfi container builder and the Trivy container scanner, to build and then scan a container. It showcases how Dagger Functions can interact across different programming languages.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/quickstart/basics/index.mdx#_snippet_13

LANGUAGE: go
CODE:
```
func (m *Basics) Check(ctx context.Context) (string, error) {
	ctr := dag.Wolfi().Container()
	return dag.Trivy().
		ScanContainer(ctx, ctr);
}
```

LANGUAGE: python
CODE:
```
@function
def check(self) -> str:
    ctr = dag.wolfi().container()
    return dag.trivy().scan_container(ctr)
```

LANGUAGE: typescript
CODE:
```
@func()
check(): string {
  let ctr = dag.wolfi().container()
  return dag.trivy().scanContainer(ctr);
}
```

LANGUAGE: php
CODE:
```
#[DaggerFunction]
public function check(): string
{
  $ctr = dag()
      ->wolfi()
      ->container();
  return dag()
      ->trivy()
      ->scanContainer($ctr);
}
```

LANGUAGE: java
CODE:
```
@Function
public String check()
    throws InterruptedException, ExecutionException, DaggerQueryException {
  Container ctr = dag()
      .wolfi()
      .container();
  return dag()
      .trivy()
      .scanContainer(ctr);
}
```

----------------------------------------

TITLE: Container Method: withEnvVariable
DESCRIPTION: Sets a new environment variable within the container. This allows configuring environment-dependent behavior for subsequent commands.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/api/reference/index.html#_snippet_113

LANGUAGE: APIDOC
CODE:
```
Method: withEnvVariable
Return Type: Container!
Description: Set a new environment variable in the container.
Parameters:
  name: String! - Name of the environment variable (e.g., "HOST").
  value: String! - Value of the environment variable. (e.g., "localhost").
  expand: Boolean - Replace "${VAR}" or "$VAR" in the value according to the current environment variables defined in the container (e.g. "/opt/bin:$PATH").
```

----------------------------------------

TITLE: Start NGINX Service on Host Port 80 with Dagger
DESCRIPTION: This snippet demonstrates how to convert a Dagger container into a service using `Container.asService()` and then start it, forwarding its default port (80) to the host's port 80 using `Service.up()`. This allows the service to be accessed directly from the Dagger host.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/chaining.mdx#_snippet_17

LANGUAGE: shell
CODE:
```
dagger -c 'github.com/kpenfound/dagger-modules/nginx@v0.1.0 | container | as-service | up'
```

LANGUAGE: shell
CODE:
```
github.com/kpenfound/dagger-modules/nginx@v0.1.0 | container | as-service | up
```

LANGUAGE: shell
CODE:
```
dagger -m github.com/dagger/dagger/modules/wolfi@v0.16.2 call container as-service up
```

----------------------------------------

TITLE: Initialize a new Dagger module for AI agent
DESCRIPTION: This command initializes a new Dagger module in the specified SDK (Go, Python, TypeScript, PHP, or Java) with the name 'coding-agent'. It generates the necessary files and boilerplate Dagger Functions for your AI agent.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/quickstart/agent/index.mdx#_snippet_1

LANGUAGE: go
CODE:
```
dagger init --sdk=go --name=coding-agent
```

LANGUAGE: python
CODE:
```
dagger init --sdk=python --name=coding-agent
```

LANGUAGE: typescript
CODE:
```
dagger init --sdk=typescript --name=coding-agent
```

LANGUAGE: php
CODE:
```
dagger init --sdk=php --name=coding-agent
```

LANGUAGE: java
CODE:
```
dagger init --sdk=java --name=coding-agent
```

----------------------------------------

TITLE: Connecting to Dagger Client
DESCRIPTION: Demonstrates a basic connection to the Dagger engine, establishing a GraphQL client session. Note that the session must be closed gracefully.
SOURCE: https://github.com/dagger/dagger/blob/main/sdk/CONTRIBUTING.md#_snippet_0

LANGUAGE: Pseudo
CODE:
```
client = dagger.Connect(dagger.Config())
```

----------------------------------------

TITLE: Initialize Node.js Project with TypeScript
DESCRIPTION: Creates a new directory for your project, initializes a Node.js project, installs TypeScript and ts-node as development dependencies, and sets up the basic TypeScript configuration.
SOURCE: https://github.com/dagger/dagger/blob/main/sdk/typescript/README.md#_snippet_1

LANGUAGE: Shell
CODE:
```
mkdir my-test-ts-project

# Init project (you may use yarn or pnpm)
npm init -y

# Add typescript
npm install typescript ts-node --save-dev

# Init typescript project
npx tsc --init
```

----------------------------------------

TITLE: Build and Publish Dagger Container Functions
DESCRIPTION: This example demonstrates how to split a container build and publish process into two smaller Dagger functions. The `build` function accepts an image string and returns a `Container` type, while the `publish` function accepts a `Container` type and returns the image identifier as a string, showcasing the use of arguments and return values with Dagger's core types.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/quickstart/basics/index.mdx#_snippet_12

LANGUAGE: go
CODE:
```
func (m *Basics) Build(
	// +default "alpine:latest"
	image string,
) *dagger.Container {
	return dag.Container().
		From(image).
		WithNewFile("/hi.txt", "Hello from Dagger!")
}

func (m *Basics) Publish(
	ctx context.Context,
	// +default "alpine:latest"
	image string,
) (string, error) {
	return m.Build(image).
		WithEntrypoint([]string{"cat", "/hi.txt"}).
		Publish(ctx, "ttl.sh/hello")
}
```

LANGUAGE: python
CODE:
```
@function
def build(self, image: str = "alpine:latest") -> dagger.Container:
    return (
        dag.container().from_(image).with_new_file("/hi.txt", "Hello from Dagger!")
    )

@function
async def publish(self, image: str = "alpine:latest") -> str:
    return await (
        self.build(image)
        .with_entrypoint(["cat", "/hi.txt"])
        .publish("ttl.sh/hello")
    )
```

LANGUAGE: typescript
CODE:
```
@func()
build(image = "alpine:latest"): Container {
  return dag
    .container()
    .from(image)
    .withNewFile("/hi.txt", "Hello from Dagger!")
}

@func()
async publish(image = "alpine:latest"): Promise<string> {
  return this
    .build(image)
    .withEntrypoint(["cat", "/hi.txt"])
    .publish("ttl.sh/hello")
}
```

LANGUAGE: php
CODE:
```
#[DaggerFunction]
public function build(string $image = 'alpine:latest'): Container
{
    return dag()
        ->container()
        ->from($image)
        ->withNewFile('/hi.txt', 'Hello from Dagger!');
}

#[DaggerFunction]
public function publish2(string $image = 'alpine:latest'): string
{
    return $this
        ->build($image)
        ->withEntrypoint(['cat', '/hi.txt'])
        ->publish('ttl.sh/hello');
}
```

LANGUAGE: java
CODE:
```
@Function
public Container build(@Default("alpine:latest") String image) {
  return dag()
      .container()
      .from("alpine:latest")
      .withNewFile("/hi.txt", "Hello from Dagger!");
}

@Function
public String publish2(@Default("alpine:latest") String image)
    throws InterruptedException, ExecutionException, DaggerQueryException {
  return this
      .build(image)
      .withEntrypoint(List.of("cat", "/hi.txt"))
      .publish("ttl.sh/hello");
}
```

----------------------------------------

TITLE: Cache npm Dependencies with Dagger Shell and CLI
DESCRIPTION: This example demonstrates how to use Dagger's cache volumes to speed up `npm install` operations. On the first run, dependencies are downloaded and cached. Subsequent runs will be significantly faster as Dagger reuses the cached dependencies. Examples are provided for System shell, Dagger Shell, and Dagger CLI.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/cache-volumes.mdx#_snippet_0

LANGUAGE: shell
CODE:
```
dagger <<EOF
container |
  from node:21 |
  with-directory /src https://github.com/dagger/hello-dagger |
  with-workdir /src |
  with-mounted-cache /root/.npm node-21 |
  with-exec npm install
EOF
```

LANGUAGE: shell
CODE:
```
container |
  from node:21 |
  with-directory /src https://github.com/dagger/hello-dagger |
  with-workdir /src |
  with-mounted-cache /root/.npm node-21 |
  with-exec npm install
```

LANGUAGE: shell
CODE:
```
dagger core container \
  from --address=node:21 \
  with-directory --path=/src --directory=https://github.com/dagger/hello-dagger \
  with-workdir --path=/src \
  with-mounted-cache --path=/root/.npm --cache=node-21 \
  with-exec --args="npm","install"
```

----------------------------------------

TITLE: Inject Secret into Dockerfile Build with Dagger
DESCRIPTION: This snippet demonstrates how to securely inject a secret into a Dockerfile build process using Dagger. The secret is automatically mounted at `/run/secrets/SECRET-ID` within the build container, allowing its use in build commands. It covers SDK examples and a sample Dockerfile.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_59

LANGUAGE: Go
CODE:
```
file=./snippets/secret-dockerfile/go/main.go
```

LANGUAGE: Python
CODE:
```
file=./snippets/secret-dockerfile/python/main.py
```

LANGUAGE: TypeScript
CODE:
```
file=./snippets/secret-dockerfile/typescript/index.ts
```

LANGUAGE: Dockerfile
CODE:
```
FROM alpine:3.17
RUN apk add curl
RUN --mount=type=secret,id=gh-secret \
    curl "https://api.github.com/repos/dagger/dagger/issues" \
        --header "Accept: application/vnd.github+json" \
        --header "Authorization: Bearer $(cat /run/secrets/gh-secret)"
```

LANGUAGE: shell
CODE:
```
dagger -c 'build . env://GITHUB_API_TOKEN'
```

LANGUAGE: shell
CODE:
```
build . env://GITHUB_API_TOKEN
```

LANGUAGE: shell
CODE:
```
dagger call build --source=. --secret=env://GITHUB_API_TOKEN
```

----------------------------------------

TITLE: Dagger Function: Get External Secret from 1Password
DESCRIPTION: Demonstrates how to retrieve a secret from 1Password using a secret reference in the format `op://VAULT-NAME/ITEM-NAME/[SECTION-NAME/]FIELD-NAME`. Dagger uses the configured 1Password integration to fetch the secret.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/arguments.mdx#_snippet_22

LANGUAGE: shell
CODE:
```
dagger -c 'github-api op://infra/github/credential'
```

LANGUAGE: shell
CODE:
```
github-api op://infra/github/credential
```

LANGUAGE: shell
CODE:
```
dagger call github-api --token=op://infra/github/credential
```

----------------------------------------

TITLE: API: build method (PHP)
DESCRIPTION: Initializes the container from a Dockerfile build, allowing specification of context, Dockerfile path, target, build arguments, and secrets.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Container.html#_snippet_36

LANGUAGE: APIDOC
CODE:
```
Method: Container build(Directory $context, string|null $dockerfile = 'Dockerfile', string|null $target = '', array|null $buildArgs = null, array|null $secrets = null, bool|null $noInit = false)
Description: Initializes this container from a Dockerfile build.
Parameters:
  $context: Directory
  $dockerfile: string|null
  $target: string|null
  $buildArgs: array|null
  $secrets: array|null
  $noInit: bool|null
Return Value: Container
```

----------------------------------------

TITLE: Execute Concurrent Dagger Function Tests
DESCRIPTION: Example of executing a Dagger Function that performs various tests by running other Dagger Functions concurrently. This snippet shows how to invoke the 'run-all-tests' function using different Dagger command-line interfaces.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_89

LANGUAGE: shell
CODE:
```
dagger -c 'my-module $(host | directory .) | run-all-tests'
```

LANGUAGE: shell
CODE:
```
my-module $(host | directory .) | run-all-tests
```

LANGUAGE: shell
CODE:
```
dagger call --source=. run-all-tests
```

----------------------------------------

TITLE: Add Git Repository as Directory Type to Dagger Container
DESCRIPTION: This example illustrates using Dagger's core `Directory` type to incorporate external content into a container. It initializes a new container, mounts the Dagger GitHub repository as a directory, and then lists its entries. This highlights how Dagger treats complex types like `Directory` as managed filesystem states, not just strings.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/index.mdx#_snippet_1

LANGUAGE: shell
CODE:
```
dagger <<EOF
container |
  with-directory /src https://github.com/dagger/dagger |
  directory /src |
  entries
EOF
```

LANGUAGE: shell
CODE:
```
container |
  with-directory /src https://github.com/dagger/dagger |
  directory /src |
  entries
```

LANGUAGE: shell
CODE:
```
dagger core container \
  with-directory --path=/src --directory=https://github.com/dagger/dagger \
  directory --path=/src \
  entries
```

----------------------------------------

TITLE: Install Dagger CLI Stable Release
DESCRIPTION: This snippet provides commands to install the latest stable release of the Dagger CLI across different operating systems. It covers Homebrew for macOS, the `install.sh` script for macOS and Linux, and Winget for Windows.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/partials/_install-cli.mdx#_snippet_0

LANGUAGE: shell
CODE:
```
brew install dagger/tap/dagger
```

LANGUAGE: shell
CODE:
```
curl -fsSL https://dl.dagger.io/dagger/install.sh | BIN_DIR=/usr/local/bin sh
```

LANGUAGE: shell
CODE:
```
curl -fsSL https://dl.dagger.io/dagger/install.sh | BIN_DIR=/usr/local/bin sudo -E sh
```

LANGUAGE: shell
CODE:
```
curl -fsSL https://dl.dagger.io/dagger/install.sh | BIN_DIR=$HOME/.local/bin sh
```

LANGUAGE: shell
CODE:
```
curl -fsSL https://dl.dagger.io/dagger/install.sh | BIN_DIR=/usr/local/bin sudo -E sh
```

LANGUAGE: powershell
CODE:
```
winget install Dagger.Cli
```

----------------------------------------

TITLE: Dagger CLI: `call` Subcommand Syntax
DESCRIPTION: Presents the basic usage for the `dagger call` subcommand, which is used to execute one or more Dagger functions, chaining them into a pipeline.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/reference/cli.mdx#_snippet_2

LANGUAGE: APIDOC
CODE:
```
dagger call [options]
```

----------------------------------------

TITLE: Container.publish() API Reference
DESCRIPTION: Packages the current container state as an OCI image and publishes it to a registry, returning the fully qualified address with digest.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Container.html#_snippet_56

LANGUAGE: APIDOC
CODE:
```
publish(address: string, platformVariants: array|null = null, forcedCompression: ImageLayerCompression|null = null, mediaTypes: ImageMediaTypes|null = null): string
  Description: Package the container state as an OCI image, and publish it to a registry
  Returns the fully qualified address of the published image, with digest
  Parameters:
    address: string
    platformVariants: array|null
    forcedCompression: ImageLayerCompression|null
    mediaTypes: ImageMediaTypes|null
  Returns: string
```

----------------------------------------

TITLE: Define a Custom Dagger Function to Publish an Alpine Container
DESCRIPTION: This custom Dagger Function encapsulates the workflow of creating an Alpine container, adding a 'hi.txt' file with a custom message, setting its entrypoint to display the message, and publishing it to 'ttl.sh/hello'. It is provided in multiple Dagger SDK languages for reusability and shareability.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/quickstart/basics/index.mdx#_snippet_10

LANGUAGE: go
CODE:
```
func (m *Basics) Publish(ctx context.Context) (string, error) {
	return dag.Container().
		From("alpine:latest").
		WithNewFile("/hi.txt", "Hello from Dagger!").
		WithEntrypoint([]string{"cat", "/hi.txt"}).
		Publish(ctx, "ttl.sh/hello")
}
```

LANGUAGE: python
CODE:
```
@function
async def publish(self) -> str:
    return await (
        dag.container()
        .from_("alpine:latest")
        .with_new_file("/hi.txt", "Hello from Dagger!")
        .with_entrypoint(["cat", "/hi.txt"])
        .publish("ttl.sh/hello")
    )
```

LANGUAGE: typescript
CODE:
```
@func()
async publish(): Promise<string> {
  return dag
    .container()
    .from("alpine:latest")
    .withNewFile("/hi.txt", "Hello from Dagger!")
    .withEntrypoint(["cat", "/hi.txt"])
    .publish("ttl.sh/hello")
}
```

LANGUAGE: php
CODE:
```
#[DaggerFunction]
public function publish(): string
{
    return dag()
        ->container()
        ->from('alpine:latest')
        ->withNewFile('/hi.txt', 'Hello from Dagger!')
        ->withEntrypoint(['cat', '/hi.txt'])
        ->publish('ttl.sh/hello');
}
```

LANGUAGE: java
CODE:
```
@Function
public String publish()
    throws InterruptedException, ExecutionException, DaggerQueryException {
  return dag()
      .container()
      .from("alpine:latest")
      .withNewFile("/hi.txt", "Hello from Dagger!")
      .withEntrypoint(List.of("cat", "/hi.txt"))
      .publish("ttl.sh/hello");
}
```

----------------------------------------

TITLE: Create a Dagger pipeline for cowsay in Python
DESCRIPTION: This Python example demonstrates how to define a Dagger pipeline. It builds a container based on `python:alpine`, installs `cowsay`, and then executes `cowsay` with a user-provided message, printing the result to stdout. This showcases basic container creation and command execution.
SOURCE: https://github.com/dagger/dagger/blob/main/sdk/python/README.md#_snippet_2

LANGUAGE: python
CODE:
```
import sys

import anyio
import dagger
from dagger import dag


async def main(args: list[str]):
    async with dagger.connection():
        # build container with cowsay entrypoint
        ctr = (
            dag.container()
            .from_("python:alpine")
            .with_exec(["pip", "install", "cowsay"])
        )

        # run cowsay with requested message
        result = await ctr.with_exec(["cowsay", *args]).stdout()

    print(result)


anyio.run(main, sys.argv[1:])
```

----------------------------------------

TITLE: Connect to Dagger and Get Container Output
DESCRIPTION: Illustrates a basic Rust application using the Dagger SDK. It connects to the Dagger engine, initializes a container from a Docker image, executes a command inside it, and prints the standard output. This example uses `tokio` for asynchronous operations and `eyre` for error handling.
SOURCE: https://github.com/dagger/dagger/blob/main/sdk/rust/crates/dagger-sdk/README.md#_snippet_2

LANGUAGE: rust
CODE:
```
#[tokio::main]
async fn main() -> eyre::Result<()> {
    let client = dagger_sdk::connect().await?;

    let version = client
        .container()
        .from("golang:1.19")
        .with_exec(vec!["go", "version"])
        .stdout().await?;

    println!("Hello from Dagger and {}", version.trim());

    Ok(())
}
```

----------------------------------------

TITLE: Dagger CLI: `init` Command Specific Options
DESCRIPTION: These options are specific to the `dagger init` command, allowing customization of included paths, license generation, module name, SDK installation, and source directory for the new module.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/reference/cli.mdx#_snippet_17

LANGUAGE: APIDOC
CODE:
```
--include strings   Paths to include when loading the module. Only needed when extra paths are required to build the module. They are expected to be relative to the directory containing the module's dagger.json file (the module source root).
      --license string    License identifier to generate. See https://spdx.org/licenses/ (default "Apache-2.0")
      --name string       Name of the new module (defaults to parent directory name)
      --sdk string        Optionally install a Dagger SDK
      --source string     Source directory used by the installed SDK. Defaults to module root
```

----------------------------------------

TITLE: Dagger GraphQL Query: Executing Command in Container
DESCRIPTION: This snippet illustrates the command execution phase within a Dagger GraphQL query. It requests the 'withExec' field of the 'Container' object, passing an array of arguments for the command. Dagger processes this by defining the command for execution and returning an updated 'Container' object.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/internals.mdx#_snippet_2

LANGUAGE: graphql
CODE:
```
query {
  container {
    from(address: "alpine:latest") {
      withExec(args: ["apk", "info"]) {
        ...
      }
    }
  }
}
```

----------------------------------------

TITLE: Expose Dagger HTTP Service to Host
DESCRIPTION: This snippet illustrates how to expose a Dagger-managed HTTP service directly to the host system. This capability allows clients on the host to communicate with services running within Dagger, which is particularly useful for testing ephemeral databases or accessing web UIs in a browser.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/services.mdx#_snippet_2

LANGUAGE: shell
CODE:
```
dagger -c 'http-service | up'
```

LANGUAGE: shell
CODE:
```
http-service | up
```

LANGUAGE: shell
CODE:
```
dagger call http-service up
```

----------------------------------------

TITLE: Dagger Container: `withMountedDirectory` Method
DESCRIPTION: Retrieves this container plus a directory mounted at the given path. This method requires specifying the mount path and the identifier of the directory to be mounted.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/api/reference/index.html#_snippet_121

LANGUAGE: APIDOC
CODE:
```
withMountedDirectory(
  path: String!,
  source: DirectoryID!
): Container!
  path: String! - Location of the mounted directory (e.g., "/mnt/directory").
  source: DirectoryID! - Identifier of the mounted directory.
```

----------------------------------------

TITLE: Copy directory with runtime filters to container (Go, Python, TypeScript)
DESCRIPTION: This Dagger Function accepts a Directory argument (local filesystem or remote Git repository) and copies it to the /src path in a container. It applies a filter pattern at call-time to exclude specified sub-directories and files, returning the modified container. This is an example of post-call filtering with directory filters.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_24

LANGUAGE: go
CODE:
```
file=./snippets/copy-filter-dir-post/go/main.go
```

LANGUAGE: python
CODE:
```
file=./snippets/copy-filter-dir-post/python/main.py
```

LANGUAGE: typescript
CODE:
```
file=./snippets/copy-filter-dir-post/typescript/index.ts
```

----------------------------------------

TITLE: Container Method: withDirectory
DESCRIPTION: Adds a directory to the container's filesystem. This method returns a new container snapshot with the specified directory and its contents, allowing for inclusion/exclusion patterns and ownership settings.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/api/reference/index.html#_snippet_111

LANGUAGE: APIDOC
CODE:
```
Method: withDirectory
Return Type: Container!
Description: Return a new container snapshot, with a directory added to its filesystem
Parameters:
  path: String! - Location of the written directory (e.g., "/tmp/directory").
  directory: DirectoryID! - Identifier of the directory to write
  exclude: [String!] - Patterns to exclude in the written directory (e.g. ["node_modules/**", ".gitignore", ".git/"]).
  include: [String!] - Patterns to include in the written directory (e.g. ["*.go", "go.mod", "go.sum"]).
  owner: String - A user:group to set for the directory and its contents. The user and group can either be an ID (1000:1000) or a name (foo:bar). If the group is omitted, it defaults to the same as the user.
  expand: Boolean - Replace "${VAR}" or "$VAR" in the value of path according to the current environment variables defined in the container (e.g. "/$VAR/foo").
```

----------------------------------------

TITLE: Dagger Shell Prompt Mode Example with LLM Interaction
DESCRIPTION: This example demonstrates how to use Dagger Shell's prompt mode to interact with an LLM. It shows an initial Dagger command to set up a container with source code, followed by natural language prompts to query the LLM about the code, its tests, and its functionality. This illustrates building a prompt chain for complex analysis within the Dagger Shell.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/features/llm.mdx#_snippet_1

LANGUAGE: shell
CODE:
```
source=$(container | from node | with-mounted-directory /src https://github.com/dagger/hello-dagger | with-workdir /src)

You have a container with source code in /src. Describe the source code.

Does the application have unit tests?

Find all the unit tests. Deduce what the application does. Describe it in one paragraph.
```

----------------------------------------

TITLE: Access Agent Output Container via Terminal
DESCRIPTION: Pipe the output of a Dagger Function, which is a Container, directly into an interactive terminal session. This allows for inspection of the agent's generated files and execution of the code within the container, leveraging Dagger's caching for efficiency.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/quickstart/agent/index.mdx#_snippet_6

LANGUAGE: Shell
CODE:
```
go-program "write a curl clone" | terminal
```

----------------------------------------

TITLE: Implement "all" function for parallel test execution
DESCRIPTION: This snippet shows how to implement an 'all' function that executes multiple test functions concurrently. It leverages language-specific concurrency primitives (e.g., conc/pool in Go, anyio in Python, Promise.all in TypeScript) to speed up test runs.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/module-tests.mdx#_snippet_9

LANGUAGE: go
CODE:
```
import "github.com/sourcegraph/conc/pool"

type Tests struct{}

func (m *Tests) All(ctx context.Context) error {
	p := pool.New().WithErrors().WithContext(ctx)

	p.Go(m.Hello)
	p.Go(m.CustomGreeting)

	return p.Wait()
}
```

LANGUAGE: python
CODE:
```
import anyio

@object_type
class Tests:
    @function
    async def all(self):
        async with anyio.create_task_group() as tg:
            tg.start_soon(self.first_test)
            tg.start_soon(self.second_test)
```

LANGUAGE: typescript
CODE:
```
@object()
export class Tests {
  @func()
  async all(): Promise<void> {
    await Promise.all([this.firstTest(), this.secondTest()]);
  }
}
```

----------------------------------------

TITLE: Dagger Container: `withExposedPort` Method
DESCRIPTION: Exposes a network port on the container, similar to the EXPOSE instruction in a Dockerfile, but with added support for health checks. This method serves purposes such as health checks, introspection when running services, and setting the EXPOSE OCI field during container publishing.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/api/reference/index.html#_snippet_116

LANGUAGE: APIDOC
CODE:
```
withExposedPort(
  port: Int!,
  protocol: NetworkProtocol,
  description: String,
  experimentalSkipHealthcheck: Boolean
): Container!
  port: Int! - Port number to expose. Example: 8080
  protocol: NetworkProtocol - Network protocol. Example: "tcp"
  description: String - Port description. Example: "payment API endpoint"
  experimentalSkipHealthcheck: Boolean - Skip the health check when run as a service.
```

----------------------------------------

TITLE: Define Dagger Functions with Attributes and Visibility in PHP
DESCRIPTION: Demonstrates various examples of `DaggerFunctions` and non-`DaggerFunctions` in PHP. It highlights the requirements for a public method to be recognized as a Dagger Function (public visibility and `#[DaggerFunction]` attribute) and how to add documentation using the `#[Doc]` attribute.
SOURCE: https://github.com/dagger/dagger/blob/main/sdk/php/runtime/template/README.md#_snippet_6

LANGUAGE: php
CODE:
```
<?php

namespace DaggerModule;

use Dagger\Attribute\DaggerFunction;
use Dagger\Attribute\DaggerObject;
use Dagger\Attribute\Doc;

#[DaggerObject]
class Example
{
    #[DaggerFunction]
    public function myCoolDaggerFunction(): void
    {
        /**
         * This is a Dagger Function:
         * - It has public visibility.
         * - It has the DaggerFunction Attribute.
         */
    }

    #[DaggerFunction]
    #[Doc('documentation for the function')]
    public function myDocumentedDaggerFunction(): void
    {
        /**
         * This is a Dagger Function:
         * - It has public visibility.
         * - It has the DaggerFunction Attribute.
         */
    }

    private function myPublicMethod(): void
    {
        /**
         * This is not a Dagger Function:
         * - It is missing the DaggerFunction Attribute.
         */
    }

    #[DaggerFunction]
    private function myPrivateMethodWithAPointlessAttribute(): void
    {
        /**
         * This is not a Dagger Function:
         * - It has private visibility.
         */
    }

    private function myPrivateMethod(): void
    {
        /**
         * This is not a Dagger Function:
         * - It has private visibility.
         * - It is missing the DaggerFunction Attribute.
         */
    }
}
```

----------------------------------------

TITLE: Configure OpenAI API Key with Dagger Secrets
DESCRIPTION: Example of storing an OpenAI API key in a .env file using Dagger's built-in secrets support, referencing a secret from 1Password.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/configuration/llm.mdx#_snippet_0

LANGUAGE: shell
CODE:
```
OPENAI_API_KEY="op://Private/OpenAI API Key/password"
```

----------------------------------------

TITLE: Invoke Dagger for Yarn Build
DESCRIPTION: Shows how to invoke Dagger to perform a Yarn build, passing a local directory as source and setting run arguments. Note: output will currently be encoded filesystem bytes.
SOURCE: https://github.com/dagger/dagger/blob/main/core/docs/2ku9n-getting_started.md#_snippet_2

LANGUAGE: console
CODE:
```
dagger -p examples/yarn/dagger.json do --local-dir source=. --set runArgs=build
```

----------------------------------------

TITLE: Execute Dagger Function to Set Single Environment Variable
DESCRIPTION: This example demonstrates how to invoke the Dagger Function that sets a single environment variable in a container. It shows commands for System shell, Dagger Shell, and Dagger CLI.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_85

LANGUAGE: shell
CODE:
```
dagger -c set-env-var
```

LANGUAGE: shell
CODE:
```
set-env-var
```

LANGUAGE: shell
CODE:
```
dagger call set-env-var
```

----------------------------------------

TITLE: Execute Dagger function to copy public Git repository with exclusions
DESCRIPTION: Shows how to use the `copy-directory-with-exclusions` Dagger function to copy the public `dagger/dagger` GitHub repository to `/src` in a container, excluding all Markdown files, and then list the contents of the directory.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_26

LANGUAGE: shell
CODE:
```
dagger <<EOF\ncopy-directory-with-exclusions https://github.com/dagger/dagger#main --exclude=*.md |\n  directory /src |\n  entries\nEOF
```

LANGUAGE: shell
CODE:
```
copy-directory-with-exclusions https://github.com/dagger/dagger#main --exclude=*.md | directory /src | entries
```

LANGUAGE: shell
CODE:
```
dagger call \n  copy-directory-with-exclusions --source=https://github.com/dagger/dagger#main --exclude=*.md \n  directory --path=/src \n  entries
```

----------------------------------------

TITLE: Python Example: Type-Safe Dagger Client API
DESCRIPTION: Shows the simplified, type-safe, and chainable Dagger client API. This abstraction hides GraphQL details, providing autocompletion and reducing typos for a better developer experience.
SOURCE: https://github.com/dagger/dagger/blob/main/sdk/CONTRIBUTING.md#_snippet_5

LANGUAGE: python
CODE:
```
result = await (
    client.container()
    .from_("python")
    .with_exec(["python", "-V"])
    .stdout()
)
print(result)
```

----------------------------------------

TITLE: Host: Create Tunnel to Service
DESCRIPTION: Establishes a network tunnel from the host to a Dagger service, allowing traffic forwarding. Supports native port mapping or explicit port forwarding rules.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/api/reference/index.html#_snippet_249

LANGUAGE: APIDOC
CODE:
```
Host:
  tunnel:
    description: Creates a tunnel that forwards traffic from the host to a service.
    arguments:
      service:
        type: "ServiceID!"
        description: Service to send traffic from the tunnel.
      native:
        type: "Boolean"
        description: "Map each service port to the same port on the host, as if the service were running natively.\nNote: enabling may result in port conflicts."
      ports:
        type: "[PortForward!]"
        description: "Configure explicit port forwarding rules for the tunnel.\nIf a port's frontend is unspecified or 0, a random port will be chosen by the host.\nIf no ports are given, all of the service's ports are forwarded. If native is true, each port maps to the same port on the host. If native is false, each port maps to a random port chosen by the host.\nIf ports are given and native is true, the ports are additive."
    returns: "Service!"
```

----------------------------------------

TITLE: Retrieve Host Directory ID
DESCRIPTION: This GraphQL query retrieves the unique identifier (ID) representing the current state of the host's working directory. The ID can be used to reference this specific directory state in subsequent Dagger operations.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/internals.mdx#_snippet_4

LANGUAGE: GraphQL
CODE:
```
query {
  host {
    directory(path: ".") {
      id
    }
  }
}
```

----------------------------------------

TITLE: Host: Access Directory
DESCRIPTION: Accesses a directory on the host machine, allowing for inclusion/exclusion patterns and cache control. This method returns a Directory object.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/api/reference/index.html#_snippet_244

LANGUAGE: APIDOC
CODE:
```
Host:
  directory:
    description: Accesses a directory on the host.
    arguments:
      path:
        type: "String!"
        description: Location of the directory to access (e.g., ".").
      exclude:
        type: "[String!]"
        description: Exclude artifacts that match the given pattern (e.g., ["node_modules/", ".git*"]).
      include:
        type: "[String!]"
        description: Include only artifacts that match the given pattern (e.g., ["app/", "package.*"]).
      noCache:
        type: "Boolean"
        description: If true, the directory will always be reloaded from the host.
    returns: "Directory!"
```

----------------------------------------

TITLE: Dagger Remote Module Reference Schemes
DESCRIPTION: Dagger supports various reference schemes for Dagger modules in remote repositories, covering HTTP(S) and SSH protocols. Authentication is handled via Git credential managers for HTTP(S) and SSH keys for SSH. Options for version specification and monorepo subpath access are also available.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/remote-repositories.mdx#_snippet_1

LANGUAGE: APIDOC
CODE:
```
Dagger Remote Module Reference Schemes:
  Protocol: HTTP(S)
    Scheme: Go-like ref style
    Authentication: Git credential manager
    Example: github.com/username/repo[/subdir][@version]
  Protocol: HTTP(S)
    Scheme: Git HTTP style
    Authentication: Git credential manager
    Example: https://github.com/username/repo.git[/subdir][@version]
  Protocol: SSH
    Scheme: SCP-like
    Authentication: SSH keys
    Example: git@github.com:username/repo.git[/subdir][@version]
  Protocol: SSH
    Scheme: Explicit SSH
    Authentication: SSH keys
    Example: ssh://git@github.com/username/repo.git[/subdir][@version]

Options:
- .git extension is optional for HTTP/explicit SSH refs (except GitLab private repos/subgroups).
- Monorepo support: Append /subpath.
- Version specification: Add @version (tag, branch, or full commit hash). Default branch if omitted.
```

----------------------------------------

TITLE: GraphQL Query for Lazy Go Build
DESCRIPTION: This GraphQL query defines a Dagger workflow to initialize a Go container, copy a source directory, set the working directory, and attempt to build a Go project. However, because the query only requests the container's `id` after the build step, Dagger's lazy evaluation optimizes away the `go build` command, as its output is not consumed.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/internals.mdx#_snippet_11

LANGUAGE: graphql
CODE:
```
query {
  container {
    from(address: "golang:latest") {
      withDirectory(path: "/src", directory: "YOUR-ID-HERE") {
        withWorkdir(path: "/src") {
          withExec(args: ["go", "build"]) {
            id
          }
        }
      }
    }
  }
}
```

----------------------------------------

TITLE: Dagger Function to exclude all but source code files
DESCRIPTION: This Dagger Function example demonstrates how to use the `ignore` parameter with `.gitignore` syntax to exclude all files in a given directory except for specific source code files. This is particularly useful for large monorepos where only a subset of the code is relevant to the Dagger Function, improving upload efficiency.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/fs-filters.mdx#_snippet_1

LANGUAGE: Go
CODE:
```
Code from file: ./snippets/fs-filters/pre-call/go/main.go
```

LANGUAGE: Python
CODE:
```
Code from file: ./snippets/fs-filters/pre-call/python/main.py
```

LANGUAGE: TypeScript
CODE:
```
Code from file: ./snippets/fs-filters/pre-call/typescript/index.ts
```

LANGUAGE: PHP
CODE:
```
Code from file: ./snippets/fs-filters/pre-call/php/src/MyModule.php
```

LANGUAGE: Java
CODE:
```
Code from file: ./snippets/fs-filters/pre-call/java/MyModule.java
```

----------------------------------------

TITLE: Pass GitHub PR URL to Dagger Function
DESCRIPTION: Demonstrates how to pass a GitHub pull request URL as an argument to a Dagger Function that accepts a Directory type, enabling direct testing of PR functionality.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/ci/integrations/github.mdx#_snippet_0

LANGUAGE: shell
CODE:
```
dagger call foo --directory=https://github.com/ORGANIZATION/REPOSITORY#pull/NUMBER/merge
```

----------------------------------------

TITLE: Define Dagger Services for Host Exposure in SDKs
DESCRIPTION: This snippet illustrates how to create an HTTP service within a Dagger Function that is intended to be exposed to the host environment. It provides the SDK implementations for defining such services.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_63

LANGUAGE: Go
CODE:
```
file=../api/snippets/services/expose-dagger-services-to-host/go/main.go
```

LANGUAGE: Python
CODE:
```
file=../api/snippets/services/expose-dagger-services-to-host/python/main.py
```

LANGUAGE: TypeScript
CODE:
```
file=../api/snippets/services/expose-dagger-services-to-host/typescript/index.ts
```

----------------------------------------

TITLE: Use Bound Dagger Services from Shell
DESCRIPTION: This snippet provides examples of how to send requests to a Dagger HTTP service that has been bound and instantiated by a different Dagger Function. It covers interactions from System Shell, Dagger Shell, and Dagger CLI.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_62

LANGUAGE: shell
CODE:
```
dagger -c get
```

LANGUAGE: shell
CODE:
```
get
```

LANGUAGE: shell
CODE:
```
dagger call get
```

----------------------------------------

TITLE: Initialize a Dagger module for CI pipeline
DESCRIPTION: This command bootstraps a new Dagger module in the application's root directory. It generates a `dagger.json` module metadata file and a `.dagger` directory containing boilerplate Dagger Functions, preparing the project for Dagger-based CI.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/quickstart/ci/index.mdx#_snippet_2

LANGUAGE: go
CODE:
```
dagger init --sdk=go --name=hello-dagger
```

LANGUAGE: python
CODE:
```
dagger init --sdk=python --name=hello-dagger
```

LANGUAGE: typescript
CODE:
```
dagger init --sdk=typescript --name=hello-dagger
```

LANGUAGE: php
CODE:
```
dagger init --sdk=php --name=hello-dagger
```

LANGUAGE: java
CODE:
```
dagger init --sdk=java --name=hello-dagger
```

----------------------------------------

TITLE: Cache Application Dependencies in Dagger Functions
DESCRIPTION: This Dagger Function utilizes a cache volume for application dependencies, enabling Dagger to reuse cached contents across multiple runs. This optimization significantly reduces execution time for builds that rely on external dependencies.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_81

LANGUAGE: Go
CODE:
```
file=./snippets/cache-dependencies/go/main.go
```

LANGUAGE: Python
CODE:
```
file=./snippets/cache-dependencies/python/main.py
```

LANGUAGE: TypeScript
CODE:
```
file=./snippets/cache-dependencies/typescript/index.ts
```

LANGUAGE: PHP
CODE:
```
file=./snippets/cache-dependencies/php/src/MyModule.php
```

----------------------------------------

TITLE: Container API: Mount Cache Volume (PHP/APIDOC)
DESCRIPTION: Retrieves this container plus a cache volume mounted at the given path.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Container.html#_snippet_75

LANGUAGE: APIDOC
CODE:
```
Container::withMountedCache(string $path, CacheVolume $cache, Directory|null $source = null, CacheSharingMode|null $sharing = null, string|null $owner = '', bool|null $expand = false)
  Description: Retrieves this container plus a cache volume mounted at the given path.
  Parameters:
    $path: string
    $cache: CacheVolume
    $source: Directory|null (default: null)
    $sharing: CacheSharingMode|null (default: null)
    $owner: string|null (default: '')
    $expand: bool|null (default: false)
  Returns: Container
```

----------------------------------------

TITLE: Call a Dagger module function
DESCRIPTION: Demonstrates how to invoke a specific function from a Dagger module using the Dagger CLI and capture its standard output.
SOURCE: https://github.com/dagger/dagger/blob/main/sdk/java/README.md#_snippet_2

LANGUAGE: console
CODE:
```
$ dagger call -q -m my-java-module container-echo --string-arg "hello dagger" stdout

hello dagger
```

----------------------------------------

TITLE: Execute `ls /etc/` in a Dagger container
DESCRIPTION: This snippet demonstrates chaining `Container.withExec()` to a Dagger container built with the Wolfi module to list the contents of the `/etc/` directory. It shows how to continue a workflow directly from the command-line using Dagger's function chaining.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/chaining.mdx#_snippet_0

LANGUAGE: shell
CODE:
```
dagger <<EOF
github.com/dagger/dagger/modules/wolfi@v0.16.2 |
  container |
  with-exec ls /etc/ |
  stdout
EOF
```

LANGUAGE: shell
CODE:
```
github.com/dagger/dagger/modules/wolfi@v0.16.2 |
  container |
  with-exec ls /etc/ |
  stdout
```

LANGUAGE: shell
CODE:
```
dagger -m github.com/dagger/dagger/modules/wolfi@v0.16.2 call \
  container \
  with-exec --args="ls","/etc/" \
  stdout
```

----------------------------------------

TITLE: withSecretVariable Method
DESCRIPTION: Set a new environment variable, using a secret value
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Container.html#_snippet_10

LANGUAGE: APIDOC
CODE:
```
Method: withSecretVariable
Parameters:
  $name: string
  $secret: Secret
Returns: Container
```

----------------------------------------

TITLE: Copy Remote GitHub File and Display Contents in Dagger
DESCRIPTION: Shows how to copy a file from a public GitHub repository into a Dagger container and then display its contents. This combines the file copy operation with content verification.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_23

LANGUAGE: shell
CODE:
```
dagger <<EOF\ncopy-file https://github.com/dagger/dagger.git#main:README.md |\n  file /src/README.md |\n  contents\nEOF
```

LANGUAGE: shell
CODE:
```
copy-file https://github.com/dagger/dagger.git#main:README.md | file /src/README.md | contents
```

LANGUAGE: shell
CODE:
```
dagger call \\
  copy-file --f=https://github.com/dagger/dagger.git#main:README.md \\
  file --path=/src/README.md \\
  contents
```

----------------------------------------

TITLE: Expose Dagger HTTP Service to Host
DESCRIPTION: Demonstrates how to expose an HTTP service instantiated by a Dagger Function to the host machine, either on its default port (8080) or a custom port (e.g., 9000). It includes commands for System shell, Dagger Shell, and Dagger CLI, followed by a curl command to access the service.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_64

LANGUAGE: shell
CODE:
```
dagger -c 'http-service | up'
```

LANGUAGE: shell
CODE:
```
http-service | up
```

LANGUAGE: shell
CODE:
```
dagger call http-service up
```

LANGUAGE: shell
CODE:
```
curl localhost:8080
```

LANGUAGE: shell
CODE:
```
dagger -c 'http-service | up --ports 9000:8080'
```

LANGUAGE: shell
CODE:
```
http-service | up --ports 9000:8080
```

LANGUAGE: shell
CODE:
```
dagger call http-service up --ports 9000:8080
```

LANGUAGE: shell
CODE:
```
curl localhost:9000
```

----------------------------------------

TITLE: Calling a Dagger Function from Shell
DESCRIPTION: This snippet demonstrates various ways to invoke a Dagger Function named 'get-user' using different shell environments. It includes examples for the system shell, interactive Dagger Shell, and the Dagger CLI, illustrating the command syntax for each.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/clients-sdk.mdx#_snippet_7

LANGUAGE: Shell
CODE:
```
dagger -c 'get-user'
```

LANGUAGE: Shell
CODE:
```
get-user
```

LANGUAGE: Shell
CODE:
```
dagger call get-user
```

----------------------------------------

TITLE: Container.publish() API Method
DESCRIPTION: Documentation for the `Container.publish()` API method, which publishes a Dagger Container object as a new image to a specified container registry.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/chaining.mdx#_snippet_16

LANGUAGE: APIDOC
CODE:
```
Container.publish(address: string)
  Description: Publishes the container as a new image to a specified container registry.
  Parameters:
    address (string, required): The registry address where the container image will be published.
  Returns:
    string: The container image address in the registry.
```

----------------------------------------

TITLE: Execute Dagger Function with Coding Assignment
DESCRIPTION: Invoke a Dagger Function, like `go-program`, by providing a coding assignment as input. The agent will process the prompt, generate code, validate it, and return a Dagger Container with the results.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/quickstart/agent/index.mdx#_snippet_5

LANGUAGE: Shell
CODE:
```
go-program "write a curl clone"
```

----------------------------------------

TITLE: Copy Local Host Directory to Container with Dagger
DESCRIPTION: This snippet shows how to copy a local host directory (e.g., `/myapp`) into a Dagger container at the `/src` path. Unlike mounting, copying creates a distinct copy of the directory within the container, which can be useful for snapshotting or when the original source might change. The command returns the modified container.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_4

LANGUAGE: shell
CODE:
```
dagger -c 'copy-directory ./myapp/'
```

LANGUAGE: shell
CODE:
```
copy-directory ./myapp/
```

LANGUAGE: shell
CODE:
```
dagger call copy-directory --source=./myapp/
```

----------------------------------------

TITLE: Interact with Dagger build environment via terminal
DESCRIPTION: This command chains a call to the `terminal` function on the `Container` type returned by `build-env`, allowing an interactive terminal session (e.g., bash) within the application's build environment container.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/quickstart/ci/index.mdx#_snippet_5

LANGUAGE: shell
CODE:
```
build-env | terminal --cmd=bash
```

----------------------------------------

TITLE: Passing Directory Argument to Dagger Function
DESCRIPTION: This example demonstrates how to clone a Go example repository and then invoke a Dagger Function, explicitly passing a local directory (`./example/hello`) as the source argument. It illustrates the default behavior where Dagger uploads all contents of the specified directory and its sub-directories to the Dagger Engine.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/fs-filters.mdx#_snippet_0

LANGUAGE: bash
CODE:
```
git clone https://github.com/golang/example
dagger -m github.com/kpenfound/dagger-modules/golang@v0.2.0 call build --source=./example/hello --args=. directory --p
```

----------------------------------------

TITLE: Connect to Dagger Engine and run container command
DESCRIPTION: A Java code example demonstrating how to establish a connection to the Dagger engine, create a container from an image, execute shell commands within it (e.g., install curl and fetch a website), and print the standard output.
SOURCE: https://github.com/dagger/dagger/blob/main/sdk/java/README.md#_snippet_8

LANGUAGE: java
CODE:
```
package io.dagger.sample;

import io.dagger.client.Client;
import io.dagger.client.Dagger;

import java.util.List;

public class GetDaggerWebsite {

  public static void main(String... args) throws Exception {
    try (Client client = Dagger.connect()) {
      String output = client
          .container()
          .from("alpine")
          .withExec(List.of("apk", "add", "curl"))
          .withExec(List.of("curl", "https://dagger.io"))
          .stdout();

      System.out.println(output.substring(0, 300));
    }
  }
}
```

----------------------------------------

TITLE: Chaining Dagger Functions for Container Operations
DESCRIPTION: This snippet demonstrates how to chain Dagger functions to perform container operations like creating a base container, adding packages, and publishing the final image. It shows the equivalence of function chaining across various Dagger SDKs and Dagger Shell.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/quickstart/basics/index.mdx#_snippet_11

LANGUAGE: Go
CODE:
```
// Returns a base container
func (m *Basics) Base() *dagger.Container {
	return dag.Container().From("cgr.dev/chainguard/wolfi-base")
}

// Builds on top of base container and returns a new container
func (m *Basics) Build() *dagger.Container {
	return m.Base().WithExec([]string{"apk", "add", "bash", "git"})
}

// Builds and publishes a container
func (m *Basics) BuildAndPublish(ctx context.Context) (string, error) {
	return m.Build().Publish(ctx, "ttl.sh/bar")
}
```

LANGUAGE: Python
CODE:
```
@object_type
class Basics:
    @function
    def base(self) -> dagger.Container:
        """Returns a base container"""
        return dag.container().from_("cgr.dev/chainguard/wolfi-base")

    @function
    def build(self) -> dagger.Container:
        """Builds on top of base container and returns a new container"""
        return self.base().with_exec(["apk", "add", "bash", "git"])

    @function
    async def build_and_publish(self) -> str:
        """Builds and publishes a container"""
        return await self.build().publish("ttl.sh/bar")
```

LANGUAGE: TypeScript
CODE:
```
@object()
class Basics {
  /**
   * Returns a base container
   */
  @func()
  base(): Container {
    return dag.container().from("cgr.dev/chainguard/wolfi-base")
  }

  /**
   * Builds on top of base container and returns a new container
   */
  @func()
  build(): Container {
    return this.base().withExec(["apk", "add", "bash", "git"])
  }

  /**
   * Builds and publishes a container
   */
  @func()
  async buildAndPublish(): Promise<string> {
    return await this.build().publish("ttl.sh/bar")
  }
}
```

LANGUAGE: PHP
CODE:
```
#[DaggerObject]
class Basics
{
    #[DaggerFunction]
    #[Doc('Returns a base container')]
    public function base(): Container
    {
        return dag()
            ->container()
            ->from('cgr.dev/chainguard/wolfi-base');
    }

    #[DaggerFunction]
    #[Doc('Builds on top of base container and returns a new container')]
    public function build(): Container
    {
        return $this
            ->base()
            ->withExec(['apk', 'add', 'bash', 'git']);
    }

    #[DaggerFunction]
    #[Doc('Builds and publishes a container')]
    public function buildAndPublish(): string
    {
        return $this
            ->build()
            ->publish('ttl.sh/bar');
    }
}
```

LANGUAGE: Java
CODE:
```
@Object
public class Basics {
  /**
   * Returns a base container
   */
  @Function
  public Container base() {
    return dag().container().from("cgr.dev/chainguard/wolfi-base");
  }

  /**
   * Builds on top of base container and returns a new container
   */
  @Function
  public Container build() {
    return this.base().withExec(List.of("apk", "add", "bash", "git"));
  }

  /**
   * Builds and publishes a container
   */
  @Function
  public String buildAndPublish()
      throws InterruptedException, ExecutionException, DaggerQueryException {
    return this.build().publish("ttl.sh/bar");
  }
}
```

LANGUAGE: System shell
CODE:
```
# all equivalent
dagger -c 'base | with-exec apk add bash git | publish ttl.sh/bar'
dagger -c 'build | publish ttl.sh/bar'
dagger -c build-and-publish
```

LANGUAGE: Dagger Shell
CODE:
```
# all equivalent
base | with-exec apk add bash git | publish ttl.sh/bar
build | publish ttl.sh/bar
build-and-publish
```

----------------------------------------

TITLE: Invoke Dagger Function with Host TCP Service (PostgreSQL Client)
DESCRIPTION: These commands demonstrate how to pass a local PostgreSQL service (running on tcp://localhost:5432) as an argument to a Dagger Function. This allows the Dagger Function to connect to and interact with the host database.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/arguments.mdx#_snippet_26

LANGUAGE: shell
CODE:
```
dagger <<EOF
github.com/kpenfound/dagger-modules/postgres@v0.1.0 |
  client tcp://localhost:5432 postgres postgres postgres
EOF
```

LANGUAGE: shell
CODE:
```
github.com/kpenfound/dagger-modules/postgres@v0.1.0 | client tcp://localhost:5432 postgres postgres postgres
```

LANGUAGE: shell
CODE:
```
dagger -m github.com/kpenfound/dagger-modules/postgres@v0.1.0 call \
  client --db=postgres --user=postgres --password=postgres --server=tcp://localhost:5432
```

----------------------------------------

TITLE: Export File from Dagger Function to Host (CLI)
DESCRIPTION: This snippet demonstrates how to export a file returned by a Dagger Function to a specified path on the host filesystem using Dagger CLI commands.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_78

LANGUAGE: shell
CODE:
```
dagger -c 'get-file | export /home/admin/myfile'
```

LANGUAGE: shell
CODE:
```
get-file | export /home/admin/myfile
```

LANGUAGE: shell
CODE:
```
dagger call get-file export --path=/home/admin/myfile
```

----------------------------------------

TITLE: Azure OpenAI Service Configuration
DESCRIPTION: Details the environment variables for configuring Dagger to use Azure OpenAI Service, including required base URL and API key, and optional model and Azure version.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/configuration/llm.mdx#_snippet_6

LANGUAGE: APIDOC
CODE:
```
OPENAI_BASE_URL: required, for example "https://your-azure-openai-resource.cognitiveservices.azure.com"
OPENAI_API_KEY: required, Azure OpenAI deployment API key
OPENAI_MODEL: optional, for example, "gpt-4o"
OPENAI_AZURE_VERSION: optional, for example, "2024-12-01-preview"
```

----------------------------------------

TITLE: Execute Dagger Function for Container Build Debugging
DESCRIPTION: Executes a Dagger Function designed to build a container, allowing interactive terminal sessions at different build stages for live inspection of the container filesystem and environment.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_93

LANGUAGE: shell
CODE:
```
dagger -c container
```

LANGUAGE: shell
CODE:
```
container
```

LANGUAGE: shell
CODE:
```
dagger call container
```

----------------------------------------

TITLE: Run a container interactively with Dagger CLI
DESCRIPTION: This example shows how to use Dagger as a direct alternative to `docker run` for interactive container execution. It demonstrates launching a base image and entering its terminal. The `-M` (`--no-mod`) flag can be used for quicker startup when only the core Dagger API is needed.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/clients-cli.mdx#_snippet_1

LANGUAGE: shell
CODE:
```
dagger -c 'container | from cgr.dev/chainguard/wolfi-base | terminal'
```

LANGUAGE: shell
CODE:
```
container | from cgr.dev/chainguard/wolfi-base | terminal
```

LANGUAGE: shell
CODE:
```
dagger core container \
  from --address=cgr.dev/chainguard/wolfi-base \
  terminal
```

----------------------------------------

TITLE: Remove Dagger Engine Containers and Images for Code Generation Errors
DESCRIPTION: Resolve Dagger Function errors related to code generation, `DOCKER_DEFAULT_PLATFORM` environment variable, or Rosetta by forcefully removing all running Dagger Engine containers and associated Docker images. This provides a clean state for the engine.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/troubleshooting.mdx#_snippet_5

LANGUAGE: shell
CODE:
```
docker rm -fv $(docker ps --filter name="dagger-engine-*" -q) && docker rmi $(docker images -q --filter reference=registry.dagger.io/engine)
```

----------------------------------------

TITLE: Set Single Environment Variable in Dagger Container
DESCRIPTION: This Dagger Function illustrates the process of setting a single environment variable within a container. This is useful for configuring runtime behavior or passing specific values to applications inside the container.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_83

LANGUAGE: Go
CODE:
```
file=./snippets/set-env-var/go/main.go
```

LANGUAGE: Python
CODE:
```
file=./snippets/set-env-var/python/main.py
```

LANGUAGE: TypeScript
CODE:
```
file=./snippets/set-env-var/typescript/index.ts
```

LANGUAGE: PHP
CODE:
```
file=./snippets/set-env-var/php/src/MyModule.php
```

----------------------------------------

TITLE: Chain Dagger API Calls in Shell to Publish Container
DESCRIPTION: This shell command demonstrates Dagger's function chaining. It creates an Alpine container, adds a text file, sets its entrypoint to display the file's content, and publishes the container to a temporary registry (ttl.sh/hello) in a single, piped command.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/quickstart/basics/index.mdx#_snippet_9

LANGUAGE: shell
CODE:
```
container | from alpine | with-new-file /hi.txt "Hello from Dagger!" |
  with-entrypoint cat /hi.txt | publish ttl.sh/hello
```

----------------------------------------

TITLE: Configure Private Go Modules in Dagger
DESCRIPTION: Example `dagger.json` configuration to specify private Go module repositories. Multiple URLs can be comma-separated, and repository names are optional. Requires a `.gitconfig` entry for SSH.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/packages.mdx#_snippet_1

LANGUAGE: json
CODE:
```
{
  "sdk": {
    "source": "go",
    "config": {
      "goprivate": "github.com/user/repository"
    }
  }
}
```

LANGUAGE: shell
CODE:
```
git config --global url."git@github.com:".insteadOf "https://github.com/"
```

----------------------------------------

TITLE: API: Dagger Container withMountedSecret Method
DESCRIPTION: Documents the `withMountedSecret` method of the Dagger Container object. This method adds a secret file to the container's filesystem at a specified path, with options for ownership, mode, and expansion.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Container.html#_snippet_78

LANGUAGE: APIDOC
CODE:
```
Container:
  withMountedSecret(path: string, source: Secret, owner: string|null = '', mode: int|null = 256, expand: bool|null = false)
    path: string
    source: Secret
    owner: string|null
    mode: int|null
    expand: bool|null
    Returns: Container
```

----------------------------------------

TITLE: Perform Multi-Stage Build and Publish Image with Dagger
DESCRIPTION: Illustrates performing a multi-stage build of source code from a GitHub repository (golang/example/hello) and subsequently publishing the resulting Docker image using Dagger.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_38

LANGUAGE: shell
CODE:
```
dagger -c 'build https://github.com/golang/example#master:hello'
```

LANGUAGE: shell
CODE:
```
build https://github.com/golang/example#master:hello
```

LANGUAGE: shell
CODE:
```
dagger call build --src="https://github.com/golang/example#master:hello"
```

----------------------------------------

TITLE: Container withServiceBinding
DESCRIPTION: Establish a runtime dependency from a container to a network service.
The service will be started automatically when needed and detached when it is no longer needed, executing the default command if none is set.
The service will be reachable from the container via the provided hostname alias.
The service dependency will also convey to any files or directories produced by the container.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/api/reference/index.html#_snippet_130

LANGUAGE: APIDOC
CODE:
```
withServiceBinding - Container!
  Arguments:
    alias - String!
      Hostname that will resolve to the target service (only accessible from within this container)
    service - ServiceID!
      The target service
```

----------------------------------------

TITLE: Open Interactive Terminal in Alpine Container
DESCRIPTION: Demonstrates how to open an interactive terminal session within an `alpine` container using Dagger CLI commands. This allows for direct inspection and debugging of the container environment.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/terminal.mdx#_snippet_0

LANGUAGE: shell
CODE:
```
dagger -c 'container | from alpine | terminal'
```

LANGUAGE: shell
CODE:
```
container | from alpine | terminal
```

LANGUAGE: shell
CODE:
```
dagger core container from --address=alpine terminal
```

----------------------------------------

TITLE: Dagger Container API: terminal
DESCRIPTION: Opens an interactive terminal for the container, using its configured default terminal command or `sh` as a fallback. Arguments can override the default command.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/api/reference/index.html#_snippet_104

LANGUAGE: APIDOC
CODE:
```
terminal: Container!
  description: Opens an interactive terminal for this container using its configured default terminal command if not overridden by args (or sh as a fallback default).
  arguments:
    cmd: [String!]
      description: If set, override the container's default terminal command and invoke these command arguments instead.
    experimentalPrivilegedNesting: Boolean
      description: Provides Dagger access to the executed command.
    insecureRootCapabilities: Boolean
      description: Execute the command with all root capabilities. This is similar to running a command with "sudo" or executing "docker run" with the "--privileged" flag. Containerization does not provide any security guarantees when using this option. It should only be used when absolutely necessary and only with trusted commands.
```

----------------------------------------

TITLE: Dagger GraphQL Query for Container Workflow Execution
DESCRIPTION: This GraphQL query demonstrates a complete Dagger workflow. It instructs Dagger to download an 'alpine:latest' container, execute 'apk info' within it, and then retrieve the standard output. Each field in the query corresponds to a distinct build operation.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/internals.mdx#_snippet_0

LANGUAGE: graphql
CODE:
```
query {
  container {
    from(address: "alpine:latest") {
      withExec(args: ["apk", "info"]) {
        stdout
      }
    }
  }
}
```

----------------------------------------

TITLE: Clone Dagger GitHub Repository via HTTP
DESCRIPTION: Demonstrates cloning the public dagger/dagger GitHub repository at a specific commit reference to the /src path within a Dagger container, using various Dagger command-line interfaces.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_12

LANGUAGE: System shell
CODE:
```
dagger -c 'clone https://github.com/dagger/dagger 196f232a4d6b2d1d3db5f5e040cf20b6a76a76c5'
```

LANGUAGE: Dagger Shell
CODE:
```
clone https://github.com/dagger/dagger 196f232a4d6b2d1d3db5f5e040cf20b6a76a76c5
```

LANGUAGE: Dagger CLI
CODE:
```
dagger call clone --repository=https://github.com/dagger/dagger --ref=196f232a4d6b2d1d3db5f5e040cf20b6a76a76c5
```

----------------------------------------

TITLE: Access Exposed Dagger Service from Host
DESCRIPTION: This snippet demonstrates how to access the Dagger HTTP service, which has been exposed on localhost:8080, directly from the host system. It uses the `curl` command to send an HTTP request and retrieve the service's response.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/services.mdx#_snippet_3

LANGUAGE: shell
CODE:
```
curl localhost:8080
```

----------------------------------------

TITLE: Dagger Function: Get Host Secret from Environment Variable
DESCRIPTION: Demonstrates how to pass a secret to a Dagger Function by sourcing it from a host environment variable using the `env` provider. This method is suitable for secrets already available in the host's environment.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/arguments.mdx#_snippet_18

LANGUAGE: shell
CODE:
```
dagger -c 'github-api env://GITHUB_API_TOKEN'
```

LANGUAGE: shell
CODE:
```
github-api env://GITHUB_API_TOKEN
```

LANGUAGE: shell
CODE:
```
dagger call github-api --token=env://GITHUB_API_TOKEN
```

----------------------------------------

TITLE: Mount a local or remote file to a Dagger container
DESCRIPTION: Demonstrates how to mount a specified file, which can be local or from a remote Git repository, to a container at `/src/` using a Dagger Function. Mounts are temporary and not included in the final image, offering better performance and resource efficiency.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_15

LANGUAGE: go
CODE:
```
package main

import (
	"context"
	"fmt"
)

type MyModule struct{}

func (m *MyModule) MountFile(ctx context.Context, file *dagger.File) (*dagger.Container, error) {
	container := dag.Container().From("alpine:latest")
	container = container.WithMountedFile("/src/my-file", file)
	return container, nil
}
```

LANGUAGE: python
CODE:
```
import dagger

async def mount_file(client: dagger.Client, file: dagger.File) -> dagger.Container:
    container = client.container().from_("alpine:latest")
    container = container.with_mounted_file("/src/my-file", file)
    return container
```

LANGUAGE: typescript
CODE:
```
import { Container, File } from "@dagger.io/dagger";

export class MyModule {
  mountFile(file: File): Container {
    const container = dag.container().from("alpine:latest");
    return container.withMountedFile("/src/my-file", file);
  }
}
```

----------------------------------------

TITLE: Dagger: Use Mounted Secret File for GitHub Auth
DESCRIPTION: Demonstrates how to use a secret file that has been mounted into a Dagger container, specifically for GitHub authentication. This allows Dagger functions to securely access sensitive configuration files.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_58

LANGUAGE: shell
CODE:
```
dagger -c 'github-auth file://$HOME/.config/gh/hosts.yml'
```

LANGUAGE: shell
CODE:
```
github-auth file://$HOME/.config/gh/hosts.yml
```

LANGUAGE: shell
CODE:
```
dagger call github-auth --gh-creds=file://$HOME/.config/gh/hosts.yml
```

----------------------------------------

TITLE: Dagger: Use Secret from File
DESCRIPTION: Shows how to provide a secret to a Dagger function by referencing a local file using file://. This is useful for secrets stored on the filesystem, such as API keys or configuration files.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_52

LANGUAGE: shell
CODE:
```
dagger -c 'github-api file://./github.txt'
```

LANGUAGE: shell
CODE:
```
github-api file://./github.txt
```

LANGUAGE: shell
CODE:
```
dagger call github-api --token=file://./github.txt
```

----------------------------------------

TITLE: GraphQL Query: Add file to directory with `withFile`
DESCRIPTION: Demonstrates the `withX` pattern, where a field returns the same object with content added or changed. This example shows how to add a README file to an empty directory.
SOURCE: https://github.com/dagger/dagger/blob/main/core/schema/README.md#_snippet_0

LANGUAGE: graphql
CODE:
```
"An empty directory with a README copied to it"
query readmeDir($readme: FileID!) {
  directory {
    withFile(source: $readme, path: "README.md") {
      id
    }
}

```

----------------------------------------

TITLE: Dagger/Container
DESCRIPTION: Represents an OCI-compatible container, also known as a Docker container. This class provides methods for building, running, and managing containerized environments within Dagger workflows.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/classes.html#_snippet_31

LANGUAGE: APIDOC
CODE:
```
Container: An OCI-compatible container, also known as a Docker container.
```

----------------------------------------

TITLE: API: export method (PHP)
DESCRIPTION: Writes the container's state as an OCI tarball to a specified host file path. Supports exporting platform variants and various compression/media types.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Container.html#_snippet_45

LANGUAGE: APIDOC
CODE:
```
Method: string export(string $path, array|null $platformVariants = null, ImageLayerCompression|null $forcedCompression = null, ImageMediaTypes|null $mediaTypes = null, bool|null $expand = false)
Description: Writes the container as an OCI tarball to the destination file path on the host.
It can also export platform variants.
Parameters:
  $path: string
  $platformVariants: array|null
  $forcedCompression: ImageLayerCompression|null
  $mediaTypes: ImageMediaTypes|null
  $expand: bool|null
Return Value: string
```

----------------------------------------

TITLE: GraphQL Query Demonstrating Lazy Evaluation (ID Field)
DESCRIPTION: This GraphQL query initializes a Dagger container, adds `curl`, and attempts to send an HTTP request. However, because the query only requests the container's `id`, Dagger's lazy evaluation skips the `curl` command execution, as it's not required to resolve the ID. This illustrates how Dagger optimizes away unused operations.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/internals.mdx#_snippet_7

LANGUAGE: graphql
CODE:
```
query {
  container {
    from(address: "alpine:latest") {
      withExec(args: ["apk", "add", "curl"]) {
        withExec(args: ["curl", "YOUR-WEBHOOK-URL"]) {
          id
        }
      }
    }
  }
}
```

----------------------------------------

TITLE: Container.import Method
DESCRIPTION: Reads the container state from an OCI tarball. Optionally, a specific tag can be identified if the archive bundles multiple tags.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/api/reference/index.html#_snippet_93

LANGUAGE: APIDOC
CODE:
```
Container.import: Container!
  Reads the container from an OCI tarball.
  Arguments:
    source: FileID!
      File to read the container from.
    tag: String
      Identifies the tag to import from the archive, if the archive bundles multiple tags.
```

----------------------------------------

TITLE: Dagger Module Default Structure for Go
DESCRIPTION: This snippet shows the default file and directory structure created by `dagger develop` for a Go Dagger module. It includes `LICENSE`, `dagger.gen.go` (generated Dagger API types), `dagger.json` (module configuration), `go.mod`/`go.sum` (Go module dependencies), and `main.go` (module code). The `internal` directory contains automatically-generated types and helpers for the Dagger API, GraphQL query building, and telemetry.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/clients-sdk.mdx#_snippet_1

LANGUAGE: Go
CODE:
```
.
├── LICENSE
├── dagger.gen.go
├── dagger.json
├── go.mod
├── go.sum
├── internal
│   ├── dagger
│   ├── querybuilder
│   └── telemetry
└── main.go
```

----------------------------------------

TITLE: Mount Public GitHub Repository to Container with Dagger
DESCRIPTION: This example shows how to mount a public GitHub repository (e.g., `dagger/dagger`) into a Dagger container at `/src`. The command fetches the repository content and makes it available within the container, returning the updated container object. This is ideal for integrating public dependencies or example projects.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_1

LANGUAGE: shell
CODE:
```
dagger -c 'mount-directory https://github.com/dagger/dagger#main'
```

LANGUAGE: shell
CODE:
```
mount-directory https://github.com/dagger/dagger#main
```

LANGUAGE: shell
CODE:
```
dagger call mount-directory --source=https://github.com/dagger/dagger#main
```

----------------------------------------

TITLE: Build and Load Container Image to Host Docker Engine (CLI)
DESCRIPTION: This example demonstrates how to build and load a just-in-time container image into the host's Docker Engine using Dagger CLI commands.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_75

LANGUAGE: shell
CODE:
```
dagger -c 'load /var/run/docker.sock myimage'
```

LANGUAGE: shell
CODE:
```
load /var/run/docker.sock myimage
```

LANGUAGE: shell
CODE:
```
dagger call load --docker=/var/run/docker.sock --tag=myimage
```

----------------------------------------

TITLE: Install Dagger Module from GitHub
DESCRIPTION: Use `dagger install` to add a Dagger module from a GitHub repository as a dependency to your current module, specifying the repository and version.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/module-dependencies.mdx#_snippet_0

LANGUAGE: shell
CODE:
```
dagger install github.com/shykes/daggerverse/hello@v0.3.0
```

----------------------------------------

TITLE: Container Method: export
DESCRIPTION: Writes the container as an OCI tarball to the destination file path on the host. It can also export platform variants.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/api/reference/index.html#_snippet_86

LANGUAGE: APIDOC
CODE:
```
export - String!
```

----------------------------------------

TITLE: Install Package and Fetch Webpage in Container
DESCRIPTION: Shows how to install a package (curl) within a Dagger container and then use it to retrieve content from a URL, outputting the result.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/quickstart/basics/index.mdx#_snippet_4

LANGUAGE: shell
CODE:
```
container | from alpine | with-exec apk add curl | with-exec curl https://dagger.io | stdout
```

----------------------------------------

TITLE: Calling Dagger Function with String Argument via CLI
DESCRIPTION: Illustrates various methods to invoke a Dagger Function that accepts a string argument from the system shell, Dagger interactive shell, and Dagger CLI.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/arguments.mdx#_snippet_2

LANGUAGE: shell
CODE:
```
dagger -c 'get-user male'
```

LANGUAGE: shell
CODE:
```
get-user male
```

LANGUAGE: shell
CODE:
```
dagger call get-user --gender=male
```

----------------------------------------

TITLE: Dagger Remote Directory and File Reference Schemes
DESCRIPTION: Dagger supports various reference schemes for directory and file arguments from remote repositories, including HTTP(S) and SSH protocols. Authentication is handled via Git credential managers for HTTP(S) and SSH keys for SSH. Options for version specification and subpath access are also available.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/remote-repositories.mdx#_snippet_0

LANGUAGE: APIDOC
CODE:
```
Dagger Remote Directory and File Reference Schemes:
  Protocol: HTTP(S)
    Scheme: Git HTTP
    Authentication: Git credential manager
    Example: https://github.com/username/repo.git[#version[:subpath]]
  Protocol: SSH
    Scheme: Explicit
    Authentication: SSH keys
    Example: ssh://git@github.com/username/repo.git[#version[:subpath]]
  Protocol: SSH
    Scheme: SCP-like
    Authentication: SSH keys
    Example: git@github.com:username/repo.git[#version[:subpath]]

Options:
- Version specification: Add #version (tag, branch, or full commit hash). Default branch if omitted.
- Monorepo support: Append :subpath after version. Version specification is mandatory with subpath (format: #version:subpath).
```

----------------------------------------

TITLE: Install Project Dependencies
DESCRIPTION: Installs all necessary Node.js packages for the React application. This step is crucial before running any build or test commands.
SOURCE: https://github.com/dagger/dagger/blob/main/sdk/rust/crates/dagger-sdk/examples/multi-stage-build/app/README.md#_snippet_0

LANGUAGE: Shell
CODE:
```
npm install
```

----------------------------------------

TITLE: Install Node.js Dependencies
DESCRIPTION: Installs all required Node.js packages defined in the project's `package.json` file, preparing the environment for building and testing the React application.
SOURCE: https://github.com/dagger/dagger/blob/main/sdk/rust/crates/dagger-sdk/examples/build-the-application/app/README.md#_snippet_0

LANGUAGE: Shell
CODE:
```
npm install
```

----------------------------------------

TITLE: Install Node.js dependencies
DESCRIPTION: Installs all required Node.js packages and dependencies for the project, typically defined in `package.json`.
SOURCE: https://github.com/dagger/dagger/blob/main/sdk/rust/crates/dagger-sdk/examples/logging/app/README.md#_snippet_0

LANGUAGE: Shell
CODE:
```
npm install
```

----------------------------------------

TITLE: Run Drupal Unit Tests with Transient Dagger DB Service
DESCRIPTION: Provides Dagger shell commands to execute Drupal's unit tests, which automatically instantiate a temporary database service via a Dagger Function during the testing process.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_67

LANGUAGE: shell
CODE:
```
dagger -c test
```

LANGUAGE: shell
CODE:
```
test
```

LANGUAGE: shell
CODE:
```
dagger call test
```

----------------------------------------

TITLE: Build Image from Dockerfile using Dagger Functions
DESCRIPTION: This Dagger Function demonstrates how to build a container image directly from a Dockerfile, leveraging Dagger's capabilities to integrate with existing Docker build processes.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_46

LANGUAGE: Go
CODE:
```
file=./snippets/builds/dockerfile/go/main.go
```

LANGUAGE: Python
CODE:
```
file=./snippets/builds/dockerfile/python/main.py
```

LANGUAGE: TypeScript
CODE:
```
file=./snippets/builds/dockerfile/typescript/index.ts
```

LANGUAGE: PHP
CODE:
```
file=./snippets/builds/dockerfile/php/src/MyModule.php
```

----------------------------------------

TITLE: Install Project Dependencies
DESCRIPTION: Installs all necessary Node.js packages and project dependencies as defined in the `package.json` file.
SOURCE: https://github.com/dagger/dagger/blob/main/sdk/rust/crates/dagger-sdk/examples/existing-dockerfile/app/README.md#_snippet_0

LANGUAGE: bash
CODE:
```
npm install
```

----------------------------------------

TITLE: Configure Dagger Cloud Token via Environment Variable
DESCRIPTION: As an alternative to the interactive `dagger login` command, this snippet demonstrates how to set your Dagger Cloud authentication token directly as an environment variable. This method allows for non-interactive authentication, useful in automated environments or when `dagger login` is not desired.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/configuration/cloud.mdx#_snippet_1

LANGUAGE: shell
CODE:
```
export DAGGER_CLOUD_TOKEN={your token}
```

----------------------------------------

TITLE: Python Dagger Module: Install Dependencies with uv
DESCRIPTION: This command is executed by the Dagger runtime to install dependencies for Python modules when a `requirements.lock` file is present. It uses uv's pip interface, installing the local SDK and current project in editable mode.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/module-structure.mdx#_snippet_21

LANGUAGE: shell
CODE:
```
uv pip install -r requirements.lock -e ./sdk -e .
```

----------------------------------------

TITLE: Deploy Dagger Engine DaemonSet with Helm
DESCRIPTION: This command uses the Dagger Helm chart to deploy the Dagger Engine as a DaemonSet on a Kubernetes cluster. It creates a new namespace 'dagger' if it doesn't exist and installs the engine from the OCI registry.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/ci/integrations/kubernetes.mdx#_snippet_2

LANGUAGE: shell
CODE:
```
helm upgrade --install --namespace=dagger --create-namespace \
    dagger oci://registry.dagger.io/dagger-helm
```

----------------------------------------

TITLE: Dagger Shell: Go Application Build and Export
DESCRIPTION: Illustrates a more complex Dagger Shell workflow for building a Go application. It sets up a container, installs Go, clones a repository, builds the application, and exports the resulting binary to the host filesystem.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/features/shell.mdx#_snippet_1

LANGUAGE: shell
CODE:
```
container |
  from cgr.dev/chainguard/wolfi-base |
  with-exec apk add go |
  with-directory /src https://github.com/golang/example#master |
  with-workdir /src/hello |
  with-exec -- go build -o hello . |
  file ./hello |
  export ./hello-from-dagger
```

----------------------------------------

TITLE: Connect and Run Dagger Container with Elixir
DESCRIPTION: Connects to the Dagger client, creates a container from a specified Elixir image, executes a command to print the Elixir version, captures its standard output, and then closes the Dagger client connection.
SOURCE: https://github.com/dagger/dagger/blob/main/sdk/elixir/README.md#_snippet_1

LANGUAGE: Elixir
CODE:
```
client = Dagger.connect!()

{:ok, out} =
  client
  |> Dagger.Client.container([])
  |> Dagger.Container.from("hexpm/elixir:1.14.4-erlang-25.3-debian-buster-20230227-slim")
  |> Dagger.Container.with_exec(["elixir", "--version"])
  |> Dagger.Container.stdout()

IO.puts(out)

Dagger.close(client)
```

----------------------------------------

TITLE: API: Dagger Container withServiceBinding Method
DESCRIPTION: Documents the `withServiceBinding` method of the Dagger Container object. This method establishes a runtime dependency on a network service, making it reachable via an alias and ensuring it starts/stops automatically.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Container.html#_snippet_84

LANGUAGE: APIDOC
CODE:
```
Container:
  withServiceBinding(alias: string, service: Service)
    alias: string
    service: Service
    Returns: Container
```

----------------------------------------

TITLE: Container withSecretVariable Method
DESCRIPTION: Set a new environment variable, using a secret value.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/api/reference/index.html#_snippet_128

LANGUAGE: APIDOC
CODE:
```
Container.withSecretVariable(
  name: String!
): Container!
  name: Name of the secret variable (e.g., "API_SECRET").
```

----------------------------------------

TITLE: Publish Dagger Container Image with Multiple Tags to Private Registry
DESCRIPTION: Demonstrates how to tag a just-in-time container image multiple times before publishing it to a private registry. This functionality is shown for Go, Python, and TypeScript Dagger Functions.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_71

LANGUAGE: go
CODE:
```
file=./snippets/tag-publish-image/go/main.go
```

LANGUAGE: python
CODE:
```
file=./snippets/tag-publish-image/python/main.py
```

LANGUAGE: typescript
CODE:
```
file=./snippets/tag-publish-image/typescript/index.ts
```

----------------------------------------

TITLE: Execute React Build Scripts
DESCRIPTION: Runs the React application build process using either the TypeScript (`build.ts`) or JavaScript (`build.js`) build script.
SOURCE: https://github.com/dagger/dagger/blob/main/sdk/rust/crates/dagger-sdk/examples/test-the-application/app/README.md#_snippet_1

LANGUAGE: Shell
CODE:
```
node --loader ts-node/esm ./build.ts
```

LANGUAGE: Shell
CODE:
```
node ./build.js
```

----------------------------------------

TITLE: GraphQL Query: cacheVolume
DESCRIPTION: Defines the 'cacheVolume' GraphQL query, which is used to construct a cache volume. This query requires a unique string identifier for the cache key and optionally accepts a namespace for further organization.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/api/reference/index.html#_snippet_0

LANGUAGE: APIDOC
CODE:
```
Query: cacheVolume
  Description: Constructs a cache volume for a given cache key.
  Type: CacheVolume!
  Arguments:
    key: String! (Required)
      Description: A string identifier to target this cache volume (e.g., "modules-cache").
    namespace: String (Optional)
      Default: ""
```

----------------------------------------

TITLE: Retrieve Container OS Release with Dagger Shell/CLI Functions
DESCRIPTION: This Dagger workflow example demonstrates chaining API functions to inspect a container. It starts an `alpine` container, accesses its `/etc/os-release` file, and outputs its contents. This showcases how Dagger functions can be combined sequentially to perform operations on containerized environments.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/index.mdx#_snippet_0

LANGUAGE: shell
CODE:
```
dagger <<EOF
container |
  from alpine |
  file /etc/os-release |
  contents
EOF
```

LANGUAGE: shell
CODE:
```
container |
  from alpine |
  file /etc/os-release |
  contents
```

LANGUAGE: shell
CODE:
```
dagger core container \
  from --address=alpine \
  file --path=/etc/os-release \
  contents
```

----------------------------------------

TITLE: Call Dagger Function to Sum Floats
DESCRIPTION: This snippet provides examples of how to invoke the Dagger Function that sums two floating-point numbers using various Dagger command-line interfaces: System shell, Dagger Shell (interactive mode), and Dagger CLI. It shows the different syntax for passing arguments.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/return-values.mdx#_snippet_3

LANGUAGE: shell
CODE:
```
dagger -c 'add-float 1.4 2.7'
```

LANGUAGE: shell
CODE:
```
add-float 1.4 2.7
```

LANGUAGE: shell
CODE:
```
dagger call add-float --a=1.4 --b=2.7
```

----------------------------------------

TITLE: Initialize Dagger Workspace Submodule
DESCRIPTION: Start by creating the Dagger workspace submodule using the `dagger init` command for various SDKs.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/quickstart/agent/inproject.mdx#_snippet_1

LANGUAGE: Shell
CODE:
```
dagger init --sdk=go .dagger/workspace
```

LANGUAGE: Shell
CODE:
```
dagger init --sdk=python .dagger/workspace
```

LANGUAGE: Shell
CODE:
```
dagger init --sdk=typescript .dagger/workspace
```

LANGUAGE: Shell
CODE:
```
dagger init --sdk=php .dagger/workspace
```

LANGUAGE: Shell
CODE:
```
dagger init --sdk=java .dagger/workspace
```

----------------------------------------

TITLE: Dagger: Use Secret from Vault
DESCRIPTION: Details how to fetch a secret from Vault for Dagger functions. This requires VAULT_ADDR and either VAULT_TOKEN or VAULT_APPROLE_ROLE_ID to be set for authentication. Secrets are referenced using vault://.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_57

LANGUAGE: shell
CODE:
```
dagger -c 'github-api vault://credentials.github'
```

LANGUAGE: shell
CODE:
```
github-api vault://credentials.github
```

LANGUAGE: shell
CODE:
```
dagger call github-api --token=vault://credentials.github
```

----------------------------------------

TITLE: Mount Local File to Dagger Container
DESCRIPTION: Demonstrates how to mount a local file from the host machine into a Dagger container at a specified path. This operation makes the host file accessible within the container, returning the modified container object.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_17

LANGUAGE: shell
CODE:
```
dagger -c 'mount-file /home/admin/archives.zip'
```

LANGUAGE: shell
CODE:
```
mount-file /home/admin/archives.zip
```

LANGUAGE: shell
CODE:
```
dagger call mount-file --f=/home/admin/archives.zip
```

----------------------------------------

TITLE: Install Dagger GitHub Issue Module
DESCRIPTION: Installs the `github-issue` Dagger module from the Daggerverse. This module provides essential functions for interacting with GitHub issues, such as reading issue details and creating pull requests, which are crucial for automating development workflows.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/quickstart/agent/inproject.mdx#_snippet_17

LANGUAGE: shell
CODE:
```
dagger install github.com/kpenfound/dag/github-issue@b316e472d3de5bb0e54fe3991be68dc85e33ef38
```

----------------------------------------

TITLE: Stop and Remove Unresponsive Dagger Engine Container
DESCRIPTION: When Dagger becomes unresponsive or generates BuildKit errors like 'buildkit failed to respond', stopping and removing the Dagger Engine Docker container can resolve the issue. This command identifies and removes the problematic container.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/troubleshooting.mdx#_snippet_0

LANGUAGE: shell
CODE:
```
DAGGER_ENGINE_DOCKER_CONTAINER="$(docker container list --all --filter 'name=^dagger-engine-*' --format '{{.Names}}')"
docker container stop "$DAGGER_ENGINE_DOCKER_CONTAINER"
docker container rm "$DAGGER_ENGINE_DOCKER_CONTAINER"
```

----------------------------------------

TITLE: Dagger Container API: up
DESCRIPTION: Starts a Service and creates a tunnel to forward traffic from the caller's network to that service. Ensure exposed ports are set before calling.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/api/reference/index.html#_snippet_105

LANGUAGE: APIDOC
CODE:
```
up: Void
  description: Starts a Service and creates a tunnel that forwards traffic from the caller's network to that service.
  precondition: Be sure to set any exposed ports before calling this api.
  arguments:
    random: Boolean
      description: Bind each tunnel port to a random port on the host.
    ports: [PortForward!]
      description: List of frontend/backend port mappings to forward. Frontend is the port accepting traffic on the host, backend is the service port.
    args: [String!]
      description: Command to run instead of the container's default command (e.g., ["go", "run", "main.go"]). If empty, the container's default command is used.
    useEntrypoint: Boolean
      description: If the container has an entrypoint, prepend it to the args.
    experimentalPrivilegedNesting: Boolean
      description: Provides Dagger access to the executed command.
    insecureRootCapabilities: Boolean
      description: Execute the command with all root capabilities. This is similar to running a command with "sudo" or executing "docker run" with the "--privileged" flag. Containerization does not provide any security guarantees when using this option. It should only be used when absolutely necessary and only with trusted commands.
    expand: Boolean
      description: Replace "${VAR}" or "$VAR" in the args according to the current environment variables defined in the container (e.g. "/$VAR/foo").
    noInit: Boolean
      description: If set, skip the automatic init process injected into containers by default. This should only be used if the user requires that their exec process be the pid 1 process in the container. Otherwise it may result in unexpected behavior.
```

----------------------------------------

TITLE: Export Specific Dagger File to Host
DESCRIPTION: This snippet shows how to export a single compiled binary file from a Dagger build directory to a specified path on the host filesystem. It demonstrates chaining the `file` command before `export` to target a specific artifact.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/chaining.mdx#_snippet_8

LANGUAGE: System shell
CODE:
```
dagger <<EOF
github.com/kpenfound/dagger-modules/golang@v0.2.1 |
  build ./cmd/dagger --source=https://github.com/dagger/dagger |
  file ./dagger |
  export ./my-file
EOF
```

LANGUAGE: Dagger Shell
CODE:
```
github.com/kpenfound/dagger-modules/golang@v0.2.1 |
  build ./cmd/dagger --source=https://github.com/dagger/dagger |
  file ./dagger |
  export ./my-file
```

LANGUAGE: Dagger CLI
CODE:
```
dagger -m github.com/kpenfound/dagger-modules/golang@v0.2.1 call \
  build --source=https://github.com/dagger/dagger --args=./cmd/dagger \
  file ./dagger \
  export ./my-file
```

----------------------------------------

TITLE: Pass Remote Git File to Dagger Function
DESCRIPTION: Demonstrates how to pass a file from a remote Git repository as a `File` argument to a Dagger Function using various Dagger CLI invocation methods, including system shell, Dagger Shell, and Dagger CLI.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/arguments.mdx#_snippet_14

LANGUAGE: shell
CODE:
```
dagger -c 'read-file https://github.com/dagger/dagger.git#main:README.md'
```

LANGUAGE: shell
CODE:
```
read-file https://github.com/dagger/dagger.git#main:README.md
```

LANGUAGE: shell
CODE:
```
dagger call read-file --source=https://github.com/dagger/dagger.git#main:README.md
```

----------------------------------------

TITLE: Add Host Directory to Dagger Container Filesystem
DESCRIPTION: This example shows how to mount the current host directory into a Dagger container's filesystem at `/src` using `Container.withDirectory()`. It then executes `ls /src` inside the container to verify the directory content, demonstrating how to transfer host files into a container. Note that uploading large directories can take significant time.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/chaining.mdx#_snippet_21

LANGUAGE: shell
CODE:
```
dagger <<EOF
github.com/dagger/dagger/modules/wolfi@v0.16.2 |
  container |
  with-directory /src . |
  with-exec ls /src |
  stdout
EOF
```

LANGUAGE: shell
CODE:
```
github.com/dagger/dagger/modules/wolfi@v0.16.2 |
  container |
  with-directory /src . |
  with-exec ls /src |
  stdout
```

LANGUAGE: shell
CODE:
```
dagger -m github.com/dagger/dagger/modules/wolfi@v0.16.2 call \
  container \
  with-directory --path=/src --directory=. \
  with-exec --args="ls","/src" \
  stdout
```

----------------------------------------

TITLE: Dagger: Use Secret from Command Output
DESCRIPTION: Illustrates how to use the output of a shell command as a secret for a Dagger function using cmd://. This enables dynamic secret retrieval, for example, from a credential helper like gh auth token.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_53

LANGUAGE: shell
CODE:
```
dagger -c 'github-api cmd://"gh auth token"'
```

LANGUAGE: shell
CODE:
```
github-api cmd://"gh auth token"
```

LANGUAGE: shell
CODE:
```
dagger call github-api --token=cmd://"gh auth token"
```

----------------------------------------

TITLE: Access Dagger NGINX Service from Host
DESCRIPTION: After starting an NGINX service on host port 8080, this command demonstrates how to verify its accessibility by making a `curl` request to `localhost:8080`. This confirms the service is running and reachable from the host.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/chaining.mdx#_snippet_19

LANGUAGE: shell
CODE:
```
curl localhost:8080
```

----------------------------------------

TITLE: Set Multiple Environment Variables in Dagger Container
DESCRIPTION: This Dagger Function demonstrates how to set multiple environment variables simultaneously within a container. This approach is efficient for applying several configuration settings at once.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_84

LANGUAGE: Go
CODE:
```
file=./snippets/set-env-vars/go/main.go
```

LANGUAGE: Python
CODE:
```
file=./snippets/set-env-vars/python/main.py
```

LANGUAGE: TypeScript
CODE:
```
file=./snippets/set-env-vars/typescript/index.ts
```

----------------------------------------

TITLE: Prepare Local Directory for Dagger Function
DESCRIPTION: Commands to create a sample directory structure and files, which can then be passed as a Directory argument to a Dagger Function. This setup demonstrates a typical local directory layout for testing Dagger's directory handling capabilities.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/arguments.mdx#_snippet_8

LANGUAGE: shell
CODE:
```
mkdir -p mydir/mysubdir
touch mydir/a mydir/b mydir/c mydir/mysubdir/y mydir/mysubdir/z
```

----------------------------------------

TITLE: Configure Vault Address and Token for Dagger
DESCRIPTION: Sets the `VAULT_ADDR` and `VAULT_TOKEN` environment variables to configure Dagger's connection and authentication with a Vault server. This is essential for Dagger to access secrets stored in Vault.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/arguments.mdx#_snippet_23

LANGUAGE: shell
CODE:
```
export VAULT_ADDR='https://example.com:8200'
export VAULT_TOKEN=abcd_1234
```

----------------------------------------

TITLE: API: Dagger Container withRegistryAuth Method
DESCRIPTION: Documents the `withRegistryAuth` method of the Dagger Container object. This method attaches credentials for future image publishing to a registry, intended for use with the `publish` method.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Container.html#_snippet_81

LANGUAGE: APIDOC
CODE:
```
Container:
  withRegistryAuth(address: string, username: string, secret: Secret)
    address: string
    username: string
    secret: Secret
    Returns: Container
```

----------------------------------------

TITLE: LiteLLM Proxy Configuration for Amazon Bedrock
DESCRIPTION: Sample LiteLLM config.yml demonstrating how to configure a model list for Amazon Bedrock, specifying the model name, LiteLLM parameters, AWS region, and required drop_params.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/configuration/llm.mdx#_snippet_4

LANGUAGE: yaml
CODE:
```
model_list:
  - model_name: bedrock-claude-3-5-sonnet
    litellm_params:
      model: bedrock/us.anthropic.claude-3-5-sonnet-20241022-v2:0
      aws_region_name: us-east-1
      drop_params: true
```

----------------------------------------

TITLE: GraphQL Query Forcing Execution (Stdout Field)
DESCRIPTION: This GraphQL query is similar to the previous one but requests the `stdout` of the `curl` command. To resolve the `stdout` field, Dagger is forced to execute the `curl` command, demonstrating how requesting a specific output overrides lazy evaluation and triggers the execution of commands with side effects.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/internals.mdx#_snippet_8

LANGUAGE: graphql
CODE:
```
query {
  container {
    from(address: "alpine:latest") {
      withExec(args: ["apk", "add", "curl"]) {
        withExec(args: ["curl", "YOUR-WEBHOOK-URL-HERE"]) {
          stdout
        }
      }
    }
  }
}
```

----------------------------------------

TITLE: Dagger Function with String Argument and Type Annotation in Python
DESCRIPTION: This Dagger Function demonstrates accepting a string argument. It highlights the importance of type annotations in Python for Dagger Functions, as the Python SDK relies on this information for API reporting, unlike external static type checkers. Functions without a return type annotation will default to None, translating to dagger.Void in the API.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/arguments.mdx#_snippet_0

LANGUAGE: python
CODE:
```
@function
def hello(self):
    return "Hello world!"
```

----------------------------------------

TITLE: Dagger Rust SDK Basic Container Pipeline
DESCRIPTION: This Rust code snippet demonstrates a simple Dagger pipeline. It connects to the Dagger engine, initializes a container from `golang:1.19`, executes `go version` inside it, and prints the standard output. It uses `tokio::main` for asynchronous execution and `eyre::Result` for error handling.
SOURCE: https://github.com/dagger/dagger/blob/main/sdk/rust/README.md#_snippet_2

LANGUAGE: Rust
CODE:
```
#[tokio::main]
async fn main() -> eyre::Result<()> {
    dagger_sdk::connect(|client| async move {
        let version = client
            .container()
            .from("golang:1.19")
            .with_exec(vec!["go", "version"])
            .stdout()
            .await?;

        println!("Hello from Dagger and {}", version.trim());
        Ok(())
    })
    .await?;

    Ok(())
}
```

----------------------------------------

TITLE: Export Directory from Dagger Function to Host (CLI)
DESCRIPTION: This snippet shows how to export a directory returned by a Dagger Function to a specified path on the host filesystem using Dagger CLI commands.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_77

LANGUAGE: shell
CODE:
```
dagger -c 'get-dir | export /home/admin/export'
```

LANGUAGE: shell
CODE:
```
get-dir | export /home/admin/export
```

LANGUAGE: shell
CODE:
```
dagger call get-dir export --path=/home/admin/export
```

----------------------------------------

TITLE: Accessing Secrets from Hashicorp Vault with Dagger
DESCRIPTION: Demonstrates how to call a Dagger function and pass a secret sourced from Hashicorp Vault using the 'vault' provider.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/features/security.mdx#_snippet_0

LANGUAGE: Shell
CODE:
```
dagger call github-api --token=vault://credentials.github
```

----------------------------------------

TITLE: Install Node.js Dependencies
DESCRIPTION: Installs all required Node.js packages for the project using npm, ensuring all build and test dependencies are met.
SOURCE: https://github.com/dagger/dagger/blob/main/sdk/rust/crates/dagger-sdk/examples/caching/app/README.md#_snippet_0

LANGUAGE: Shell
CODE:
```
npm install
```

----------------------------------------

TITLE: Use Dagger Interfaces (Go, Python, TypeScript)
DESCRIPTION: Understand how to use objects that implement Dagger interfaces as function arguments. Dagger automatically detects if an object coming from the module itself or one of its dependencies implements an interface defined in the module or its dependencies. If so, it will add new conversion functions to the object that implement the interface so it can be passed as argument. This section provides examples of passing an `Example` module (implementing `Fooer`) to a function in `MyModule` for Go, Python, and TypeScript.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/interfaces.mdx#_snippet_2

LANGUAGE: go
CODE:
```
package main

import (
	"context"
	"fmt"
	"dagger.io/dagger"
)

type MyModule struct{}

func (m *MyModule) UseFooer(ctx context.Context, fooer Fooer) (string, error) {
	msg, err := fooer.Foo(ctx)
	if err != nil {
		return "", err
	}
	return fmt.Sprintf("Received from Fooer: %s", msg), nil
}
```

LANGUAGE: python
CODE:
```
import dagger
from typing import Protocol

@dagger.interface
class Fooer(Protocol):
    async foo(self) -> str:
        ...

@dagger.module
class MyModule:
    async use_fooer(self, fooer: Fooer) -> str:
        msg = await fooer.foo()
        return f"Received from Fooer: {msg}"
```

LANGUAGE: typescript
CODE:
```
import { DaggerObject, object, func } from "@dagger.io/dagger";

interface Fooer extends DaggerObject {
  foo(): Promise<string>;
}

@object()
class MyModule {
  @func()
  useFooer(fooer: Fooer): Promise<string> {
    return fooer.foo().then(msg => `Received from Fooer: ${msg}`);
  }
}
```

----------------------------------------

TITLE: Dagger Function: Get Host Secret from File
DESCRIPTION: Illustrates passing a secret to a Dagger Function by reading it from a local host file using the `file` provider. This is useful for secrets stored in files on the host machine.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/arguments.mdx#_snippet_19

LANGUAGE: shell
CODE:
```
dagger -c 'github-api file://./github.txt'
```

LANGUAGE: shell
CODE:
```
github-api file://./github.txt
```

LANGUAGE: shell
CODE:
```
dagger call github-api --token=file://./github.txt
```

----------------------------------------

TITLE: Publish Container Image to GitHub Container Registry with Dagger
DESCRIPTION: This snippet illustrates tagging and publishing a just-in-time container image to GitHub Container Registry. It requires a username and a GitHub personal access token from an environment variable, presented across various Dagger CLI modes.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_73

LANGUAGE: shell
CODE:
```
dagger -c 'publish gchr.io user env://PASSWORD'
```

LANGUAGE: shell
CODE:
```
publish gchr.io user env://PASSWORD
```

LANGUAGE: shell
CODE:
```
dagger call publish --registry=gchr.io --username=user --password=env://PASSWORD
```

----------------------------------------

TITLE: Dagger CLI: Clone Private Git Repo with Host SSH Agent Socket
DESCRIPTION: This method allows a Dagger function to perform the Git clone operation by explicitly passing the host's SSH agent socket. This prevents hidden or unapproved use of SSH credentials, as the module requires user approval to complete the cloning operation.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/remote-repositories.mdx#_snippet_3

LANGUAGE: bash
CODE:
```
dagger call clone-with-ssh --repository git@github.com:private/secret-repo.git \
  --ref main --sock "$SSH_AUTH_SOCK"
```

----------------------------------------

TITLE: Define Dagger Module with Sub-classes (TypeScript)
DESCRIPTION: This TypeScript code demonstrates how to structure a Dagger module (`MyModule`) by importing and utilizing sub-classes (`Test`, `Lint`) from separate files. It illustrates the use of `@object()` and `@func()` decorators for defining Dagger objects and functions.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/module-structure.mdx#_snippet_10

LANGUAGE: typescript
CODE:
```
// src/index.ts
import { func, object } from "@dagger.io/dagger"

import { Test } from "./test" // in src/test.ts
import { Lint } from "./lint.ts" // in src/lint.ts

@object()
class MyModule {
  @func()
  test(): Test {
    return new Test()
  }

  @func()
  lint(): Lint {
    return new Lint()
  }
}
```

----------------------------------------

TITLE: Query HTTP Endpoint with Dagger GraphQL
DESCRIPTION: This GraphQL query utilizes Dagger's `http` field to make a request to `http://dagger.io`. It then selects the `size` and `contents` fields from the HTTP response, demonstrating how to retrieve basic information from an external URL.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/docs-graphql/data/examples/queries/http/gql.md#_snippet_0

LANGUAGE: GraphQL
CODE:
```
query {
  http(url: "http://dagger.io") {
    size
    contents
  }
}
```

----------------------------------------

TITLE: Add Remote Git Repository to Container
DESCRIPTION: Demonstrates how to mount a remote Git repository (Dagger's own GitHub repo) into a specified path within a Dagger container.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/quickstart/basics/index.mdx#_snippet_6

LANGUAGE: shell
CODE:
```
container | from alpine | with-directory /src https://github.com/dagger/dagger
```

----------------------------------------

TITLE: Dagger Secret Type API Reference
DESCRIPTION: The `Secret` type is used to represent confidential information such as passwords, API keys, or SSH keys. It ensures these values are not exposed in plaintext logs, container filesystems, or cache.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/types.mdx#_snippet_7

LANGUAGE: APIDOC
CODE:
```
Secret Type:
  Description: Represents confidential information (secrets) without exposing them in plaintext.
  Fields:
    name: Returns the name of the secret
    plaintext: Returns the plaintext value of the secret
```

----------------------------------------

TITLE: Execute Command in Container and Get Output
DESCRIPTION: Demonstrates running a command (e.g., `uname`) inside a Dagger container and retrieving its standard output.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/quickstart/basics/index.mdx#_snippet_3

LANGUAGE: shell
CODE:
```
container | from alpine | with-exec uname | stdout
```

----------------------------------------

TITLE: Dagger\Host::service Method
DESCRIPTION: Creates a service that forwards network traffic to a specified address via the host machine.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Host.html#_snippet_6

LANGUAGE: APIDOC
CODE:
```
service(array $ports, string|null $host = 'localhost')
  Description: Creates a service that forwards traffic to a specified address via the host.
  Parameters:
    $ports: array
    $host: string|null (default: 'localhost')
  Return Value: Dagger\Service
```

----------------------------------------

TITLE: Copy File to Dagger Module Runtime Container (SDKs)
DESCRIPTION: This Dagger Function accepts a `File` argument and copies the specified file to the Dagger module runtime container. This enables custom logic to manipulate files within the container. Examples are provided for Go, Python, and TypeScript SDKs.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_31

LANGUAGE: go
CODE:
```
file=./snippets/copy-file-runtime/go/main.go
```

LANGUAGE: python
CODE:
```
file=./snippets/copy-file-runtime/python/main.py
```

LANGUAGE: typescript
CODE:
```
file=./snippets/copy-file-runtime/typescript/index.ts
```

----------------------------------------

TITLE: Request and save file from HTTP/HTTPS to container (Go, Python, TypeScript)
DESCRIPTION: This Dagger Function demonstrates how to fetch a file from a given HTTP/HTTPS URL and save it within a container.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_28

LANGUAGE: go
CODE:
```
file=./snippets/read-file-http/go/main.go
```

LANGUAGE: python
CODE:
```
file=./snippets/read-file-http/python/main.py
```

LANGUAGE: typescript
CODE:
```
file=./snippets/read-file-http/typescript/index.ts
```

----------------------------------------

TITLE: Copy Local File to Dagger Container
DESCRIPTION: Explains how to copy a file from the local host machine into a Dagger container. This creates a copy of the file inside the container, returning the container with the new file.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_20

LANGUAGE: shell
CODE:
```
dagger -c 'copy-file /home/admin/archives.zip'
```

LANGUAGE: shell
CODE:
```
copy-file /home/admin/archives.zip
```

LANGUAGE: shell
CODE:
```
dagger call copy-file --f=/home/admin/archives.zip
```

----------------------------------------

TITLE: Container.stderr() API Reference
DESCRIPTION: Retrieves the buffered standard error stream of the last executed command within the Dagger Container. Returns an error if no command was executed.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Container.html#_snippet_58

LANGUAGE: APIDOC
CODE:
```
stderr(): string
  Description: The buffered standard error stream of the last executed command
  Returns an error if no command was executed
  Returns: string
```

----------------------------------------

TITLE: Assigning Command Outputs to Variables in Dagger Shell
DESCRIPTION: This example demonstrates how to use variables in Dagger Shell to chain operations. It fetches a Git repository, sets up a Node.js environment, builds an application, and then serves the build output using an Nginx container. Each step's result is stored in a variable for subsequent use, showcasing a complete build and deploy pipeline.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/features/shell.mdx#_snippet_10

LANGUAGE: shell
CODE:
```
dagger <<'.'
repo=$(git https://github.com/dagger/hello-dagger | head | tree)
env=$(container | from node:23 | with-directory /app $repo | with-workdir /app)
build=$($env | with-exec npm install | with-exec npm run build | directory ./dist)
container | from nginx | with-directory /usr/share/nginx/html $build | terminal --cmd=/bin/bash
.
```

LANGUAGE: shell
CODE:
```
repo=$(git https://github.com/dagger/hello-dagger | head | tree)
env=$(container | from node:23 | with-directory /app $repo | with-workdir /app)
build=$($env | with-exec npm install | with-exec npm run build | directory ./dist)
container | from nginx | with-directory /usr/share/nginx/html $build | terminal --cmd=/bin/bash
```

----------------------------------------

TITLE: Execute Dagger Function to Run Unit Tests with Custom Spans
DESCRIPTION: This snippet demonstrates how to execute a Dagger Function that runs unit tests on the `dagger/hello-dagger` source code repository across different Node.js versions. It highlights the emission of a custom OpenTelemetry span for each version tested, enabling detailed tracking of test execution.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_96

LANGUAGE: shell
CODE:
```
dagger call foo
```

----------------------------------------

TITLE: Expose Dagger Service on Custom Host Port
DESCRIPTION: This snippet demonstrates how to map a Dagger service's internal port to a different, custom port on the host system. By using the `--ports` argument, users can specify a desired host port (e.g., 9000) for accessing the service, providing flexibility in port management.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/services.mdx#_snippet_5

LANGUAGE: shell
CODE:
```
dagger -c 'http-service | up --ports 9000:8080'
```

LANGUAGE: shell
CODE:
```
http-service | up --ports 9000:8080
```

LANGUAGE: shell
CODE:
```
dagger call http-service up --ports 9000:8080
```

----------------------------------------

TITLE: Disable Insecure Root Capabilities in Dagger Engine
DESCRIPTION: Configuration to disable the `insecureRootCapabilities` option in Dagger Engine, thereby locking down the Dagger installation and preventing root access for exec operations.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/configuration/engine.mdx#_snippet_6

LANGUAGE: json
CODE:
```
{
  "security": {
    "insecureRootCapabilities": false
  }
}
```

LANGUAGE: toml
CODE:
```
insecure-entitlements = []
```

----------------------------------------

TITLE: Dagger CLI: `call` Subcommand Options
DESCRIPTION: Details the specific command-line options available for the `dagger call` subcommand. These options allow users to control LLM access, output format (JSON), module path, and result saving.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/reference/cli.mdx#_snippet_3

LANGUAGE: APIDOC
CODE:
```
--allow-llm strings   List of URLs of remote modules allowed to access LLM APIs, or 'all' to bypass restrictions for the entire session
  -j, --json                Present result as JSON
  -m, --mod string          Path to the module directory. Either local path or a remote git repo
  -o, --output string       Save the result to a local file or directory
```

----------------------------------------

TITLE: APIDOC: up
DESCRIPTION: Starts a Service and creates a tunnel that forwards traffic from the caller's network to that service.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Container.html#_snippet_4

LANGUAGE: APIDOC
CODE:
```
Method: up
  Signature: up(bool|null $random = false, array|null $ports = null, array|null $args = null, bool|null $useEntrypoint = false, bool|null $experimentalPrivilegedNesting = false, bool|null $insecureRootCapabilities = false, bool|null $expand = false, bool|null $noInit = false)
  Returns: string
  Parameters:
    random: bool|null (default: false)
    ports: array|null (default: null)
    args: array|null (default: null)
    useEntrypoint: bool|null (default: false)
    experimentalPrivilegedNesting: bool|null (default: false)
    insecureRootCapabilities: bool|null (default: false)
    expand: bool|null (default: false)
    noInit: bool|null (default: false)
```

----------------------------------------

TITLE: Mount Public GitHub Repository and List Contents with Dagger
DESCRIPTION: This example demonstrates mounting a public GitHub repository to `/src` and then piping the output to list the contents of that directory. This is useful for verifying that the repository content was correctly mounted and for inspecting its structure within the container.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_3

LANGUAGE: shell
CODE:
```
dagger -c 'mount-directory https://github.com/dagger/dagger#main | directory /src | entries'
```

LANGUAGE: shell
CODE:
```
mount-directory https://github.com/dagger/dagger#main | directory /src | entries
```

LANGUAGE: shell
CODE:
```
dagger call \
  mount-directory --source=https://github.com/dagger/dagger#main \
  directory --path=/src \
  entries
```

----------------------------------------

TITLE: Build Multi-Architecture Image with Cross-Compilation using Dagger Functions
DESCRIPTION: This Dagger Function demonstrates building a single multi-architecture image using cross-compilation. It requires the `containerd` utility module, which must be installed with `dagger install github.com/levlaz/daggerverse/containerd@v0.1.2` before local execution.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_44

LANGUAGE: Go
CODE:
```
file=./snippets/builds/multi-arch-cc/go/main.go
```

LANGUAGE: Python
CODE:
```
file=./snippets/builds/multi-arch-cc/python/main.py
```

LANGUAGE: TypeScript
CODE:
```
file=./snippets/builds/multi-arch-cc/typescript/index.ts
```

----------------------------------------

TITLE: Run JavaScript build script
DESCRIPTION: Executes the `build.js` JavaScript file using Node.js, initiating the React application build and test process.
SOURCE: https://github.com/dagger/dagger/blob/main/sdk/rust/crates/dagger-sdk/examples/logging/app/README.md#_snippet_2

LANGUAGE: Shell
CODE:
```
node ./build.js
```

----------------------------------------

TITLE: List Dagger Functions
DESCRIPTION: Run this command in the shell to list all available Dagger functions, including newly defined ones.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/quickstart/agent/inproject.mdx#_snippet_8

LANGUAGE: Shell
CODE:
```
dagger functions
```

----------------------------------------

TITLE: Run Dagger container as a local service with port forwarding
DESCRIPTION: Use the Dagger function chain to build a container, start it as a local service, and map container port 80 to host port 8080 for access. This allows the application to be accessed on `http://localhost:8080`.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/quickstart/ci/index.mdx#_snippet_6

LANGUAGE: shell
CODE:
```
build | as-service | up --ports=8080:80
```

----------------------------------------

TITLE: Add Single Host File to Dagger Container Filesystem
DESCRIPTION: This snippet demonstrates how to transfer a specific file, `README.md`, from the host to a Dagger container's filesystem at `/README.md` using `Container.withFile()`. It then uses `cat /README.md` inside the container to confirm the file's presence and content, illustrating precise file injection.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/chaining.mdx#_snippet_22

LANGUAGE: shell
CODE:
```
dagger <<EOF
github.com/dagger/dagger/modules/wolfi@v0.16.2 |
  container |
  with-file /README.md $(host | file ./README.md) |
  with-exec cat /README.md |
  stdout
EOF
```

LANGUAGE: shell
CODE:
```
github.com/dagger/dagger/modules/wolfi@v0.16.2 |
  container |
  with-file /README.md $(host | file ./README.md) |
  with-exec cat /README.md |
  stdout
```

LANGUAGE: shell
CODE:
```
dagger -m github.com/dagger/dagger/modules/wolfi@v0.16.2 call \
  container \
  with-file --path=/README.md --source=./README.md \
  with-exec --args="cat","/README.md" \
  stdout
```

----------------------------------------

TITLE: Install Dagger TypeScript SDK
DESCRIPTION: Instructions to install the Dagger TypeScript SDK using either npm or yarn package managers, saving it as a development dependency.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/clients-sdk.mdx#_snippet_20

LANGUAGE: shell
CODE:
```
// using npm
npm install @dagger.io/dagger@latest --save-dev
```

LANGUAGE: shell
CODE:
```
// using yarn
yarn add @dagger.io/dagger --dev
```

----------------------------------------

TITLE: Install Dagger Rust SDK Dependency
DESCRIPTION: This command adds the `dagger-sdk` crate as a dependency to your Rust project, allowing you to use the Dagger SDK functionalities.
SOURCE: https://github.com/dagger/dagger/blob/main/sdk/rust/README.md#_snippet_1

LANGUAGE: bash
CODE:
```
cargo add dagger-sdk
```

----------------------------------------

TITLE: Dagger CLI: Install Dependency Command Syntax
DESCRIPTION: This snippet provides the syntax for the `dagger install` command, which is used to add another local module as a dependency to the current module.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/reference/cli.mdx#_snippet_18

LANGUAGE: bash
CODE:
```
dagger install [options] <module>
```

----------------------------------------

TITLE: Configure Dagger CLI to Connect to Kubernetes Pod
DESCRIPTION: This command sets the `_EXPERIMENTAL_DAGGER_RUNNER_HOST` environment variable, instructing the Dagger CLI to connect to the Dagger Engine running inside the specified Kubernetes pod and namespace. This enables CLI operations against the deployed engine.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/ci/integrations/kubernetes.mdx#_snippet_6

LANGUAGE: shell
CODE:
```
_EXPERIMENTAL_DAGGER_RUNNER_HOST="kube-pod://$DAGGER_ENGINE_POD_NAME?namespace=dagger"
export _EXPERIMENTAL_DAGGER_RUNNER_HOST
```

----------------------------------------

TITLE: Export a container image to the host using Dagger Functions
DESCRIPTION: This Dagger Function returns a just-in-time container that can be exported to the host as an OCI tarball. This allows for saving the container image locally for later use or loading into other container runtimes like Docker.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_79

LANGUAGE: Go
CODE:
```
file=./snippets/export-container/go/main.go
```

LANGUAGE: Python
CODE:
```
file=./snippets/export-container/python/main.py
```

LANGUAGE: TypeScript
CODE:
```
file=./snippets/export-container/typescript/index.ts
```

----------------------------------------

TITLE: Dagger API: git
DESCRIPTION: Queries a Git repository.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Client.html#_snippet_27

LANGUAGE: APIDOC
CODE:
```
GitRepository git(string $url, bool|null $keepGitDir = true, string|null $sshKnownHosts = '', Socket|null $sshAuthSocket = null, Secret|null $httpAuthToken = null, Secret|null $httpAuthHeader = null, Service|null $experimentalServiceHost = null)
  Parameters:
    $url (string)
    $keepGitDir (bool|null)
    $sshKnownHosts (string|null)
    $sshAuthSocket (Socket|null)
    $httpAuthToken (Secret|null)
    $httpAuthHeader (Secret|null)
    $experimentalServiceHost (Service|null)
  Returns:
    GitRepository
```

----------------------------------------

TITLE: Configure 1Password Service Account Token for Dagger
DESCRIPTION: Sets the `OP_SERVICE_ACCOUNT_TOKEN` environment variable, which is required for Dagger to authenticate with 1Password service accounts. This token enables Dagger to access secrets stored in 1Password.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/arguments.mdx#_snippet_21

LANGUAGE: shell
CODE:
```
export OP_SERVICE_ACCOUNT_TOKEN="mytoken"
```

----------------------------------------

TITLE: Calling Dagger Function with Environment Variable Argument
DESCRIPTION: Provides examples of invoking a Dagger Function and passing a host environment variable as an argument using different Dagger CLI and interactive shell commands.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/arguments.mdx#_snippet_5

LANGUAGE: shell
CODE:
```
dagger -c 'github.com/shykes/daggerverse/hello@v0.3.0 | hello --greeting=$GREETING'
```

LANGUAGE: shell
CODE:
```
github.com/shykes/daggerverse/hello@v0.3.0 | hello --greeting=$GREETING
```

LANGUAGE: shell
CODE:
```
dagger -m github.com/shykes/daggerverse/hello@v0.3.0 call hello --greeting=$GREETING
```

----------------------------------------

TITLE: Grant Privileged SCC to Dagger Service Account
DESCRIPTION: This command grants the `privileged` Security Context Constraint (SCC) to the `default` service account within the `dagger` namespace. This is crucial for Dagger pods to create containers with fixed user IDs and host path volume mounts, preventing pod creation failures.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/ci/integrations/openshift.mdx#_snippet_2

LANGUAGE: shell
CODE:
```
oc adm policy add-scc-to-user privileged -z default -n dagger
```

----------------------------------------

TITLE: Create Kubernetes Secret for Dagger Cloud Token in Argo Workflows
DESCRIPTION: This shell command illustrates how to create a Kubernetes generic secret named `dagger-cloud` from a literal token value. This secret can then be mounted as an environment variable (`DAGGER_CLOUD_TOKEN`) within your Argo Workflows specification to provide authentication for Dagger Cloud.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/configuration/cloud.mdx#_snippet_5

LANGUAGE: Shell
CODE:
```
kubectl create secret generic dagger-cloud --from-literal=token=TOKEN
```

----------------------------------------

TITLE: Call auto-generated Dagger Functions
DESCRIPTION: This example illustrates how to invoke auto-generated Dagger functions directly from the CLI, such as `container-echo`, and pipe their output to stdout. When using the Dagger CLI, all names (functions, arguments, struct fields, etc.) are converted into a shell-friendly "kebab-case" style.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/clients-cli.mdx#_snippet_2

LANGUAGE: shell
CODE:
```
dagger -c 'container-echo "Welcome to Dagger!" | stdout'
```

LANGUAGE: shell
CODE:
```
container-echo "Welcome to Dagger!" | stdout
```

LANGUAGE: shell
CODE:
```
dagger call container-echo --string-arg="Welcome to Dagger!" stdout
```

----------------------------------------

TITLE: Start NGINX Service with Random Host Port Mapping in Dagger
DESCRIPTION: This snippet illustrates how to start a Dagger service and have its ports mapped to randomly assigned available ports on the host. This is achieved by using the `--random` argument with `Service.up()`, useful for avoiding port conflicts.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/chaining.mdx#_snippet_20

LANGUAGE: shell
CODE:
```
dagger -c 'github.com/kpenfound/dagger-modules/nginx@v0.1.0 | container | as-service | up --random'
```

LANGUAGE: shell
CODE:
```
github.com/kpenfound/dagger-modules/nginx@v0.1.0 | container | as-service | up --random
```

LANGUAGE: shell
CODE:
```
dagger -m github.com/dagger/dagger/modules/wolfi@v0.16.2 call container as-service up --random
```

----------------------------------------

TITLE: Use Dagger Go Module via SSH
DESCRIPTION: This example shows how to call the same Go builder Dagger module using SSH authentication. Proper SSH configuration on the Dagger host is required for this method to work. It builds a Dagger project and exports the build output.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/remote-modules.mdx#_snippet_1

LANGUAGE: shell
CODE:
```
dagger -m git@github.com:kpenfound/dagger-modules/golang@v0.2.0 call \
  build --source=https://github.com/dagger/dagger --args=./cmd/dagger \
  export --path=./build
```

----------------------------------------

TITLE: Define Dagger Function Returning Float
DESCRIPTION: This snippet demonstrates how to define a Dagger Function that accepts two floating-point numbers as arguments and returns their sum. It highlights language-specific considerations for handling float types, such as TypeScript's 'number' type and Java's primitive 'float' or boxed 'Float'.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/return-values.mdx#_snippet_2

LANGUAGE: go
CODE:
```
file=./snippets/functions/arguments-return-values-float/go/main.go
```

LANGUAGE: python
CODE:
```
file=./snippets/functions/arguments-return-values-float/python/main.py
```

LANGUAGE: typescript
CODE:
```
file=./snippets/functions/arguments-return-values-float/typescript/index.ts
```

LANGUAGE: php
CODE:
```
file=./snippets/functions/arguments-return-values-float/php/src/MyModule.php
```

LANGUAGE: java
CODE:
```
file=./snippets/functions/arguments-return-values-float/java/src/main/java/io/dagger/modules/mymodule/MyModule.java
```

----------------------------------------

TITLE: GraphQL Query to Get Host Directory ID
DESCRIPTION: This GraphQL query instructs Dagger to obtain the unique identifier (ID) for a specific directory on the host machine. The ID represents the state of the directory, allowing it to be referenced in subsequent Dagger operations, such as copying it into a container.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/internals.mdx#_snippet_10

LANGUAGE: graphql
CODE:
```
query {
  host {
    directory(path: "./hello") {
      id
    }
  }
}
```

----------------------------------------

TITLE: Dagger GraphQL Query: Container Initialization from Image
DESCRIPTION: This snippet highlights the initial step of a Dagger GraphQL query. It requests the 'from' field of the 'Container' object type, providing an image address. Dagger resolves this by initializing a new container from the specified image and returning a 'Container' object.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/internals.mdx#_snippet_1

LANGUAGE: graphql
CODE:
```
query {
  container {
    from(address: "alpine:latest") {
      ...
    }
  }
}
```

----------------------------------------

TITLE: Calling Dagger Function: version
DESCRIPTION: This snippet demonstrates various ways to invoke the 'version' Dagger Function. It includes examples for the standard system shell, the interactive Dagger shell (where 'dagger' is typed first), and the Dagger CLI, showcasing the flexibility of Dagger's execution environments.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/partials/_complex_constructor_output.mdx#_snippet_0

LANGUAGE: shell
CODE:
```
dagger -c version
```

LANGUAGE: shell
CODE:
```
version
```

LANGUAGE: shell
CODE:
```
dagger call version
```

----------------------------------------

TITLE: Container.from Method
DESCRIPTION: Downloads a container image from an OCI registry and applies its state to the current container. All previous state of the container will be lost upon successful download.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/api/reference/index.html#_snippet_90

LANGUAGE: APIDOC
CODE:
```
Container.from: Container!
  Download a container image, and apply it to the container state. All previous state will be lost.
  Arguments:
    address: String!
      Address of the container image to download, in standard OCI ref format. Example:"registry.dagger.io/engine:latest"
```

----------------------------------------

TITLE: Container Method: build
DESCRIPTION: Initializes this container from a Dockerfile build.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/api/reference/index.html#_snippet_77

LANGUAGE: APIDOC
CODE:
```
build - Container!
  Arguments:
    context - DirectoryID!
      Directory context used by the Dockerfile.
    dockerfile - String
      Path to the Dockerfile to use.
    target - String
      Target build stage to build.
    buildArgs - [BuildArg!]
      Additional build arguments.
    secrets - [SecretID!]
      Secrets to pass to the build.
      They will be mounted at /run/secrets/[secret-name] in the build container
      They can be accessed in the Dockerfile using the "secret" mount type and mount path /run/secrets/[secret-name], e.g. RUN --mount=type=secret,id=my-secret curl [http://example.com?token=$(cat /run/secrets/my-secret)](http://example.com?token=$(cat /run/secrets/my-secret))
    noInit - Boolean
      If set, skip the automatic init process injected into containers created by RUN statements.
      This should only be used if the user requires that their exec processes be the pid 1 process in the container. Otherwise it may result in unexpected behavior.
```

----------------------------------------

TITLE: Container API: Mount Directory (PHP/APIDOC)
DESCRIPTION: Retrieves this container plus a directory mounted at the given path.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Container.html#_snippet_76

LANGUAGE: APIDOC
CODE:
```
Container::withMountedDirectory(string $path, Directory $source, string|null $owner = '', bool|null $expand = false)
  Description: Retrieves this container plus a directory mounted at the given path.
  Parameters:
    $path: string
    $source: Directory
    $owner: string|null (default: '')
    $expand: bool|null (default: false)
  Returns: Container
```

----------------------------------------

TITLE: Install Specific Dagger CLI Stable Version
DESCRIPTION: This snippet demonstrates how to install a particular stable version of the Dagger CLI using the `install.sh` script by setting the `DAGGER_VERSION` environment variable.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/partials/_install-cli.mdx#_snippet_1

LANGUAGE: shell
CODE:
```
curl -fsSL https://dl.dagger.io/dagger/install.sh | DAGGER_VERSION=${daggerVersion} BIN_DIR=/usr/local/bin sh
```

LANGUAGE: shell
CODE:
```
curl -fsSL https://dl.dagger.io/dagger/install.sh | DAGGER_VERSION=${daggerVersion} BIN_DIR=$HOME/.local/bin sh
```

----------------------------------------

TITLE: Use Dagger Go Module via HTTPS
DESCRIPTION: This example demonstrates how to call a Go builder Dagger module hosted in a public GitHub repository using HTTPS for authentication. It builds a Dagger project and exports the build output to a local path.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/remote-modules.mdx#_snippet_0

LANGUAGE: shell
CODE:
```
dagger -m github.com/kpenfound/dagger-modules/golang@v0.2.0 call \
  build --source=https://github.com/dagger/dagger --args=./cmd/dagger \
  export --path=./build
```

----------------------------------------

TITLE: Access Dagger Engine Logs via Docker
DESCRIPTION: This snippet provides shell commands to identify the running Dagger Engine Docker container and then retrieve its detailed logs. This is useful for diagnosing issues related to the engine's internal operations.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/troubleshooting.mdx#_snippet_6

LANGUAGE: shell
CODE:
```
DAGGER_ENGINE_DOCKER_CONTAINER="$(docker container list --all --filter 'name=^dagger-engine-*' --format '{{.Names}}')"
docker logs $DAGGER_ENGINE_DOCKER_CONTAINER
```

----------------------------------------

TITLE: Dagger Function to Cache APT Packages
DESCRIPTION: This Dagger Function demonstrates how to create and use a cache volume to store APT packages, significantly speeding up subsequent runs of `apt-get install`. It mounts a Dagger cache volume to `/var/cache/apt/archives` within a Debian container, then updates package lists and installs Maven and MariaDB server.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/quickstart/basics/index.mdx#_snippet_14

LANGUAGE: Go
CODE:
```
func (m *Basics) Env(ctx context.Context) *dagger.Container {
	aptCache := dag.CacheVolume("apt-cache")
	return dag.Container().
		From("debian:latest").
		WithMountedCache("/var/cache/apt/archives", aptCache).
		WithExec([]string{"apt-get", "update"}).
		WithExec([]string{"apt-get", "install", "--yes", "maven", "mariadb-server"})
}
```

LANGUAGE: Python
CODE:
```
@function
def env(self) -> dagger.Container:
    apt_cache = dag.cache_volume("apt-cache")
    return (
        dag.container()
        .from_("debian:latest")
        .with_mounted_cache("/var/cache/apt/archives", apt_cache)
        .with_exec(["apt-get", "update"])
        .with_exec(["apt-get", "install", "--yes", "maven", "mariadb-server"])
    )
```

LANGUAGE: TypeScript
CODE:
```
@func()
env(): Container {
  let aptCache = dag.cacheVolume("apt-cache")
  return dag.container()
    .from("debian:latest")
    .withMountedCache("/var/cache/apt/archives", aptCache)
    .withExec(["apt-get", "update"])
    .withExec(["apt-get", "install", "--yes", "maven", "mariadb-server"])
}
```

LANGUAGE: PHP
CODE:
```
#[DaggerFunction]
public function env(): Container
{
  $aptCache = dag()->cacheVolume('apt-cache');
  return dag()
    ->container()
    ->from('debian:latest')
    ->withMountedCache('/var/cache/apt/archives', $aptCache)
    ->withExec(['apt-get', 'update'])
    ->withExec(['apt-get', 'install', '--yes', 'maven', 'mariadb-server']);
}
```

LANGUAGE: Java
CODE:
```
  @Function
  public Container env() {
    CacheVolume aptCache = dag().cacheVolume("apt-cache");
    return dag()
        .container()
        .from("debian:latest")
        .withMountedCache("/var/cache/apt/archives", aptCache)
        .withExec(List.of("apt-get", "update"))
        .withExec(List.of("apt-get", "install", "--yes", "maven", "mariadb-server"));
  }
```

----------------------------------------

TITLE: Dagger Core Types Overview
DESCRIPTION: Lists the fundamental Dagger API types that serve as arguments and return values for Dagger Functions, along with their brief descriptions.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/types.mdx#_snippet_0

LANGUAGE: APIDOC
CODE:
```
Type | Description
-----|-------------
CacheVolume | A directory whose contents persist across runs
Container | An OCI-compatible container
CurrentModule | The current Dagger module and its context
Engine | The Dagger Engine configuration and state
Directory | A directory (local path or Git reference)
EnvVariable | An environment variable name and value
Env | An environment variable name and value
File | A file
GitRepository | A Git repository
GitRef | A Git reference (tag, branch, or commit)
Host | The Dagger host environment
LLM | A Large Language Model (LLM)
Module | A Dagger module
Port | A port exposed by a container
Secret | A secret credential like a password, access token or key)
Service | A content-addressed service providing TCP connectivity
Socket | A Unix or TCP/IP socket that can be mounted into a container
Terminal | An interactive terminal session
```

----------------------------------------

TITLE: Execute Dagger Functions to Persist Service State
DESCRIPTION: Illustrates how to interact with a Dagger service to set and retrieve data, demonstrating the persistence of service state across runs using shell commands.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/services.mdx#_snippet_11

LANGUAGE: shell
CODE:
```
dagger -c 'set foo 123'
dagger -c 'get foo'
```

LANGUAGE: shell
CODE:
```
set foo 123
get foo
```

LANGUAGE: shell
CODE:
```
dagger call set --key=foo --value=123
dagger call get --key=foo
```

----------------------------------------

TITLE: Add TypeScript Packages with Runtime Package Managers
DESCRIPTION: Commands to add TypeScript packages using `npm` for Node.js, `bun install` for Bun, or `deno add` for Deno, depending on the chosen runtime.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/packages.mdx#_snippet_3

LANGUAGE: shell
CODE:
```
npm install pm2
```

LANGUAGE: shell
CODE:
```
bun install pm2
```

LANGUAGE: shell
CODE:
```
deno add jsr:@celusion/simple-validation
```

----------------------------------------

TITLE: GraphQL Query: Download file using a container and `exec`
DESCRIPTION: Shows a complex example of downloading a file using the `Container` type, which models filesystem state and OCI artifacts. It involves installing `curl` and then using it to download a file within the container.
SOURCE: https://github.com/dagger/dagger/blob/main/core/schema/README.md#_snippet_3

LANGUAGE: graphql
CODE:
```
"""
Download a file over HTTP in a very convoluted way:

1. Download a base linux container
2. Install curl
3. Download the file into the container
4. Load and return the file
"""
query convolutedDownload($url: String!) {
  container {
    from(address: "index.docker.io/alpine:latest") {
      exec(args: ["apk", "add", "curl"]) {
        exec(args: ["curl", "-o", "/tmp/download", $url]) {
          file(path: "/tmp/download") {
            id
         }
      }
    }
  }
}
```

----------------------------------------

TITLE: Install Dagger Python SDK with pip
DESCRIPTION: Install the Dagger Python SDK from PyPI using the `pip` package manager. This is the recommended way to get started with the SDK.
SOURCE: https://github.com/dagger/dagger/blob/main/sdk/python/README.md#_snippet_0

LANGUAGE: shell
CODE:
```
pip install dagger-io
```

----------------------------------------

TITLE: Copy Filtered Directory/Repo to Container (SDKs)
DESCRIPTION: This Dagger Function copies a specified directory (local or remote Git repository) to the `/src` path in a container, applying pre-defined filter patterns to exclude sub-directories and files. It's an example of pre-call filtering with directory filters. Examples are provided for Go, Python, and TypeScript SDKs.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_33

LANGUAGE: go
CODE:
```
file=./snippets/copy-filter-dir-pre/go/main.go
```

LANGUAGE: python
CODE:
```
file=./snippets/copy-filter-dir-pre/python/main.py
```

LANGUAGE: typescript
CODE:
```
file=./snippets/copy-filter-dir-pre/typescript/index.ts
```

----------------------------------------

TITLE: Create Dagger TypeScript Example Module with Greeter Function
DESCRIPTION: This snippet demonstrates how to set up a Dagger TypeScript example module, including directory creation and initialization, followed by adding an `Examples` class with an asynchronous `greeterHello` function. This function calls a `Greeter` module to get a greeting and handles the promise resolution, showcasing Dagger module interaction in TypeScript.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/module-tests.mdx#_snippet_4

LANGUAGE: Bash
CODE:
```
mkdir -p examples/typescript
cd examples/typescript
dagger init --name=examples/typescript --sdk=typescript --source=.
dagger install ../..
```

LANGUAGE: TypeScript
CODE:
```
@object()
export class Examples {
  @func()
  greeterHello(): Promise<void> {
    return dag
      .greeter()
      .hello("World")
      .then((_: string) => {
        // Do something with the greeting

        return;
      });
  }
}
```

----------------------------------------

TITLE: Dagger CLI: Global Command Options
DESCRIPTION: Lists the common command-line options applicable to the main `dagger` command and often inherited by its subcommands. These options control various behaviors such as debugging, interactivity, module loading, and output verbosity.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/reference/cli.mdx#_snippet_1

LANGUAGE: APIDOC
CODE:
```
--allow-llm strings            List of URLs of remote modules allowed to access LLM APIs, or 'all' to bypass restrictions for the entire session
  -c, --command string               Execute a dagger shell command
  -d, --debug                        Show debug logs and full verbosity
  -i, --interactive                  Spawn a terminal on container exec failure
      --interactive-command string   Change the default command for interactive mode (default "/bin/sh")
  -m, --mod string                   Path to the module directory. Either local path or a remote git repo
      --model string                 LLM model to use (e.g., 'claude-3-5-sonnet', 'gpt-4o')
  -E, --no-exit                      Leave the TUI running after completion
  -M, --no-mod                       Don't load module during shell startup (mutually exclusive with --mod)
      --progress string              Progress output format (auto, plain, tty) (default "auto")
  -q, --quiet count                  Reduce verbosity (show progress, but clean up at the end)
  -s, --silent                       Do not show progress at all
  -v, --verbose count                Increase verbosity (use -vv or -vvv for more)
  -w, --web                          Open trace URL in a web browser
```

----------------------------------------

TITLE: Build Application with Cached Dagger Dependencies
DESCRIPTION: This example shows how to invoke a Dagger Function to build an application, leveraging the previously configured cache for dependencies. This command triggers the optimized build process.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_82

LANGUAGE: shell
CODE:
```
dagger -c 'build .'
```

LANGUAGE: shell
CODE:
```
build .
```

LANGUAGE: shell
CODE:
```
dagger call build --source=.
```

----------------------------------------

TITLE: Create Dagger Python Example Module with Greeter Function
DESCRIPTION: This snippet demonstrates how to set up a Dagger Python example module, including directory creation and initialization, followed by adding an `Examples` class with an asynchronous `greeter_hello` function. This function calls a `Greeter` module to get a greeting, illustrating a common Dagger module pattern.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/module-tests.mdx#_snippet_3

LANGUAGE: Bash
CODE:
```
mkdir -p examples/python
cd examples/python
dagger init --name=examples/python --sdk=python --source=.
dagger install ../..
```

LANGUAGE: Python
CODE:
```
@object_type
class Examples:
    @function
    async def greeter_hello(self):
        greeting = await dag.greeter().hello("World")

       	# Do something with the greeting
```

----------------------------------------

TITLE: Implement Dagger Module Test Function
DESCRIPTION: Example Dagger Functions written within a test module to verify the functionality of a main module. These functions call the main module's public API and assert expected outcomes, demonstrating how to use Dagger itself for module testing.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/module-tests.mdx#_snippet_1

LANGUAGE: Go
CODE:
```
func (m *Tests) Hello(ctx context.Context) error {
	greeting, err := dag.Greeter().Hello(ctx, "World")
	if err != nil {
		return err
	}

	if greeting != "Hello, World!" {
		return errors.New("unexpected greeting")
	}

	return nil
}
```

LANGUAGE: Python
CODE:
```
@object_type
class Tests:
    @function
    async def hello(self):
        greeting = await dag.greeter().hello("World")

        if greeting != "Hello, World!":
            raise Exception("unexpected greeting")
```

LANGUAGE: TypeScript
CODE:
```
@object()
export class Tests {
  @func()
  hello(): Promise<void> {
    return dag
      .greeter()
      .hello("World")
      .then((value: string) => {
        if (value != "Hello, World!") {
          throw new Error("unexpected greeting");
        }

        return;
      });
  }
}
```

----------------------------------------

TITLE: Using a Secret in a Dagger Function Chain
DESCRIPTION: Demonstrates how to securely use a secret (sourced from an environment variable) within a Dagger container function chain, preventing its exposure in logs or filesystem. This example shows different ways to achieve this using Dagger's shell interfaces.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/secrets.mdx#_snippet_1

LANGUAGE: shell
CODE:
```
dagger <<'EOF'
container |
  from alpine:latest |
  with-secret-variable MY_SECRET env://API_TOKEN |
  with-exec -- sh -c 'echo this is the secret: $MY_SECRET' |
  stdout
EOF
```

LANGUAGE: shell
CODE:
```
container |
  from alpine:latest |
  with-secret-variable MY_SECRET env://API_TOKEN |
  with-exec -- sh -c 'echo this is the secret: $MY_SECRET' |
  stdout
```

LANGUAGE: shell
CODE:
```
dagger core container \
  from --address=alpine:latest \
  with-secret-variable --name="MY_SECRET" --secret="env://API_TOKEN" \
  with-exec --args="sh","-c",'echo this is the secret: $MY_SECRET' \
  stdout
```

----------------------------------------

TITLE: Dagger Container API: sync
DESCRIPTION: Forces the evaluation of the pipeline within the Dagger engine. It does not run the default command if no `exec` has been set.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/api/reference/index.html#_snippet_103

LANGUAGE: APIDOC
CODE:
```
sync: ContainerID!
  description: Forces evaluation of the pipeline in the engine.
  note: It doesn't run the default command if no exec has been set.
```

----------------------------------------

TITLE: Container.sync() API Reference
DESCRIPTION: Forces the evaluation of the Dagger pipeline in the engine. Note that it does not run the default command if no `exec` has been set.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Container.html#_snippet_60

LANGUAGE: APIDOC
CODE:
```
sync(): ContainerId
  Description: Forces evaluation of the pipeline in the engine.
  It doesn't run the default command if no exec has been set.
  Returns: ContainerId
```

----------------------------------------

TITLE: Container.up() API Reference
DESCRIPTION: Starts a Service and creates a tunnel that forwards traffic from the caller's network to that service. Ensure exposed ports are set before calling this API.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Container.html#_snippet_62

LANGUAGE: APIDOC
CODE:
```
up(random: bool|null = false, ports: array|null = null, args: array|null = null, useEntrypoint: bool|null = false, experimentalPrivilegedNesting: bool|null = false, insecureRootCapabilities: bool|null = false, expand: bool|null = false, noInit: bool|null = false): void
  Description: Starts a Service and creates a tunnel that forwards traffic from the caller's network to that service.
  Be sure to set any exposed ports before calling this api.
  Parameters:
    random: bool|null
    ports: array|null
    args: array|null
    useEntrypoint: bool|null
    experimentalPrivilegedNesting: bool|null
    insecureRootCapabilities: bool|null
    expand: bool|null
    noInit: bool|null
  Returns: void
```

----------------------------------------

TITLE: Verify Dagger CLI Installation and Location
DESCRIPTION: This snippet provides commands to verify the successful installation of Dagger CLI and to check its installed location and version on different operating systems.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/partials/_install-cli.mdx#_snippet_2

LANGUAGE: shell
CODE:
```
type dagger
# Expected output on macOS ARM:
# dagger is /opt/homebrew/bin/dagger
# Expected output on macOS Intel:
# dagger is /usr/local/bin/dagger
```

LANGUAGE: shell
CODE:
```
./bin/dagger version
# Expected output: dagger v${daggerVersion} (registry.dagger.io/engine:v${daggerVersion}) darwin/amd64
```

LANGUAGE: shell
CODE:
```
type dagger
# Expected output: dagger is $HOME/.local/bin/dagger
```

LANGUAGE: shell
CODE:
```
./bin/dagger version
# Expected output: dagger v${daggerVersion} (registry.dagger.io/engine:v${daggerVersion}) linux/amd64
```

LANGUAGE: powershell
CODE:
```
dagger version
```

----------------------------------------

TITLE: Initialize Dagger Python Module and Open IDE with uv
DESCRIPTION: For an IDE to properly recognize a Dagger Python module and its dependencies, all packages must be installed within an activated virtual environment. This example demonstrates using `dagger develop` to set up the module and `uv run code .` to launch Visual Studio Code, ensuring autocompletions function correctly. This approach relies on `uv` for dependency management.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/ide-integration.mdx#_snippet_2

LANGUAGE: shell
CODE:
```
dagger develop
uv run code .
```

----------------------------------------

TITLE: Invoke Dagger Function for Container Vulnerability Scan
DESCRIPTION: Illustrates how to invoke a Dagger Function that scans a container for vulnerabilities using Trivy, showing different Dagger CLI invocation methods.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/arguments.mdx#_snippet_17

LANGUAGE: shell
CODE:
```
dagger -c 'github.com/jpadams/daggerverse/trivy@v0.3.0 | scan-container index.docker.io/alpine:latest'
```

LANGUAGE: shell
CODE:
```
github.com/jpadams/daggerverse/trivy@v0.3.0 | scan-container index.docker.io/alpine:latest
```

LANGUAGE: shell
CODE:
```
dagger -m github.com/jpadams/daggerverse/trivy@v0.3.0 call scan-container --ctr=index.docker.io/alpine:latest
```

----------------------------------------

TITLE: APIDOC: Env.withSecretOutput
DESCRIPTION: Declares a desired Secret output to be assigned in the environment. This method is used to specify an output of type Secret that will be made available for secure consumption or further processing.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Env.html#_snippet_34

LANGUAGE: APIDOC
CODE:
```
Method: withSecretOutput
Description: Declare a desired Secret output to be assigned in the environment
Parameters:
  - name: $name
    type: string
  - name: $description
    type: string
Returns: Env
```

----------------------------------------

TITLE: Run Dagger Python example from console
DESCRIPTION: Execute the `main.py` Dagger pipeline from the command line, passing a string argument to the `cowsay` program. This demonstrates how to invoke a Dagger pipeline and shows the expected output, including the ASCII art.
SOURCE: https://github.com/dagger/dagger/blob/main/sdk/python/README.md#_snippet_3

LANGUAGE: console
CODE:
```
$ python main.py "Simple is better than complex"
  _____________________________
| Simple is better than complex |
  =============================
                             \
                              \
                                ^__^
                                (oo)\_______
                                (__)\       )\/\
                                    ||----w |
                                    ||     ||
```

----------------------------------------

TITLE: Set up Dagger project environment with standard pip
DESCRIPTION: Guide to setting up a Dagger project environment using standard `pip`. It involves creating and activating a virtual environment, then installing dependencies from `requirements.lock`.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/ide-integration.mdx#_snippet_5

LANGUAGE: Shell
CODE:
```
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.lock -e ./sdk -e .
```

----------------------------------------

TITLE: Execute Dagger Multi-Architecture Build (Native Emulation) from Shell
DESCRIPTION: This example demonstrates how to execute a Dagger multi-architecture image build using native emulation from different shell environments. It shows commands for System shell, Dagger Shell, and Dagger CLI.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_43

LANGUAGE: System shell
CODE:
```
dagger -c 'build https://github.com/golang/example#master:hello'
```

LANGUAGE: Dagger Shell
CODE:
```
build https://github.com/golang/example#master:hello
```

LANGUAGE: Dagger CLI
CODE:
```
dagger call build --src="https://github.com/golang/example#master:hello"
```

----------------------------------------

TITLE: Import Dagger TypeScript SDK Module
DESCRIPTION: Demonstrates how to import the `connect` function from the Dagger TypeScript SDK. This is the entry point for interacting with Dagger pipelines in your TypeScript or JavaScript application.
SOURCE: https://github.com/dagger/dagger/blob/main/sdk/typescript/README.md#_snippet_7

LANGUAGE: TypeScript
CODE:
```
import { connect } from "@dagger.io/dagger"
```

----------------------------------------

TITLE: Control Dagger Service Lifecycle (Redis)
DESCRIPTION: Demonstrates how to explicitly start and stop a Dagger service, using a Redis service as an example. It covers the Dagger Function implementation in Go, Python, and TypeScript, as well as command-line execution via System shell, Dagger Shell, and Dagger CLI.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_68

LANGUAGE: go
CODE:
```
file=../api/snippets/services/start-stop-services/go/main.go
```

LANGUAGE: python
CODE:
```
file=../api/snippets/services/start-stop-services/python/main.py
```

LANGUAGE: typescript
CODE:
```
file=../api/snippets/services/start-stop-services/typescript/index.ts
```

LANGUAGE: shell
CODE:
```
dagger -c redis-service
```

LANGUAGE: shell
CODE:
```
redis-service
```

LANGUAGE: shell
CODE:
```
dagger call redis-service
```

----------------------------------------

TITLE: Dagger GraphQL Query: Retrieving Standard Output
DESCRIPTION: This snippet shows the final step of a Dagger GraphQL query: retrieving the standard output. It requests the 'stdout' field of the 'Container' object. Dagger resolves this by returning a String containing the result of the last executed command from the container.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/internals.mdx#_snippet_3

LANGUAGE: graphql
CODE:
```
query {
  container {
    from(address: "alpine:latest") {
      withExec(args: ["apk", "info"]) {
        stdout
      }
    }
  }
}
```

----------------------------------------

TITLE: Dagger: `connection` Function API
DESCRIPTION: Documents the `connection` function, which is used to establish a connection to the Dagger engine. This function likely handles the setup and teardown of the Dagger client.
SOURCE: https://github.com/dagger/dagger/blob/main/sdk/python/docs/connection.rst#_snippet_0

LANGUAGE: APIDOC
CODE:
```
dagger.connection()
  Description: Establishes a connection to the Dagger engine.
```

----------------------------------------

TITLE: GraphQL: Query Git Repository Branch Content
DESCRIPTION: Example GraphQL query to fetch the content of a specific file within a branch of a Git repository using the `git` query. This demonstrates accessing a file within the `.git` directory.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/api/reference/index.html#_snippet_19

LANGUAGE: GraphQL
CODE:
```
query {
  git(url: "https://github.com/dagger/dagger", keepGitDir: true) {
    branch(name: "main") {
      tree {
        file(path: ".git/refs/heads/main") {
          contents
        }
      }
    }
  }
}
```

----------------------------------------

TITLE: Copy Private GitHub Repository to Container with Dagger
DESCRIPTION: This snippet illustrates how to copy a private GitHub repository (e.g., `user/foo`) into a Dagger container at `/src`. It uses an SSH URL for authentication, creating a copy of the repository's contents within the container. Ensure your Dagger environment has the necessary SSH keys configured for access.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_6

LANGUAGE: shell
CODE:
```
dagger -c 'copy-directory ssh://git@github.com/user/foo#main'
```

LANGUAGE: shell
CODE:
```
copy-directory ssh://git@github.com/user/foo#main
```

LANGUAGE: shell
CODE:
```
dagger call copy-directory --source=ssh://git@github.com/user/foo#main
```

----------------------------------------

TITLE: Start interactive terminal in Dagger container
DESCRIPTION: This snippet demonstrates how to initiate an interactive terminal session within a Dagger container using the `Container.terminal()` API. It shows examples for System shell, Dagger Shell, and Dagger CLI, specifically using a Wolfi container builder Dagger Function to create the container.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/chaining.mdx#_snippet_4

LANGUAGE: shell
CODE:
```
dagger -c 'github.com/dagger/dagger/modules/wolfi@v0.16.2 | container --packages=cowsay | terminal'
```

LANGUAGE: shell
CODE:
```
github.com/dagger/dagger/modules/wolfi@v0.16.2 | container --packages=cowsay | terminal
```

LANGUAGE: shell
CODE:
```
dagger -m github.com/dagger/dagger/modules/wolfi@v0.16.2 call \
  container --packages="cowsay" \
  terminal
```

----------------------------------------

TITLE: Dagger\Host::directory Method
DESCRIPTION: Accesses a directory on the host machine. Allows specifying paths to include or exclude, and cache behavior.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Host.html#_snippet_3

LANGUAGE: APIDOC
CODE:
```
directory(string $path, array|null $exclude = null, array|null $include = null, bool|null $noCache = false)
  Description: Accesses a directory on the host.
  Parameters:
    $path: string
    $exclude: array|null (default: null)
    $include: array|null (default: null)
    $noCache: bool|null (default: false)
  Return Value: Dagger\Directory
```

----------------------------------------

TITLE: Add Dagger Java SDK dependency to Maven project
DESCRIPTION: Include the Dagger Java SDK as a dependency in your Maven project's `pom.xml` by adding the specified `<dependency>` block.
SOURCE: https://github.com/dagger/dagger/blob/main/sdk/java/README.md#_snippet_7

LANGUAGE: xml
CODE:
```
<dependency>
  <groupId>io.dagger</groupId>
  <artifactId>dagger-java-sdk</artifactId>
  <version>0.6.2-SNAPSHOT</version>
</dependency>
```

----------------------------------------

TITLE: Call Dagger Function to Get HTTP Service
DESCRIPTION: This snippet demonstrates how to invoke a Dagger Function that returns an HTTP service. It provides examples for executing the command across different Dagger CLI and system shell environments, illustrating the flexibility of Dagger's command-line interface.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/services.mdx#_snippet_0

LANGUAGE: shell
CODE:
```
dagger -c get
```

LANGUAGE: shell
CODE:
```
get
```

LANGUAGE: shell
CODE:
```
dagger call get
```

----------------------------------------

TITLE: Call Dagger Function with Local Directory Argument
DESCRIPTION: Demonstrates various ways to invoke a Dagger Function and pass a local filesystem path as a Directory argument using different Dagger CLI modes. This illustrates how to interact with a Dagger Function that expects a Directory input.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/arguments.mdx#_snippet_9

LANGUAGE: shell
CODE:
```
dagger -c 'tree mydir 2'
```

LANGUAGE: shell
CODE:
```
tree mydir 2
```

LANGUAGE: shell
CODE:
```
dagger call tree --src=mydir --depth=2
```

----------------------------------------

TITLE: Dagger CLI: Main Command Syntax
DESCRIPTION: Illustrates the fundamental structure for executing the Dagger CLI, showing how to combine the main `dagger` command with options and either subcommands or file arguments.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/reference/cli.mdx#_snippet_0

LANGUAGE: APIDOC
CODE:
```
dagger [options] [subcommand | file...]
```

----------------------------------------

TITLE: Dagger Container: `withMountedCache` Method
DESCRIPTION: Retrieves this container plus a cache volume mounted at the given path. This method allows configuring the cache volume identifier, an optional source directory for initial content, sharing mode, owner, and path expansion.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/api/reference/index.html#_snippet_120

LANGUAGE: APIDOC
CODE:
```
withMountedCache(
  path: String!,
  cache: CacheVolumeID!,
  source: DirectoryID,
  sharing: CacheSharingMode,
  owner: String,
  expand: Boolean
): Container!
  path: String! - Location of the cache directory (e.g., "/root/.npm").
  cache: CacheVolumeID! - Identifier of the cache volume to mount.
  source: DirectoryID - Identifier of the directory to use as the cache volume's root.
  sharing: CacheSharingMode - Sharing mode of the cache volume.
  owner: String - A user:group to set for the mounted cache directory. Note that this changes the ownership of the specified mount along with the initial filesystem provided by source (if any). It does not have any effect if/when the cache has already been created. The user and group can either be an ID (1000:1000) or a name (foo:bar). If the group is omitted, it defaults to the same as the user.
  expand: Boolean - Replace "${VAR}" or "$VAR" in the value of path according to the current environment variables defined in the container (e.g. "/$VAR/foo").
```

----------------------------------------

TITLE: Configure Dagger connection for debug logging
DESCRIPTION: This Python snippet shows how to configure a Dagger connection to stream engine logs to `sys.stderr`. This is useful for debugging pipelines by providing verbose output during execution.
SOURCE: https://github.com/dagger/dagger/blob/main/sdk/python/README.md#_snippet_4

LANGUAGE: python
CODE:
```
config = dagger.Config(log_output=sys.stderr)
async with dagger.connection(config):
    ...
```

----------------------------------------

TITLE: Env.withSecretInput API Method
DESCRIPTION: Creates or updates a binding of type Secret in the environment.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/api/reference/index.html#_snippet_207

LANGUAGE: APIDOC
CODE:
```
Env.withSecretInput(name: String!, value: SecretID!, description: String!) -> Env!
  name: The name of the binding
  value: The Secret value to assign to the binding
  description: The purpose of the input
```

----------------------------------------

TITLE: Execute Dagger Function for Simple Directory Operations
DESCRIPTION: This snippet demonstrates how to execute a Dagger Function to clone Dagger's GitHub repository and open a terminal session within the repository directory. It shows variations for System shell, Dagger Shell, and Dagger CLI.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_94

LANGUAGE: shell
CODE:
```
dagger -c simple-directory
```

LANGUAGE: shell
CODE:
```
simple-directory
```

LANGUAGE: shell
CODE:
```
dagger call simple-directory
```

----------------------------------------

TITLE: Container Property: insecureRootCapabilities
DESCRIPTION: Describes the `insecureRootCapabilities` property, which allows executing commands with root privileges. This option should be used with extreme caution due to security implications.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/api/reference/index.html#_snippet_110

LANGUAGE: APIDOC
CODE:
```
Property: insecureRootCapabilities
Type: Boolean
Description: Execute the command with all root capabilities. This is similar to running a command with "sudo" or executing "docker run" with the "--privileged" flag. Containerization does not provide any security guarantees when using this option. It should only be used when absolutely necessary and only with trusted commands.
```

----------------------------------------

TITLE: Print File Contents with Dagger Functions (File.contents())
DESCRIPTION: This example demonstrates using the `File.contents()` method to print the JSON report of a linter run. It utilizes the Dagger Ruff module to lint a repository and then retrieves the report's content.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/chaining.mdx#_snippet_13

LANGUAGE: System shell
CODE:
```
dagger <<EOF
github.com/dagger/dagger/modules/ruff |
  lint https://github.com/dagger/dagger |
  report |
  contents
EOF
```

LANGUAGE: Dagger Shell
CODE:
```
github.com/dagger/dagger/modules/ruff |
  lint https://github.com/dagger/dagger |
  report |
  contents
```

LANGUAGE: Dagger CLI
CODE:
```
dagger -m github.com/dagger/dagger/modules/ruff call \
  lint --source=https://github.com/dagger/dagger \
  report \
  contents
```

----------------------------------------

TITLE: Open Interactive Terminal Session in Container
DESCRIPTION: Illustrates how to open an interactive terminal session within a running Dagger container, allowing direct interaction with the container's shell.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/quickstart/basics/index.mdx#_snippet_2

LANGUAGE: shell
CODE:
```
container | from alpine | terminal
```

----------------------------------------

TITLE: Dagger CLI: Global Command Options
DESCRIPTION: Common command-line options inherited by all Dagger subcommands. These options control debug logging, interactive mode behavior, progress output format, and verbosity levels, and allow opening trace URLs in a web browser.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/reference/cli.mdx#_snippet_8

LANGUAGE: APIDOC
CODE:
```
  -d, --debug                        Show debug logs and full verbosity
  -i, --interactive                  Spawn a terminal on container exec failure
      --interactive-command string   Change the default command for interactive mode (default "/bin/sh")
  -E, --no-exit                      Leave the TUI running after completion
      --progress string              Progress output format (auto, plain, tty) (default "auto")
  -q, --quiet count                  Reduce verbosity (show progress, but clean up at the end)
  -s, --silent                       Do not show progress at all
  -v, --verbose count                Increase verbosity (use -vv or -vvv for more)
  -w, --web                          Open trace URL in a web browser
```

----------------------------------------

TITLE: Run Dagger pipeline using Dagger Shell
DESCRIPTION: This command uses Dagger Shell to launch the `publish` Dagger Function, which tests, builds, and publishes the application as a container image to a registry like ttl.sh.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/quickstart/ci/index.mdx#_snippet_4

LANGUAGE: shell
CODE:
```
publish
```

----------------------------------------

TITLE: Execute Go Dagger Build Workflow
DESCRIPTION: Run the Go application using `dagger run`. This command executes the specified Go program within a Dagger session, displaying live progress as it builds the application for various OS/architecture combinations concurrently.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/clients-sdk.mdx#_snippet_12

LANGUAGE: Shell
CODE:
```
dagger run go run multibuild/main.go
```

----------------------------------------

TITLE: Container API: Set Entrypoint (PHP/APIDOC)
DESCRIPTION: Set an OCI-style entrypoint for the container. It will be included in the container's OCI configuration. Note that `withExec` ignores the entrypoint by default.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Container.html#_snippet_68

LANGUAGE: APIDOC
CODE:
```
Container::withEntrypoint(array $args, bool|null $keepDefaultArgs = false)
  Description: Set an OCI-style entrypoint. It will be included in the container's OCI configuration. Note, withExec ignores the entrypoint by default.
  Parameters:
    $args: array
    $keepDefaultArgs: bool|null (default: false)
  Returns: Container
```

----------------------------------------

TITLE: Create Module Source (Dagger API)
DESCRIPTION: Creates a new Dagger ModuleSource instance from a source reference string, with optional parameters for pinning, find-up behavior, existence checks, and kind requirements.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Client.html#_snippet_76

LANGUAGE: APIDOC
CODE:
```
Method: moduleSource(string $refString, string|null $refPin = '', bool|null $disableFindUp = false, bool|null $allowNotExists = false, ModuleSourceKind|null $requireKind = null)
Description: Create a new module source instance from a source ref string.
Parameters:
  $refString: string
  $refPin: string|null
  $disableFindUp: bool|null
  $allowNotExists: bool|null
  $requireKind: ModuleSourceKind|null
Returns: ModuleSource
```

----------------------------------------

TITLE: Execute Dagger PHP Program
DESCRIPTION: Command to run the PHP Dagger program using 'dagger run', which executes the command in a Dagger session and shows live progress.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/clients-sdk.mdx#_snippet_25

LANGUAGE: shell
CODE:
```
dagger run php test.php
```

----------------------------------------

TITLE: Container API: Set Environment Variable (PHP/APIDOC)
DESCRIPTION: Set a new environment variable in the container.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Container.html#_snippet_69

LANGUAGE: APIDOC
CODE:
```
Container::withEnvVariable(string $name, string $value, bool|null $expand = false)
  Description: Set a new environment variable in the container.
  Parameters:
    $name: string
    $value: string
    $expand: bool|null (default: false)
  Returns: Container
```

----------------------------------------

TITLE: withServiceBinding Method
DESCRIPTION: Establish a runtime dependency from a container to a network service.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Container.html#_snippet_11

LANGUAGE: APIDOC
CODE:
```
Method: withServiceBinding
Parameters:
  $alias: string
  $service: Service
Returns: Container
```

----------------------------------------

TITLE: Verify LLM Configuration
DESCRIPTION: Confirm that your Large Language Model (LLM) has been properly configured by displaying the active model and provider.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/quickstart/agent/inproject.mdx#_snippet_10

LANGUAGE: Shell
CODE:
```
llm | model
```

----------------------------------------

TITLE: Create New File in Container
DESCRIPTION: Shows how to create a new file with specified content at a given path inside a Dagger container.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/quickstart/basics/index.mdx#_snippet_7

LANGUAGE: shell
CODE:
```
container | from alpine | with-new-file /hi.txt "Hello from Dagger!"
```

----------------------------------------

TITLE: Dagger Function: Get Host Secret from Command Output
DESCRIPTION: Shows how to provide a secret to a Dagger Function by executing a command on the host and using its output as the secret, via the `cmd` provider. This allows dynamic secret retrieval, e.g., from a CLI tool.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/arguments.mdx#_snippet_20

LANGUAGE: shell
CODE:
```
dagger -c 'github-api cmd://"gh auth token"'
```

LANGUAGE: shell
CODE:
```
github-api cmd://"gh auth token"
```

LANGUAGE: shell
CODE:
```
dagger call github-api --token=cmd://"gh auth token"
```

----------------------------------------

TITLE: Dagger API: llm
DESCRIPTION: Initialize a Large Language Model (LLM)
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Client.html#_snippet_30

LANGUAGE: APIDOC
CODE:
```
LLM llm(string|null $model = null, int|null $maxAPICalls = null)
  Parameters:
    $model (string|null)
    $maxAPICalls (int|null)
  Returns:
    LLM
```

----------------------------------------

TITLE: Directory Method: terminal
DESCRIPTION: Opens an interactive terminal within a new container, mounting the current directory inside. This method allows customization of the container, command, and execution privileges.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/api/reference/index.html#_snippet_165

LANGUAGE: APIDOC
CODE:
```
Method: terminal - Directory!
  Arguments:
    container: ContainerID
      If set, override the default container used for the terminal.
    cmd: [String!]
      If set, override the container's default terminal command and invoke these command arguments instead.
    experimentalPrivilegedNesting: Boolean
      Provides Dagger access to the executed command.
    insecureRootCapabilities: Boolean
      Execute the command with all root capabilities. This is similar to running a command with "sudo" or executing "docker run" with the "--privileged" flag. Containerization does not provide any security guarantees when using this option. It should only be used when absolutely necessary and only with trusted commands.
```

----------------------------------------

TITLE: APIDOC: Env.withSecretInput
DESCRIPTION: Creates or updates a binding of type Secret in the environment. This method allows setting a Secret value as an input, making it accessible for secure operations within the Dagger environment.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Env.html#_snippet_33

LANGUAGE: APIDOC
CODE:
```
Method: withSecretInput
Description: Create or update a binding of type Secret in the environment
Parameters:
  - name: $name
    type: string
  - name: $value
    type: Secret
  - name: $description
    type: string
Returns: Env
```

----------------------------------------

TITLE: Query Host MariaDB Service via Dagger
DESCRIPTION: Provides Dagger shell commands to send a query to a MariaDB database service running on the host at port 3306, accessed through a Dagger Function, and retrieve the result.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_65

LANGUAGE: shell
CODE:
```
dagger -c 'user-list tcp://localhost:3306'
```

LANGUAGE: shell
CODE:
```
user-list tcp://localhost:3306
```

LANGUAGE: shell
CODE:
```
dagger call user-list --svc=tcp://localhost:3306
```

----------------------------------------

TITLE: CLI: Copy and Modify Private Git Repository (SSH) in Container
DESCRIPTION: Shows how to copy a private GitHub repository using SSH to '/src' in a Dagger container, add a file, and return the modified container via Dagger CLI commands. Requires SSH authentication setup on your Dagger host.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_10

LANGUAGE: shell
CODE:
```
dagger -c 'copy-and-modify-directory ssh://git@github.com/user/foo#main'
```

LANGUAGE: shell
CODE:
```
copy-and-modify-directory ssh://git@github.com/user/foo#main
```

LANGUAGE: shell
CODE:
```
dagger call copy-and-modify-directory --source=ssh://git@github.com/user/foo#main
```

----------------------------------------

TITLE: Install Local Dagger Module Dependency
DESCRIPTION: Demonstrates how to add a Dagger module located in a local path (relative or absolute) within the same Git repository as a dependency.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/module-dependencies.mdx#_snippet_5

LANGUAGE: shell
CODE:
```
dagger install ./path/to/module
```

----------------------------------------

TITLE: Implement Dagger Interfaces (Go, Python, TypeScript)
DESCRIPTION: This section demonstrates how to implement a Dagger interface, such as the `Fooer` interface, within a module named `Example`. Examples are provided for Go, Python, and TypeScript SDKs, showing the necessary code structure to fulfill the interface contract.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/interfaces.mdx#_snippet_1

LANGUAGE: go
CODE:
```
package main

import (
	"context"
	"dagger.io/dagger"
)

type Example struct{}

func (m *Example) Foo(ctx context.Context) (string, error) {
	return "Hello from Go!", nil
}
```

LANGUAGE: python
CODE:
```
import dagger
from typing import Protocol

@dagger.module
class Example:
    async foo(self) -> str:
        return "Hello from Python!"
```

LANGUAGE: typescript
CODE:
```
import { DaggerObject, object } from "@dagger.io/dagger";

interface Fooer extends DaggerObject {
  foo(): Promise<string>;
}

@object()
class Example implements Fooer {
  foo(): Promise<string> {
    return Promise.resolve("Hello from TypeScript!");
  }
}
```

----------------------------------------

TITLE: Fetch Git Branch Reference File Contents with Dagger GraphQL
DESCRIPTION: This GraphQL query uses Dagger to clone a Git repository, navigate to a specific branch (main), and then read the contents of a file within the '.git' directory, specifically the 'refs/heads/main' file which typically contains the commit hash of the branch head.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/docs-graphql/data/examples/queries/git/gql.md#_snippet_0

LANGUAGE: GraphQL
CODE:
```
query {
  git(url: "https://github.com/dagger/dagger", keepGitDir: true) {
    branch(name: "main") {
      tree {
        file(path: ".git/refs/heads/main") {
          contents
        }
      }
    }
  }
}
```

----------------------------------------

TITLE: Dagger Function: Return ZIP Archive from Directory
DESCRIPTION: This Dagger Function accepts a `Directory` argument and returns a ZIP archive (`File` type). It demonstrates producing just-in-time files, useful for building binaries or combining multiple inputs into a single output.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/return-values.mdx#_snippet_8

LANGUAGE: go
CODE:
```
file=./snippets/functions/return-values-file/go/main.go
```

LANGUAGE: python
CODE:
```
file=./snippets/functions/return-values-file/python/main.py
```

LANGUAGE: typescript
CODE:
```
file=./snippets/functions/return-values-file/typescript/index.ts
```

LANGUAGE: php
CODE:
```
file=./snippets/functions/return-values-file/php/src/MyModule.php
```

LANGUAGE: java
CODE:
```
file=./snippets/functions/return-values-file/java/src/main/java/io/dagger/modules/mymodule/MyModule.java
```

----------------------------------------

TITLE: APIDOC: stdout
DESCRIPTION: The buffered standard output stream of the last executed command
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Container.html#_snippet_1

LANGUAGE: APIDOC
CODE:
```
Method: stdout
  Signature: stdout()
  Returns: ContainerId
```

----------------------------------------

TITLE: Container withNewFile Method
DESCRIPTION: Return a new container snapshot, with a file added to its filesystem with text content.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/api/reference/index.html#_snippet_125

LANGUAGE: APIDOC
CODE:
```
Container.withNewFile(
  path: String!,
  contents: String!,
  permissions: Int,
  owner: String,
  expand: Boolean
): Container!
  path: Path of the new file. May be relative or absolute. Example: "README.md" or "/etc/profile".
  contents: Contents of the new file. Example: "Hello world!".
  permissions: Permissions of the new file. Example: 0600.
  owner: A user:group to set for the file. The user and group can either be an ID (1000:1000) or a name (foo:bar). If the group is omitted, it defaults to the same as the user.
  expand: Replace "${VAR}" or "$VAR" in the value of path according to the current environment variables defined in the container (e.g. "/$VAR/foo.txt").
```

----------------------------------------

TITLE: Container API: Add File (PHP/APIDOC)
DESCRIPTION: Return a container snapshot with a file added.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Container.html#_snippet_72

LANGUAGE: APIDOC
CODE:
```
Container::withFile(string $path, File $source, int|null $permissions = null, string|null $owner = '', bool|null $expand = false)
  Description: Return a container snapshot with a file added
  Parameters:
    $path: string
    $source: File
    $permissions: int|null (default: null)
    $owner: string|null (default: '')
    $expand: bool|null (default: false)
  Returns: Container
```

----------------------------------------

TITLE: Copy Public GitHub Repository and List Contents with Dagger
DESCRIPTION: This example demonstrates copying a public GitHub repository to `/src` and then piping the output to list the contents of that directory. This is useful for verifying that the repository content was correctly copied and for inspecting its structure within the container.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_7

LANGUAGE: shell
CODE:
```
dagger -c 'copy-directory https://github.com/dagger/dagger#main | directory /src | entries'
```

LANGUAGE: shell
CODE:
```
copy-directory https://github.com/dagger/dagger#main | directory /src | entries
```

LANGUAGE: shell
CODE:
```
dagger call \
  copy-directory --source=https://github.com/dagger/dagger#main \
  directory --path=/src \
  entries
```

----------------------------------------

TITLE: Dagger Container API: rootfs
DESCRIPTION: Returns a snapshot of the container's root filesystem. This snapshot can be modified and written back using `withRootfs`.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/api/reference/index.html#_snippet_100

LANGUAGE: APIDOC
CODE:
```
rootfs: Directory!
  description: Return a snapshot of the container's root filesystem.
  usage: The snapshot can be modified then written back using withRootfs. Use that method for filesystem modifications.
```

----------------------------------------

TITLE: API: Dagger Container withWorkdir Method
DESCRIPTION: Documents the `withWorkdir` method of the Dagger Container object. This method changes the container's working directory, similar to `WORKDIR` in a Dockerfile.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Container.html#_snippet_88

LANGUAGE: APIDOC
CODE:
```
Container:
  withWorkdir(path: string, expand: bool|null = false)
    path: string
    expand: bool|null
    Returns: Container
```

----------------------------------------

TITLE: Obtain Dagger Command Report Contents
DESCRIPTION: Shows how to extract the report generated by a Dagger command, even after a failure, using different Dagger CLI and shell execution methods.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_92

LANGUAGE: shell
CODE:
```
dagger -c 'test | report | contents'
```

LANGUAGE: shell
CODE:
```
test | report | contents
```

LANGUAGE: shell
CODE:
```
dagger call test report contents
```

----------------------------------------

TITLE: Copy Host Directory to Container with Exclusions using Dagger
DESCRIPTION: Demonstrates how to copy a specified host directory into the container's /src path, applying exclusions to only include Markdown files. The modified container is then returned.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_34

LANGUAGE: shell
CODE:
```
dagger -c 'copy-directory-with-exclusions ../docs'
```

LANGUAGE: shell
CODE:
```
copy-directory-with-exclusions ../docs
```

LANGUAGE: shell
CODE:
```
dagger call copy-directory-with-exclusions --source=../docs
```

----------------------------------------

TITLE: Pass Remote Git Repository (SSH) as Directory Argument
DESCRIPTION: Examples demonstrating how to use Dagger to access and process a remote Git repository over SSH by passing it as a Directory argument to a container. This method requires proper SSH authentication configuration on the Dagger host for successful execution.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/arguments.mdx#_snippet_12

LANGUAGE: shell
CODE:
```
dagger <<EOF
container |
  from alpine:latest |
  with-directory /src ssh://git@github.com/dagger/dagger |
  with-exec ls /src |
  stdout
EOF
```

LANGUAGE: shell
CODE:
```
container |
  from alpine:latest |
  with-directory /src ssh://git@github.com/dagger/dagger |
  with-exec ls /src |
  stdout
```

LANGUAGE: shell
CODE:
```
dagger core \
  container \
  from --address=alpine:latest \
  with-directory --path=/src --directory=ssh://git@github.com/dagger/dagger \
  with-exec --args="ls","/src" \
  stdout
```

----------------------------------------

TITLE: APIDOC: Env.withServiceInput
DESCRIPTION: Creates or updates a binding of type Service in the environment. This method allows setting a Service value as an input, enabling interaction with external services within the Dagger environment.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Env.html#_snippet_35

LANGUAGE: APIDOC
CODE:
```
Method: withServiceInput
Description: Create or update a binding of type Service in the environment
Parameters:
  - name: $name
    type: string
  - name: $value
    type: Service
  - name: $description
    type: string
Returns: Env
```

----------------------------------------

TITLE: Dagger Env: Create or update Service input
DESCRIPTION: Creates or updates a binding of type Service in the Dagger environment. This method allows you to define a Service as an input to your environment.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Env.html#_snippet_7

LANGUAGE: APIDOC
CODE:
```
Env::withServiceInput(name: string, value: Service, description: string): Env
  name: The name of the input binding.
  value: The Service object to bind.
  description: A description of the input.
```

----------------------------------------

TITLE: Env.withServiceInput API Method
DESCRIPTION: Creates or updates a binding of type Service in the environment.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/api/reference/index.html#_snippet_209

LANGUAGE: APIDOC
CODE:
```
Env.withServiceInput(name: String!, value: ServiceID!, description: String!) -> Env!
  name: The name of the binding
  value: The Service value to assign to the binding
  description: The purpose of the input
```

----------------------------------------

TITLE: OpenAI LLM Provider Configuration
DESCRIPTION: Details the environment variables for configuring Dagger to use OpenAI LLMs, including the required API key, optional model, base URL, and Azure version.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/configuration/llm.mdx#_snippet_2

LANGUAGE: APIDOC
CODE:
```
OPENAI_API_KEY: required
OPENAI_MODEL: optional, defaults to "gpt-4o"
OPENAI_BASE_URL: for alternative OpenAI-compatible endpoints like Azure or local models
OPENAI_AZURE_VERSION: for use with Azure's API to OpenAI
```

----------------------------------------

TITLE: Copy Public GitHub Repository to Container with Dagger
DESCRIPTION: This example demonstrates copying a public GitHub repository (e.g., `dagger/dagger`) into a Dagger container at `/src`. Copying creates an independent copy of the repository's contents inside the container, which is useful for ensuring immutability or when further modifications are needed within the container without affecting the source.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_5

LANGUAGE: shell
CODE:
```
dagger -c 'copy-directory https://github.com/dagger/dagger#main'
```

LANGUAGE: shell
CODE:
```
copy-directory https://github.com/dagger/dagger#main
```

LANGUAGE: shell
CODE:
```
dagger call copy-directory --source=https://github.com/dagger/dagger#main
```

----------------------------------------

TITLE: Dagger Container: `withFiles` Method
DESCRIPTION: Retrieves this container plus the contents of multiple given files copied to a specified path. This method allows defining the destination path, source files, permissions, owner, and whether environment variables in the path should be expanded.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/api/reference/index.html#_snippet_118

LANGUAGE: APIDOC
CODE:
```
withFiles(
  path: String!,
  sources: [FileID!]!,
  permissions: Int,
  owner: String,
  expand: Boolean
): Container!
  path: String! - Location where copied files should be placed (e.g., "/src").
  sources: [FileID!]! - Identifiers of the files to copy.
  permissions: Int - Permission given to the copied files (e.g., 0600).
  owner: String - A user:group to set for the files. The user and group can either be an ID (1000:1000) or a name (foo:bar). If the group is omitted, it defaults to the same as the user.
  expand: Boolean - Replace "${VAR}" or "$VAR" in the value of path according to the current environment variables defined in the container (e.g. "/$VAR/foo.txt").
```

----------------------------------------

TITLE: Set up Dagger PHP SDK development environment
DESCRIPTION: These commands outline the steps to launch a basic development environment using docker-compose, spawn a shell inside the CLI container, install PHP dependencies with Composer, and run PHPUnit tests.
SOURCE: https://github.com/dagger/dagger/blob/main/sdk/php/README.md#_snippet_1

LANGUAGE: bash
CODE:
```
docker compose up -d cli
```

LANGUAGE: bash
CODE:
```
docker compose exec cli bash
```

LANGUAGE: bash
CODE:
```
composer install
```

LANGUAGE: bash
CODE:
```
phpunit
```

----------------------------------------

TITLE: Mount Remote GitHub File and Display Contents in Dagger
DESCRIPTION: Shows how to mount a file from a public GitHub repository into a Dagger container and then immediately display its contents. This example combines file mounting with content retrieval.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_19

LANGUAGE: shell
CODE:
```
dagger <<EOF\nmount-file https://github.com/dagger/dagger.git#main:README.md |\n  file /src/README.md |\n  contents\nEOF
```

LANGUAGE: shell
CODE:
```
mount-file https://github.com/dagger/dagger.git#main:README.md | file /src/README.md | contents
```

LANGUAGE: shell
CODE:
```
dagger call \\
  mount-file --f=https://github.com/dagger/dagger.git#main:README.md \\
  file --path=/src/README.md \\
  contents
```

----------------------------------------

TITLE: Dagger Function: Return Alpine Container with Packages
DESCRIPTION: This Dagger Function returns a base `alpine` container image with specified packages (`Container` type). It illustrates how Dagger Functions can produce just-in-time containers, acting as immutable build stages for further processing.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/return-values.mdx#_snippet_11

LANGUAGE: go
CODE:
```
file=./snippets/functions/return-values-container/go/main.go
```

LANGUAGE: python
CODE:
```
file=./snippets/functions/return-values-container/python/main.py
```

LANGUAGE: typescript
CODE:
```
file=./snippets/functions/return-values-container/typescript/index.ts
```

LANGUAGE: php
CODE:
```
file=./snippets/functions/return-values-container/php/src/MyModule.php
```

LANGUAGE: java
CODE:
```
file=./snippets/functions/return-values-container/java/src/main/java/io/dagger/modules/mymodule/MyModule.java
```

----------------------------------------

TITLE: Clone Dagger GitHub Repository over SSH with Socket Forwarding
DESCRIPTION: Illustrates cloning a Git repository over SSH, explicitly forwarding the host SSH_AUTH_SOCK to the Dagger Function, and then opening an interactive terminal to inspect the container's filesystem.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_14

LANGUAGE: System shell
CODE:
```
dagger <<EOF
clone-with-ssh git@github.com:dagger/dagger.git 196f232a4d6b2d1d3db5f5e040cf20b6a76a76c5 $SSH_AUTH_SOCK |
  terminal
EOF
```

LANGUAGE: Dagger Shell
CODE:
```
clone-with-ssh git@github.com:dagger/dagger.git 196f232a4d6b2d1d3db5f5e040cf20b6a76a76c5 $SSH_AUTH_SOCK | terminal
```

LANGUAGE: Dagger CLI
CODE:
```
dagger call \
  clone-with-ssh --repository=git@github.com:dagger/dagger.git --ref=196f232a4d6b2d1d3db5f5e040cf20b6a76a76c5 --sock=$SSH_AUTH_SOCK \
  terminal
```

----------------------------------------

TITLE: Include Only Build Output Directory in Dagger Operations
DESCRIPTION: Illustrates how to use the 'include' option to specify that only the 'build' directory should be considered for Dagger operations. This is effective for isolating and working with specific output artifacts.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/fs-filters.mdx#_snippet_7

LANGUAGE: typescript
CODE:
```
const dirOpts = { include: ["build"] }
```

LANGUAGE: php
CODE:
```
$dirOpts = ['include' => ['build']];
```

LANGUAGE: java
CODE:
```
var dirOpts = new Container.WithDirectoryArguments()
    .withInclude(List.of("build"));
```

----------------------------------------

TITLE: Dagger Shell: Basic Curl Example
DESCRIPTION: Demonstrates a simple Dagger Shell command to create a container, install curl, fetch a URL, and print its output to stdout. This showcases basic container operations and external resource fetching.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/features/shell.mdx#_snippet_0

LANGUAGE: shell
CODE:
```
container | from alpine | with-exec apk add curl | with-exec -- curl -L https://dagger.io | stdout
```

----------------------------------------

TITLE: GraphQL: Query Host Environment for Files and Variables
DESCRIPTION: Example GraphQL query to interact with the host environment. It demonstrates reading a file, accessing environment variables (HOME, PWD), and writing a new file to the current directory.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/api/reference/index.html#_snippet_21

LANGUAGE: GraphQL
CODE:
```
query {
  host {
    read: directory(path: ".") {
      file(path: ".markdownlint.yaml") {
        contents
      }
    }
    home: envVariable(name: "HOME") {
      value
    }
    pwd: envVariable(name: "PWD") {
      value
    }
    write: directory(path: ".") {
      withNewFile(path: "greeting", contents: "Hello Dagger!") {
        export(path: ".")
      }
    }
  }
}
```

----------------------------------------

TITLE: withRegistryAuth Method
DESCRIPTION: Attach credentials for future publishing to a registry. Use in combination with publish
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Container.html#_snippet_8

LANGUAGE: APIDOC
CODE:
```
Method: withRegistryAuth
Parameters:
  $address: string
  $username: string
  $secret: Secret
Returns: Container
```

----------------------------------------

TITLE: Perform Matrix Build with Dagger Functions
DESCRIPTION: This Dagger Function demonstrates how to perform a matrix build, allowing for the creation of binaries or images targeting multiple operating systems and architectures simultaneously.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_39

LANGUAGE: Go
CODE:
```
file=./snippets/builds/matrix-build/go/main.go
```

LANGUAGE: Python
CODE:
```
file=./snippets/builds/matrix-build/python/main.py
```

LANGUAGE: TypeScript
CODE:
```
file=./snippets/builds/matrix-build/typescript/index.ts
```

LANGUAGE: PHP
CODE:
```
file=./snippets/builds/matrix-build/php/src/MyModule.php
```

----------------------------------------

TITLE: Dagger LLM: Append Prompt
DESCRIPTION: Appends a prompt string to the LLM's context.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/LLM.html#_snippet_7

LANGUAGE: APIDOC
CODE:
```
withPrompt(prompt: string): LLM
  Description: append a prompt to the llm context
  Parameters:
    prompt: string
  Return Value: LLM
```

----------------------------------------

TITLE: Calling Dagger Function with Module Dependency
DESCRIPTION: Examples of invoking a Dagger Function that utilizes a module dependency and chains Dagger API methods, demonstrating different command-line execution methods.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/module-dependencies.mdx#_snippet_4

LANGUAGE: shell
CODE:
```
dagger -c 'example https://github.com/golang/example#master:/hello .'
```

LANGUAGE: shell
CODE:
```
example https://github.com/golang/example#master:/hello .
```

LANGUAGE: shell
CODE:
```
dagger call example --build-src=https://github.com/golang/example#master:/hello --build-args=.
```

----------------------------------------

TITLE: Configure TypeScript Module Resolution to NodeNext
DESCRIPTION: Modifies the `tsconfig.json` file to set the 'module' compiler option to 'NodeNext'. This ensures that TypeScript correctly resolves modules in a Node.js environment, aligning with the Dagger SDK's requirements.
SOURCE: https://github.com/dagger/dagger/blob/main/sdk/typescript/README.md#_snippet_3

LANGUAGE: JSON
CODE:
```
"module": "NodeNext"
```

----------------------------------------

TITLE: Check for linting violations with Dagger
DESCRIPTION: Run this command to check the codebase for linting violations using the Dagger development module. This helps maintain code quality and adherence to style guidelines.
SOURCE: https://github.com/dagger/dagger/blob/main/sdk/python/README.md#_snippet_7

LANGUAGE: shell
CODE:
```
dagger call -m dev lint
```

----------------------------------------

TITLE: Dagger Module Decorator: function
DESCRIPTION: Marks a method within a Dagger object type as a callable function. This allows the method to be invoked as part of a Dagger pipeline.
SOURCE: https://github.com/dagger/dagger/blob/main/sdk/python/docs/module.rst#_snippet_2

LANGUAGE: APIDOC
CODE:
```
@function
```

----------------------------------------

TITLE: List Directory Contents with Dagger Functions (Directory.entries())
DESCRIPTION: This example shows how to list the entries of a directory returned by a Dagger Function by chaining a call to the `Directory.entries()` method. It uses a Go module to build an example application and then inspects its output directory.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/chaining.mdx#_snippet_12

LANGUAGE: System shell
CODE:
```
dagger <<EOF
github.com/kpenfound/dagger-modules/golang@v0.2.1 |
  build . --source=https://github.com/golang/example#master:/hello |
  directory . |
  entries
EOF
```

LANGUAGE: Dagger Shell
CODE:
```
github.com/kpenfound/dagger-modules/golang@v0.2.1 |
  build . --source=https://github.com/golang/example#master:/hello |
  directory . |
  entries
```

LANGUAGE: Dagger CLI
CODE:
```
dagger -m github.com/kpenfound/dagger-modules/golang@v0.2.1 call \
  build --source=https://github.com/golang/example#master:/hello --args=. \
  directory --path=. \
  entries
```

----------------------------------------

TITLE: Execute Dagger Function with Graceful Error Handling
DESCRIPTION: Demonstrates executing a Dagger Function that creates a container and runs a command. If the command fails, the error is captured, and the Dagger Function terminates gracefully with a custom message. This example shows how to invoke the 'test' function.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_90

LANGUAGE: shell
CODE:
```
dagger -c test
```

LANGUAGE: shell
CODE:
```
test
```

LANGUAGE: shell
CODE:
```
dagger call test
```

----------------------------------------

TITLE: Dagger Container: `withFile` Method
DESCRIPTION: Returns a container snapshot with a specified file added. This method allows defining the path, source file, permissions, owner, and whether environment variables in the path should be expanded.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/api/reference/index.html#_snippet_117

LANGUAGE: APIDOC
CODE:
```
withFile(
  path: String!,
  source: FileID!,
  permissions: Int,
  owner: String,
  expand: Boolean
): Container!
  path: String! - Path of the new file. Example: "/path/to/new-file.txt"
  source: FileID! - File to add
  permissions: Int - Permissions of the new file. Example: 0600
  owner: String - A user:group to set for the file. The user and group can either be an ID (1000:1000) or a name (foo:bar). If the group is omitted, it defaults to the same as the user.
  expand: Boolean - Replace "${VAR}" or "$VAR" in the value of path according to the current environment variables defined in the container (e.g. "/$VAR/foo.txt").
```

----------------------------------------

TITLE: Git: Amend Last Commit
DESCRIPTION: Command to add changes to the previous commit instead of creating a new one, preserving commit history cleanliness.
SOURCE: https://github.com/dagger/dagger/blob/main/CONTRIBUTING.md#_snippet_7

LANGUAGE: git
CODE:
```
git commit --amend -s
```

----------------------------------------

TITLE: Call Dagger Function to Bring Up Interdependent Services
DESCRIPTION: This command invokes a Dagger Function designed to set up and bring up interdependent services, exposing them on port 8080. Examples are provided for System shell, Dagger Shell, and Dagger CLI.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/services.mdx#_snippet_9

LANGUAGE: shell
CODE:
```
dagger -c 'services | up --ports 8080:80'
```

LANGUAGE: shell
CODE:
```
services | up --ports 8080:80
```

LANGUAGE: shell
CODE:
```
dagger call services up --ports 8080:80
```

----------------------------------------

TITLE: GraphQL Query for Dagger Host File and Environment Operations
DESCRIPTION: This GraphQL query performs several operations on the host machine using Dagger. It reads the contents of the '.markdownlint.yaml' file from the current directory, retrieves the values of the 'HOME' and 'PWD' environment variables, and creates a new file named 'greeting' with 'Hello Dagger!' content, finally exporting the current directory.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/docs-graphql/data/examples/queries/host/gql.md#_snippet_0

LANGUAGE: GraphQL
CODE:
```
query {
  host {
    read: directory(path: ".") {
      file(path: ".markdownlint.yaml") {
        contents
      }
    }
    home: envVariable(name: "HOME") {
      value
    }
    pwd: envVariable(name: "PWD") {
      value
    }
    write: directory(path: ".") {
      withNewFile(path: "greeting", contents: "Hello Dagger!") {
        export(path: ".")
      }
    }
  }
}
```

----------------------------------------

TITLE: Export Directory or File from Dagger Function to Host (SDK)
DESCRIPTION: This Dagger Function example illustrates how to return a just-in-time directory or file, which can then be explicitly exported to the host filesystem using `dagger call ... export ...`.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_76

LANGUAGE: go
CODE:
```
file=./snippets/export-file-dir/go/main.go
```

LANGUAGE: python
CODE:
```
file=./snippets/export-file-dir/python/main.py
```

LANGUAGE: typescript
CODE:
```
file=./snippets/export-file-dir/typescript/index.ts
```

----------------------------------------

TITLE: Dagger Shell: Composing Multiple Modules
DESCRIPTION: Demonstrates how to load and compose multiple Dagger modules within a single session. This example combines a `wolfi` module for container creation with a `docs` module for site generation, illustrating complex pipeline construction.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/features/shell.mdx#_snippet_9

LANGUAGE: shell
CODE:
```
dagger <<.
github.com/dagger/dagger/modules/wolfi |
 container --packages=nginx |
 with-directory /var/www $( 
  github.com/dagger/dagger/docs | site
 )
.
```

----------------------------------------

TITLE: Dagger\CacheVolume Class API Reference
DESCRIPTION: Comprehensive API documentation for the Dagger\CacheVolume class, which represents a directory whose contents persist across runs. It extends AbstractObject and implements IdAble, providing methods for object construction, querying, and unique identification.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/CacheVolume.html#_snippet_0

LANGUAGE: APIDOC
CODE:
```
class Dagger\CacheVolume extends Dagger\Client\AbstractObject implements Dagger\Client\IdAble
  Description: A directory whose contents persist across runs.

  Properties:
    $lastQuery: Inherited from Dagger\Client\AbstractObject

  Methods:
    __construct(client: Dagger\Client\AbstractClient, queryBuilderChain: QueryBuilderChain)
      Description: No description (inherited from AbstractObject)
      Parameters:
        $client: Dagger\Client\AbstractClient
        $queryBuilderChain: QueryBuilderChain

    queryLeaf(leafQueryBuilder: QueryBuilder, leafKey: string)
      Description: No description (inherited from AbstractObject)
      Parameters:
        $leafQueryBuilder: QueryBuilder
        $leafKey: string
      Returns: null|array|string|int|float|bool

    id()
      Description: A unique identifier for this CacheVolume.
      Returns: Dagger\Client\AbstractId
```

----------------------------------------

TITLE: Dagger: Use Secret from 1Password
DESCRIPTION: Explains how to retrieve a secret from 1Password for use with Dagger functions. This method requires the OP_SERVICE_ACCOUNT_TOKEN environment variable to be set for authentication with 1Password service accounts. Secrets are referenced using op://.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_55

LANGUAGE: shell
CODE:
```
dagger -c 'github-api op://infra/github/credential'
```

LANGUAGE: shell
CODE:
```
github-api op://infra/github/credential
```

LANGUAGE: shell
CODE:
```
dagger call github-api --token=op://infra/github/credential
```

----------------------------------------

TITLE: Accessing Secrets from 1Password with Dagger
DESCRIPTION: Shows how to call a Dagger function and pass a secret sourced from 1Password using the 'op' provider. This requires the Dagger CLI to be authenticated with 1Password.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/features/security.mdx#_snippet_1

LANGUAGE: Shell
CODE:
```
dagger call github-api --token=op://infra/github/credential
```

----------------------------------------

TITLE: Display `/etc/os-release` content in a Dagger container
DESCRIPTION: This example illustrates chaining `Container.withExec()` to a Dagger container from the Wolfi module to display the contents of the `/etc/os-release` file. It highlights how to retrieve specific file information using Dagger's command execution.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/chaining.mdx#_snippet_1

LANGUAGE: shell
CODE:
```
dagger <<EOF
github.com/dagger/dagger/modules/wolfi@v0.16.2 |
  container |
  with-exec cat /etc/os-release |
  stdout
EOF
```

LANGUAGE: shell
CODE:
```
github.com/dagger/dagger/modules/wolfi@v0.16.2 |
  container |
  with-exec cat /etc/os-release |
  stdout
```

LANGUAGE: shell
CODE:
```
dagger -m github.com/dagger/dagger/modules/wolfi@v0.16.2 call \
  container \
  with-exec --args="cat","/etc/os-release" \
  stdout
```

----------------------------------------

TITLE: Dagger/Client
DESCRIPTION: Represents the root of the Directed Acyclic Graph (DAG) in Dagger. The Client object is the primary entry point for interacting with the Dagger engine and its functionalities.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/classes.html#_snippet_22

LANGUAGE: APIDOC
CODE:
```
Client: The root of the DAG.
```

----------------------------------------

TITLE: Directory Method: withoutDirectory
DESCRIPTION: Returns a new directory snapshot with a specified subdirectory removed from it.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/api/reference/index.html#_snippet_173

LANGUAGE: APIDOC
CODE:
```
Method: withoutDirectory - Directory!
  Arguments:
    path: String!
      Path of the subdirectory to remove. Example: ".github/workflows"
```

----------------------------------------

TITLE: Dagger Container: Remove File
DESCRIPTION: Retrieves this container with the file at the given path removed.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Container.html#_snippet_95

LANGUAGE: APIDOC
CODE:
```
Container withoutFile(string $path, bool|null $expand = false)
  Description: Retrieves this container with the file at the given path removed.
  Parameters:
    $path: string
    $expand: bool|null (default: false)
  Returns: Container
```

----------------------------------------

TITLE: Call Dagger Function with Default Argument
DESCRIPTION: Demonstrates various ways to call a Dagger Function from different shell environments (System, Dagger Shell, Dagger CLI), omitting an argument that has a default value. This will trigger the use of the default value defined in the function.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/arguments.mdx#_snippet_33

LANGUAGE: Shell
CODE:
```
dagger -c hello
```

LANGUAGE: Shell
CODE:
```
hello
```

LANGUAGE: Shell
CODE:
```
dagger call hello
```

----------------------------------------

TITLE: Verify HTTPS Git Credentials
DESCRIPTION: This command verifies if your Git credentials are properly configured for HTTPS by attempting to clone a private repository. Replace `USER` and `PRIVATE_REPOSITORY` with your actual GitHub username and a private repository name.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/remote-repositories.mdx#_snippet_4

LANGUAGE: shell
CODE:
```
git clone https://github.com/USER/PRIVATE_REPOSITORY.git
```

----------------------------------------

TITLE: Run Application with Dagger-Modified Source
DESCRIPTION: Build and run the application as a service, exposing it on port 8080, using the updated source code provided by the Dagger agent's output.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/quickstart/agent/inproject.mdx#_snippet_14

LANGUAGE: Shell
CODE:
```
build --source $completed | as-service | up --ports 8080:80
```

----------------------------------------

TITLE: GraphQL Query: Mount directory to container with `withMountedDirectory`
DESCRIPTION: Illustrates another use of the `withX` pattern. This query shows how to mount an application directory into an empty container, returning the modified container object.
SOURCE: https://github.com/dagger/dagger/blob/main/core/schema/README.md#_snippet_1

LANGUAGE: graphql
CODE:
```
"An empty container with an app directory mounted into it"
query appContainer($app: DirectoryID!) {
  container {
    withMountedDirectory(source: $app, path: "/app") {
      id
    }
  }
}
```

----------------------------------------

TITLE: Execute Dagger Multi-Architecture Build (Cross-Compilation) from Shell
DESCRIPTION: This example demonstrates how to execute a Dagger multi-architecture image build using cross-compilation from different shell environments. It shows commands for System shell, Dagger Shell, and Dagger CLI.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_45

LANGUAGE: System shell
CODE:
```
dagger -c 'build https://github.com/golang/example#master:hello'
```

LANGUAGE: Dagger Shell
CODE:
```
build https://github.com/golang/example#master:hello
```

LANGUAGE: Dagger CLI
CODE:
```
dagger call build --src="https://github.com/golang/example#master:hello"
```

----------------------------------------

TITLE: Call Dagger Function to Test Local Integration
DESCRIPTION: This shell command executes a Dagger Function from a specified Daggerverse module. It serves as a quick way to test your local Dagger Cloud integration, with a Dagger Cloud URL printed to the terminal for viewing run details.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/configuration/cloud.mdx#_snippet_6

LANGUAGE: Shell
CODE:
```
dagger -m github.com/shykes/daggerverse/hello@v0.3.0 call hello
```

----------------------------------------

TITLE: Define Dagger Function in PHP (containerEcho)
DESCRIPTION: An example PHP code snippet demonstrating how to define a `DaggerFunction` within a `DaggerObject`. It shows the use of `#[DaggerObject]`, `#[DaggerFunction]`, and `#[Doc]` attributes, along with how to get the currently connected Dagger Client instance using `dag()` to interact with containers.
SOURCE: https://github.com/dagger/dagger/blob/main/sdk/php/runtime/template/README.md#_snippet_3

LANGUAGE: php
CODE:
```
<?php

// ...

use function Dagger\dag;

#[DaggerObject]
class Example
{
     #[DaggerFunction]
     #[Doc('Echo the value to standard output')]
     public function containerEcho(string $stringArg): Container
     {
         return dag()
             ->container()
             ->from('alpine:latest')
             ->withExec(['echo', $value]);
     }

     // ...
}
```

----------------------------------------

TITLE: Call Dagger Function for MariaDB Test
DESCRIPTION: Examples of how to invoke the Dagger Function for testing against the MariaDB service using different Dagger shell modes.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/services.mdx#_snippet_12

LANGUAGE: shell
CODE:
```
dagger -c test
```

LANGUAGE: shell
CODE:
```
test
```

LANGUAGE: shell
CODE:
```
dagger call test
```

----------------------------------------

TITLE: Dagger Container: Remove Environment Variable
DESCRIPTION: Retrieves this container minus the given environment variable.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Container.html#_snippet_93

LANGUAGE: APIDOC
CODE:
```
Container withoutEnvVariable(string $name)
  Description: Retrieves this container minus the given environment variable.
  Parameters:
    $name: string
  Returns: Container
```

----------------------------------------

TITLE: Verify Dagger Engine and CLI Installation
DESCRIPTION: This snippet provides commands to install the newly released Dagger CLI, symlink it for easy access, and then verify its version and the core engine version. This ensures that the published CLI and engine are correctly installed and accessible.
SOURCE: https://github.com/dagger/dagger/blob/main/RELEASING.md#_snippet_13

LANGUAGE: console
CODE:
```
# install the cli to dagger-<version>, and symlink dagger to it
export BIN_DIR=$HOME/.local/bin
curl -fsSL https://dl.dagger.io/dagger/install.sh | DAGGER_VERSION=$ENGINE_VERSION sh
mv $BIN_DIR/dagger{,-$ENGINE_VERSION}
ln -s $BIN_DIR/dagger{-$ENGINE_VERSION,}

dagger version
dagger core version
```

----------------------------------------

TITLE: APIDOC: Env.withServiceOutput
DESCRIPTION: Declares a desired Service output to be assigned in the environment. This method is used to specify an output of type Service that will be made available for external consumption or further service orchestration.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Env.html#_snippet_36

LANGUAGE: APIDOC
CODE:
```
Method: withServiceOutput
Description: Declare a desired Service output to be assigned in the environment
Parameters:
  - name: $name
    type: string
  - name: $description
    type: string
Returns: Env
```

----------------------------------------

TITLE: Initialise Dagger PHP Module
DESCRIPTION: Command to initialize a new Dagger PHP module, creating a `dagger.json` configuration file. The `path-to-module` argument can be omitted to initialize the module in the current directory.
SOURCE: https://github.com/dagger/dagger/blob/main/sdk/php/runtime/template/README.md#_snippet_0

LANGUAGE: text
CODE:
```
dagger init --sdk="php" <path-to-module>
```

----------------------------------------

TITLE: Dagger CLI: Install Remote Module Dependency Example
DESCRIPTION: An example of using `dagger install` to add a remote Dagger module as a dependency. This command facilitates integrating external modules into your current project.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/reference/cli.mdx#_snippet_19

LANGUAGE: bash
CODE:
```
dagger install github.com/shykes/daggerverse/hello@v0.3.0
```

----------------------------------------

TITLE: API: exitCode method (PHP)
DESCRIPTION: Returns the exit code of the last executed command in the container. An error is returned if no command has been executed.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Container.html#_snippet_42

LANGUAGE: APIDOC
CODE:
```
Method: int exitCode()
Description: The exit code of the last executed command
Returns an error if no command was executed
Return Value: int
```

----------------------------------------

TITLE: GraphQL Query: Remove directory with `withoutDirectory`
DESCRIPTION: Demonstrates the `withoutX` pattern, which returns the same object with specified content removed. This example shows how to remove the `node_modules` directory from a JavaScript project.
SOURCE: https://github.com/dagger/dagger/blob/main/core/schema/README.md#_snippet_2

LANGUAGE: graphql
CODE:
```
"Remove node_modules from a JS project"
query removeNodeModules($dir: DirectoryID!) {
  directory(id: $dir) {
    withoutDirectory(path: "node_modules") {
      id
    }
  }
}
```

----------------------------------------

TITLE: Define Dagger Functions with Optional Arguments Across SDKs
DESCRIPTION: This section illustrates how to define functions with optional arguments in various Dagger SDKs. An optional argument allows the Dagger CLI to omit it without error, with SDK-specific handling for null or default values. The code for these examples is referenced from external files.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/arguments.mdx#_snippet_28

LANGUAGE: go
CODE:
```
file=./snippets/functions/arguments-optional/go/main.go
```

LANGUAGE: python
CODE:
```
file=./snippets/functions/arguments-optional/python/main.py
```

LANGUAGE: typescript
CODE:
```
file=./snippets/functions/arguments-optional/typescript/index.ts
```

LANGUAGE: php
CODE:
```
file=./snippets/functions/arguments-optional/php/src/MyModule.php
```

LANGUAGE: java
CODE:
```
file=./snippets/functions/arguments-optional/java/src/main/java/io/dagger/modules/mymodule/MyModule.java
```

----------------------------------------

TITLE: Docker Model Runner Configuration for Dagger
DESCRIPTION: Environment variables required to configure Dagger to use a local Docker Model Runner, specifying the base URL, model, and disabling streaming.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/configuration/llm.mdx#_snippet_7

LANGUAGE: shell
CODE:
```
OPENAI_BASE_URL=http://model-runner.docker.internal/engines/v1/
OPENAI_MODEL=index.docker.io/ai/qwen2.5:7B-F16
OPENAI_DISABLE_STREAMING=true
```

----------------------------------------

TITLE: Define Dagger Function Returning Directory
DESCRIPTION: This snippet illustrates how to create a Dagger Function that returns a 'Directory' object. The example specifically shows a Go builder function that accepts a Git repository URL, builds a binary, and returns the directory containing the compiled output. This demonstrates handling complex return types and dynamic artifact generation.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/return-values.mdx#_snippet_5

LANGUAGE: go
CODE:
```
file=./snippets/functions/return-values-directory/go/main.go
```

LANGUAGE: python
CODE:
```
file=./snippets/functions/return-values-directory/python/main.py
```

LANGUAGE: typescript
CODE:
```
file=./snippets/functions/return-values-directory/typescript/index.ts
```

LANGUAGE: php
CODE:
```
file=./snippets/functions/return-values-directory/php/src/MyModule.php
```

LANGUAGE: java
CODE:
```
file=./snippets/functions/return-values-directory/java/src/main/java/io/dagger/modules/mymodule/MyModule.java
```

----------------------------------------

TITLE: Incorrect Dagger PHP List Return Value Specification
DESCRIPTION: This example illustrates incorrect ways to specify array subtypes for Dagger Function return values. It shows that simple type hints (`: array`) or PHPDoc annotations (`@return int[]`) are not sufficient for Dagger to correctly infer list return types.
SOURCE: https://github.com/dagger/dagger/blob/main/sdk/php/runtime/template/README.md#_snippet_12

LANGUAGE: php
CODE:
```
<?php

namespace DaggerModule;

use Dagger\Attribute\DaggerFunction;
use Dagger\Attribute\DaggerObject;
use Dagger\Attribute\Doc;
use Dagger\Attribute\ReturnsListOfType;

#[DaggerObject]
class Example
{
     #[DaggerFunction]
     #[Doc('The subtype of an array MUST be specified')]
     public function myInvalidList(): array
     {
         // do something...
     }

     /**
     * @return int[]
     */
     #[DaggerFunction]
     #[Doc('Annotations are not supported')]
     public function myStillInvalidList(): array
     {
         // do something...
     }

     // ...
}
```

----------------------------------------

TITLE: Define Custom Dagger Module Types (Organization, Account)
DESCRIPTION: Demonstrates how to define custom object types like `Organization` and `Account` within a Dagger module, accessible via a main function (e.g., `DaggerOrganization`). These types can contain collections of other custom types and are prefixed by the Dagger Engine to prevent naming conflicts.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/custom-types.mdx#_snippet_0

LANGUAGE: Go
CODE:
```
file=./snippets/custom-types/go/main.go
```

LANGUAGE: Python
CODE:
```
file=./snippets/custom-types/python/main.py
```

LANGUAGE: TypeScript
CODE:
```
file=./snippets/custom-types/typescript/index.ts
```

----------------------------------------

TITLE: Calling Dagger Function for Integer Sum
DESCRIPTION: Illustrates how to call a Dagger Function that calculates and returns the sum of two integers, using different Dagger CLI commands.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/return-values.mdx#_snippet_1

LANGUAGE: shell
CODE:
```
dagger -c 'add-integer 1 2'
```

LANGUAGE: shell
CODE:
```
add-integer 1 2
```

LANGUAGE: shell
CODE:
```
dagger call add-integer --a=1 --b=2
```

----------------------------------------

TITLE: Calling Dagger Function for OS Information
DESCRIPTION: Demonstrates how to invoke a Dagger Function that returns operating system details as a string, using various Dagger CLI commands.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/return-values.mdx#_snippet_0

LANGUAGE: shell
CODE:
```
dagger -c 'os-info ubuntu:latest'
```

LANGUAGE: shell
CODE:
```
os-info ubuntu:latest
```

LANGUAGE: shell
CODE:
```
dagger call os-info --ctr=ubuntu:latest
```

----------------------------------------

TITLE: Dagger Shell: Loading a Remote Module
DESCRIPTION: Demonstrates how to load a remote Dagger module from a Git repository at a specific version using the `-m` flag. This makes the module's functions available within the Dagger Shell session.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/features/shell.mdx#_snippet_6

LANGUAGE: shell
CODE:
```
dagger -m github.com/dagger/dagger/docs@v0.18.5
```

----------------------------------------

TITLE: Run Dagger Agent with Assignment
DESCRIPTION: Execute the `develop` Dagger Function, passing a specific assignment to the agent. The agent will then explore the project, make changes, and validate them using the `test` function.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/quickstart/agent/inproject.mdx#_snippet_11

LANGUAGE: Shell
CODE:
```
develop "make the main page blue"
```

----------------------------------------

TITLE: Assistant Calls Potato.peel Method
DESCRIPTION: Continuing the preparation, the assistant calls the 'Potato.peel' method on the previously rinsed potato ('Potato#2'). The user's response indicates the successful peeling by returning a new ID for the peeled potato.
SOURCE: https://github.com/dagger/dagger/blob/main/core/llm_docs.md#_snippet_9

LANGUAGE: json
CODE:
```
{"tool_name": "call_method", "parameters": {"method": "Potato.peel", "self": "Potato#2", "args": {}}}
```

LANGUAGE: json
CODE:
```
{"result": "Potato#3"}
```

----------------------------------------

TITLE: Dagger Architecture Flowchart
DESCRIPTION: Illustrates the three major parts of the Dagger architecture: Client Host, Session, and Runner, and their interactions, showing data flow and relationships between components like the GraphQL API Server, local directory synchronization, and container execution.
SOURCE: https://github.com/dagger/dagger/blob/main/core/docs/d7yxc-operator_manual.md#_snippet_0

LANGUAGE: Mermaid
CODE:
```
flowchart LR
    subgraph ClientHost[Client Host]
        client[Client tool] -- queries --> router

        subgraph cli[Session]
            router[GraphQL API Server]
            localdir[Local Directory Synchronization]
            unixsock[Local Socket Forwarding]
        end
    end

    subgraph Runner[Runner]
        RunnerAPI[Runner API Server]
        RunnerAPI --> containers[Exec Containers]
        RunnerAPI --> cache
        cache <--> containers
    end

    RunnerAPI <--> Sources[External Container Registries, Git Repos, etc.]

    router --> RunnerAPI
    localdir <--> RunnerAPI
    unixsock <--> RunnerAPI
```

----------------------------------------

TITLE: Clone Dagger GitHub Repository and Inspect Container via HTTP
DESCRIPTION: Shows how to clone the public dagger/dagger GitHub repository at a specific commit reference and then immediately open an interactive terminal to inspect the container's filesystem, using different Dagger command-line interfaces.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_13

LANGUAGE: System shell
CODE:
```
dagger <<EOF
clone https://github.com/dagger/dagger 196f232a4d6b2d1d3db5f5e040cf20b6a76a76c5 |
  terminal
EOF
```

LANGUAGE: Dagger Shell
CODE:
```
clone https://github.com/dagger/dagger 196f232a4d6b2d1d3db5f5e040cf20b6a76a76c5 | terminal
```

LANGUAGE: Dagger CLI
CODE:
```
dagger call \
  clone --repository=https://github.com/dagger/dagger --ref=196f232a4d6b2d1d3db5f5e040cf20b6a76a76c5 \
  terminal
```

----------------------------------------

TITLE: GraphQL Query for Forced Dagger Execution (sync)
DESCRIPTION: This GraphQL query demonstrates how to explicitly force the execution of a Dagger pipeline step using the `sync` method. This is useful when the side effects of an operation, such as building a binary, are desired without directly consuming its output.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/internals.mdx#_snippet_13

LANGUAGE: GraphQL
CODE:
```
query {
  container {
    from(address: "golang:latest") {
      withDirectory(path: "/src", directory: "YOUR-ID-HERE") {
        withWorkdir(path: "/src") {
          withExec(args: ["go", "build"]) {
            sync
          }
        }
      }
    }
  }
}
```

----------------------------------------

TITLE: Manually prune all unused Dagger cache entries
DESCRIPTION: Removes all cache entries from disk that are not currently in use by connected Dagger clients, freeing up disk space immediately.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/configuration/cache.mdx#_snippet_2

LANGUAGE: shell
CODE:
```
dagger core engine local-cache prune
```

----------------------------------------

TITLE: Dagger Directory API: withNewFile method
DESCRIPTION: Returns a snapshot of the directory with a new file added at the specified path, containing the provided contents. Permissions can be optionally set for the new file.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Directory.html#_snippet_27

LANGUAGE: APIDOC
CODE:
```
Method: withNewFile
Description: Return a snapshot with a new file added
Signature: withNewFile(string $path, string $contents, int|null $permissions = 420)
Parameters:
  $path: string
  $contents: string
  $permissions: int|null
Returns: Directory
```

----------------------------------------

TITLE: Run Local PostgreSQL Database for Dagger Integration
DESCRIPTION: This command starts a PostgreSQL database locally using Docker, exposing it on port 5432. It's a prerequisite for demonstrating Dagger Functions interacting with host TCP services.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/arguments.mdx#_snippet_25

LANGUAGE: shell
CODE:
```
docker run --rm -d -e POSTGRES_PASSWORD=postgres -p 5432:5432 postgres
```

----------------------------------------

TITLE: Query Dagger File Contents and Export
DESCRIPTION: This GraphQL query retrieves the contents of a file identified by its ID and exports it to a specified path. The file ID is a base64 encoded string representing the file's location and metadata within Dagger.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/docs-graphql/data/examples/queries/file/gql.md#_snippet_0

LANGUAGE: GraphQL
CODE:
```
query {
  file(id: "eyJsbGIiOnsiZGVmIjpbIklqWVNOQWovLy8vLy8vLy8vLzhCRVAvLy8vLy8vLy8vL3dFcUhBb0VMMlp2YnhDa0F4b0dTR1ZzYkc4aEtQLy8vLy8vLy8vLy93RlNBRm9BIiwiQ2trS1IzTm9ZVEkxTmpwak1EQTVPV1U1TURrNFpEVmlObUkyWVdWaFpXWXpObVpsTnpsaU9UUTVOVEF4TnpoalptRmpPRGxsWVdKbE5XRmtZbUprTkdZeFptWXdNV0l3TkdWbSJdLCJtZXRhZGF0YSI6eyJzaGEyNTY6NWNjOGQ1M2VkZTRjYzUyODQ0OTIyYWFhZDlhYjIzMzc3MzY3NWMwMDJjOTM5NGZhYTk0OTg1OTZmNGFjMWRiNiI6eyJjYXBzIjp7ImNvbnN0cmFpbnRzIjp0cnVlLCJwbGF0Zm9ybSI6dHJ1ZX19LCJzaGEyNTY6YzAwOTllOTA5OGQ1YjZiNmFlYWVmMzZmZTc5Yjk0OTUwMTc4Y2ZhYzg5ZWFiZTVhZGJiZDRmMWZmMDFiMDRlZiI6eyJjYXBzIjp7ImZpbGUuYmFzZSI6dHJ1ZX19fSwiU291cmNlIjp7ImxvY2F0aW9ucyI6eyJzaGEyNTY6YzAwOTllOTA5OGQ1YjZiNmFlYWVmMzZmZTc5Yjk0OTUwMTc4Y2ZhYzg5ZWFiZTVhZGJiZDRmMWZmMDFiMDRlZiI6e319fX0sImZpbGUiOiJmb28iLCJwbGF0Zm9ybSI6eyJhcmNoaXRlY3R1cmUiOiIiLCJvcyI6IiJ9fQ==") {
    contents
    export(path: "greeting")
  }
}
```

----------------------------------------

TITLE: Run React Application Build Script
DESCRIPTION: Executes the build process for the React application. This can be done using either the TypeScript (`build.ts`) or JavaScript (`build.js`) version of the build script, depending on the project setup.
SOURCE: https://github.com/dagger/dagger/blob/main/sdk/rust/crates/dagger-sdk/examples/multi-stage-build/app/README.md#_snippet_1

LANGUAGE: Shell
CODE:
```
node --loader ts-node/esm ./build.ts
```

LANGUAGE: Shell
CODE:
```
node ./build.js
```

----------------------------------------

TITLE: Run TypeScript build script with ts-node
DESCRIPTION: Executes the `build.ts` TypeScript file using Node.js with the `ts-node/esm` loader, initiating the React application build and test process.
SOURCE: https://github.com/dagger/dagger/blob/main/sdk/rust/crates/dagger-sdk/examples/logging/app/README.md#_snippet_1

LANGUAGE: Shell
CODE:
```
node --loader ts-node/esm ./build.ts
```

----------------------------------------

TITLE: Read Remote File, Save, and Display Contents with Dagger
DESCRIPTION: This example illustrates how to retrieve a remote file, save it to a container, and then immediately display its contents. It provides commands for System shell, Dagger Shell, and Dagger CLI, chaining multiple Dagger operations.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_30

LANGUAGE: shell
CODE:
```
dagger <<EOF
read-file-http https://raw.githubusercontent.com/dagger/dagger/refs/heads/main/README.md |
  file /src/myfile |
  contents
EOF
```

LANGUAGE: shell
CODE:
```
read-file-http https://raw.githubusercontent.com/dagger/dagger/refs/heads/main/README.md | file /src/myfile | contents
```

LANGUAGE: shell
CODE:
```
dagger call \
      read-file-http --url=https://raw.githubusercontent.com/dagger/dagger/refs/heads/main/README.md \
      file --path=/src/myfile \
      contents
```

----------------------------------------

TITLE: Setup Dagger PHP Development Environment
DESCRIPTION: Command to set up the development environment for a Dagger module. This generates SDK classes for easier development and creates a `src/` directory, which is required for Dagger to find available functions. The `-m` flag specifies the module path, which can be a git URL or relative file path.
SOURCE: https://github.com/dagger/dagger/blob/main/sdk/php/runtime/template/README.md#_snippet_1

LANGUAGE: text
CODE:
```
dagger develop -m <path-to-module>
```

----------------------------------------

TITLE: Dagger Env Type API Reference
DESCRIPTION: The `Env` type represents an environment consisting of inputs and desired outputs for an LLM. It allows managing various input types like `Directory`, `Container`, `File`, and custom objects, and declaring corresponding outputs.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/types.mdx#_snippet_4

LANGUAGE: APIDOC
CODE:
```
Env Type:
  Description: Represents an environment consisting of inputs and desired outputs, for use by an LLM.
  Fields:
    input: Retrieves an input value by name
    inputs: Retrieves all input values
    output: Retrieves an output value by name
    outputs: Retrieves all output values
    withContainerInput: Creates or updates an input of type Container
    withContainerOutput: Declare a desired output of type Container
    withDirectoryInput: Creates or updates an input of type Directory
    withDirectoryOutput: Declare a desired output of type Directory
    withFileInput: Creates or updates an input of type File
    withFileOutput: Declare a desired output of type File
    with[Object]Input: Creates or updates an input of type Object
    with[Object]Output: Declare a desired output of type Object
```

----------------------------------------

TITLE: Copy GitHub Repository to Container and List Contents with Dagger
DESCRIPTION: Illustrates copying a public GitHub repository (dagger/dagger) to the container's /src directory, excluding all files except Markdown. After copying, it lists the contents of the /src directory within the container.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_35

LANGUAGE: shell
CODE:
```
dagger -c 'copy-directory-with-exclusions https://github.com/dagger/dagger#main | directory /src | entries'
```

LANGUAGE: shell
CODE:
```
copy-directory-with-exclusions https://github.com/dagger/dagger#main | directory /src | entries
```

LANGUAGE: shell
CODE:
```
dagger call \
      copy-directory-with-exclusions --source=https://github.com/dagger/dagger#main \
      directory --path=/src \
      entries
```

----------------------------------------

TITLE: Dagger Kubernetes Architecture: Persistent Nodes
DESCRIPTION: This Mermaid diagram illustrates the architecture of Dagger on Kubernetes using persistent nodes. It shows the interaction between external APIs (SCM), the Kubernetes control plane, support nodes (Runner controller, Cert manager), and runner nodes, where CI runners interact with the Dagger Engine.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/ci/integrations/kubernetes.mdx#_snippet_0

LANGUAGE: mermaid
CODE:
```
graph LR
    subgraph External APIs
        SCM
    end
    rc --> SCM
    controlplane --> runner-nodes

    subgraph Kubernetes cluster
        controlplane{{ Kubernetes control plane }}
        rc -.-> runner1
        rc -.-> runnern.1
        rc -.-> runnern.2

        subgraph support-nodes[Support nodes]
            rc{{ Runner controller }}
            cert-manager
        end
        subgraph runner-nodes[Runner nodes]
            direction BT
            subgraph node-n[Node n]
                runnern.1{{ CI runner }} --> dagger-engine2[Dagger Engine]
                runnern.2{{ CI runner }} --> dagger-engine2[Dagger Engine]
            end
            subgraph node-1[Node 1]
                runner1{{ CI runner }} --> dagger-engine[Dagger Engine]
            end
        end
    end
```

----------------------------------------

TITLE: Dagger Module Default Structure for TypeScript
DESCRIPTION: This snippet shows the default file and directory structure created by `dagger develop` for a TypeScript Dagger module. It includes `LICENSE`, `dagger.json` (module configuration), `package.json` (module dependencies), `sdk/` (TypeScript SDK), `src/` (module code with `index.ts`), `tsconfig.json` (TypeScript configuration), and `yarn.lock` (dependency lock file).
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/clients-sdk.mdx#_snippet_3

LANGUAGE: TypeScript
CODE:
```
.
├── LICENSE
├── dagger.json
├── package.json
├── sdk
├── src
│   └── index.ts
├── tsconfig.json
└── yarn.lock
```

----------------------------------------

TITLE: Clear Unused Docker Volumes and System Data
DESCRIPTION: Optionally clear Docker's cache and unused data to resolve persistent Dagger issues. Be aware that this step will result in a slower first run when the Dagger Engine container is re-provisioned due to cache removal.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/troubleshooting.mdx#_snippet_1

LANGUAGE: shell
CODE:
```
docker volume prune
docker system prune
```

----------------------------------------

TITLE: Call Dagger Function for Successful Division
DESCRIPTION: Demonstrates how to call a Dagger function named 'divide' with valid inputs (4 and 2) using different Dagger shell and CLI commands. The expected output is '2'.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/error-handling.mdx#_snippet_0

LANGUAGE: shell
CODE:
```
dagger -c 'divide 4 2'
```

LANGUAGE: shell
CODE:
```
divide 4 2
```

LANGUAGE: shell
CODE:
```
dagger call divide --a=4 --b=2
```

----------------------------------------

TITLE: Define and Bind Dagger Services in SDKs
DESCRIPTION: This snippet demonstrates how to define an HTTP service within a Dagger Function and bind it for use by other Dagger Functions using an alias. It showcases the SDK implementations for creating and returning services.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_61

LANGUAGE: Go
CODE:
```
file=../api/snippets/services/bind-services/go/main.go
```

LANGUAGE: Python
CODE:
```
file=../api/snippets/services/bind-services/python/main.py
```

LANGUAGE: TypeScript
CODE:
```
file=../api/snippets/services/bind-services/typescript/index.ts
```

----------------------------------------

TITLE: Calling Dagger Chaining Module from Shell
DESCRIPTION: Examples demonstrating how to invoke a Dagger module that supports function chaining from various shell environments, including system shell, Dagger interactive shell, and Dagger CLI. These commands illustrate passing initial arguments and chaining subsequent function calls using pipes.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/return-values.mdx#_snippet_14

LANGUAGE: shell
CODE:
```
dagger -c 'with-name Monde | with-greeting Bonjour | message'
```

LANGUAGE: shell
CODE:
```
with-name Monde | with-greeting Bonjour | message
```

LANGUAGE: shell
CODE:
```
dagger call with-name --name=Monde with-greeting --greeting=Bonjour message
```

----------------------------------------

TITLE: Container API: Mount File (PHP/APIDOC)
DESCRIPTION: Retrieves this container plus a file mounted at the given path.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Container.html#_snippet_77

LANGUAGE: APIDOC
CODE:
```
Container::withMountedFile(string $path, File $source, string|null $owner = '', bool|null $expand = false)
  Description: Retrieves this container plus a file mounted at the given path.
  Parameters:
    $path: string
    $source: File
    $owner: string|null (default: '')
    $expand: bool|null (default: false)
  Returns: Container
```

----------------------------------------

TITLE: Call Dagger Module Function from CLI
DESCRIPTION: Command to execute a specific function within a Dagger module from the command line. This example demonstrates calling the `container-echo` function and passing a string argument.
SOURCE: https://github.com/dagger/dagger/blob/main/sdk/php/runtime/template/README.md#_snippet_4

LANGUAGE: text
CODE:
```
dagger call -m <path-to-module> container-echo --string-arg="hello world"
```

----------------------------------------

TITLE: Set Secret Value (Dagger API)
DESCRIPTION: Sets a secret's plaintext value given a user-defined name and returns the Secret object. The plaintext value is limited to a size of 128000 bytes.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Client.html#_snippet_78

LANGUAGE: APIDOC
CODE:
```
Method: setSecret(string $name, string $plaintext)
Description: Sets a secret given a user defined name to its plaintext and returns the secret.
Parameters:
  $name: string
  $plaintext: string
Returns: Secret
```

----------------------------------------

TITLE: Add Java Packages with Maven
DESCRIPTION: XML snippet for adding a Java dependency to `pom.xml` using Maven, specifying groupId, artifactId, scope, and version.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/packages.mdx#_snippet_5

LANGUAGE: xml
CODE:
```
<dependency>
    <groupId>org.slf4j</groupId>
    <artifactId>slf4j-simple</artifactId>
    <scope>runtime</scope>
    <version>2.0.16</version>
</dependency>
```

----------------------------------------

TITLE: Incorrect Dagger PHP List Argument Specification
DESCRIPTION: This example highlights incorrect ways to specify array subtypes for Dagger Function arguments. It shows that simple type hints (`array $value`) or PHPDoc annotations (`@param int[] $value`) are not sufficient for Dagger to correctly infer list types.
SOURCE: https://github.com/dagger/dagger/blob/main/sdk/php/runtime/template/README.md#_snippet_10

LANGUAGE: php
CODE:
```
<?php

namespace DaggerModule;

use Dagger\Attribute\DaggerFunction;
use Dagger\Attribute\DaggerObject;
use Dagger\Attribute\Doc;
use Dagger\Attribute\ListOfType;

#[DaggerObject]
class Example
{
     #[DaggerFunction('The subtype of an array MUST be specified')]
     public function myInvalidList(
         array $value,
     ): string {
         // do something...
     }

     /**
     * @param int[] $value
     */
     #[DaggerFunction]
     #[Doc('Annotations are not supported')]
     public function myStillInvalidList(
         array $value,
     ): string {
         // do something...
     }

     // ...
}
```

----------------------------------------

TITLE: Dagger: Construct Cache Volume
DESCRIPTION: Constructs a cache volume for a given cache key, optionally specifying a namespace.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Client.html#_snippet_14

LANGUAGE: APIDOC
CODE:
```
cacheVolume(string $key, string|null $namespace = ''): CacheVolume
  Constructs a cache volume for a given cache key.
  Parameters:
    $key (string)
    $namespace (string|null)
  Returns: CacheVolume
```

----------------------------------------

TITLE: APIDOC: Dagger Tool - save
DESCRIPTION: A tool that, if available, MUST be called after completing the requested task to persist the desired outputs.
SOURCE: https://github.com/dagger/dagger/blob/main/core/llm_docs.md#_snippet_4

LANGUAGE: APIDOC
CODE:
```
save():
  description: Save the desired outputs.
  usage_notes: If available, you MUST call it after completing the requested task.
```

----------------------------------------

TITLE: API: asTarball method (PHP)
DESCRIPTION: Packages the container's current state as an OCI image and returns it as a tar archive. Supports platform variants and compression options.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Container.html#_snippet_35

LANGUAGE: APIDOC
CODE:
```
Method: File asTarball(array|null $platformVariants = null, ImageLayerCompression|null $forcedCompression = null, ImageMediaTypes|null $mediaTypes = null)
Description: Package the container state as an OCI image, and return it as a tar archive
Parameters:
  $platformVariants: array|null
  $forcedCompression: ImageLayerCompression|null
  $mediaTypes: ImageMediaTypes|null
Return Value: File
```

----------------------------------------

TITLE: Execute Dagger function to copy private Git repository with exclusions
DESCRIPTION: Illustrates how to use the `copy-directory-with-exclusions` Dagger function to copy a private `user/foo` GitHub repository (via SSH) to `/src` in a container, excluding all Markdown files, and then list the contents of the directory. Requires SSH authentication.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_27

LANGUAGE: shell
CODE:
```
dagger <<EOF\ncopy-directory-with-exclusions ssh://git@github.com/user/foo#main --exclude=*.md |\n  directory /src |\n  entries\nEOF
```

LANGUAGE: shell
CODE:
```
copy-directory-with-exclusions ssh://git@github.com/user/foo#main --exclude=*.md | directory /src | entries
```

LANGUAGE: shell
CODE:
```
dagger call \n  copy-directory-with-exclusions --source=ssh://git@github.com/user/foo#main --exclude=*.md \n  directory --path=/src \n  entries
```

----------------------------------------

TITLE: GraphQL Query for Dagger Execution Triggered by Output Consumption
DESCRIPTION: This GraphQL query illustrates Dagger's lazy evaluation, where execution is triggered by requesting the output of a command. By asking for the `stdout` of the compiled `./hello` binary, Dagger automatically executes all preceding build steps necessary to produce that output.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/internals.mdx#_snippet_14

LANGUAGE: GraphQL
CODE:
```
query {
  container {
    from(address: "golang:latest") {
      withDirectory(path: "/src", directory: "YOUR-ID-HERE") {
        withWorkdir(path: "/src") {
          withExec(args: ["go", "build"]) {
            withExec(args: ["./hello"]) {
              stdout
            }
          }
        }
      }
    }
  }
}
```

----------------------------------------

TITLE: Dagger Module Decorator: object_type
DESCRIPTION: Marks a class as a Dagger object type, making it available for use in Dagger pipelines. This decorator is applied to Python classes.
SOURCE: https://github.com/dagger/dagger/blob/main/sdk/python/docs/module.rst#_snippet_0

LANGUAGE: APIDOC
CODE:
```
@object_type
```

----------------------------------------

TITLE: Install `curl` and fetch URL content in a Dagger container
DESCRIPTION: This example chains multiple `Container.withExec()` calls to install the `curl` package in a Wolfi container, send an HTTP request to `dagger.io`, and return the output. It illustrates how to extend a container's capabilities and perform network operations within a Dagger workflow.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/chaining.mdx#_snippet_3

LANGUAGE: shell
CODE:
```
dagger <<EOF
github.com/dagger/dagger/modules/wolfi@v0.16.2 |
  container --packages curl |
  with-exec -- curl -L dagger.io |
  stdout
EOF
```

LANGUAGE: shell
CODE:
```
github.com/dagger/dagger/modules/wolfi@v0.16.2 |
  container --packages curl |
  with-exec -- curl -L dagger.io |
  stdout
```

LANGUAGE: shell
CODE:
```
dagger -m github.com/dagger/dagger/modules/wolfi@v0.16.2 call \
  container --packages="curl" \
  with-exec --args="curl","-L","dagger.io" \
  stdout
```

----------------------------------------

TITLE: Call Dagger Function to Get Directory
DESCRIPTION: This snippet provides examples of how to invoke the Dagger Function that returns a 'Directory' object, using System shell, Dagger Shell, and Dagger CLI. It demonstrates passing a Git repository URL and build parameters as arguments.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/return-values.mdx#_snippet_6

LANGUAGE: shell
CODE:
```
dagger -c 'go-builder https://github.com/golang/example#master:/hello amd64 linux'
```

LANGUAGE: shell
CODE:
```
go-builder https://github.com/golang/example#master:/hello amd64 linux
```

LANGUAGE: shell
CODE:
```
dagger call go-builder --src=https://github.com/golang/example#master:/hello --arch=amd64 --os=linux
```

----------------------------------------

TITLE: Install Dagger Go SDK
DESCRIPTION: Install the Dagger Go SDK into an existing Go module using `go get`. This command fetches the latest version of the Dagger Go SDK.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/clients-sdk.mdx#_snippet_9

LANGUAGE: Shell
CODE:
```
go get dagger.io/dagger@latest
```

----------------------------------------

TITLE: Install Dagger SDK for Rust
DESCRIPTION: Instructions on how to add the `dagger-sdk` dependency to a Rust project using the `cargo add` command, integrating it into your project's `Cargo.toml`.
SOURCE: https://github.com/dagger/dagger/blob/main/sdk/rust/crates/dagger-sdk/README.md#_snippet_1

LANGUAGE: bash
CODE:
```
cargo add dagger-sdk
```

----------------------------------------

TITLE: Dagger Container API: withDefaultArgs
DESCRIPTION: Configures default arguments to be prepended to future commands, similar to CMD in a Dockerfile.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/api/reference/index.html#_snippet_108

LANGUAGE: APIDOC
CODE:
```
withDefaultArgs: Container!
  description: Configures default arguments for future commands. Like CMD in Dockerfile.
  arguments:
    args: [String!]!
      description: Arguments to prepend to future executions (e.g., ["-v", "--no-cache"]).
```

----------------------------------------

TITLE: Dagger Env: Declare Secret output
DESCRIPTION: Declares a desired Secret output to be assigned in the Dagger environment. This method is used to specify a Secret that will be produced as an output.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Env.html#_snippet_6

LANGUAGE: APIDOC
CODE:
```
Env::withSecretOutput(name: string, description: string): Env
  name: The name of the output binding.
  description: A description of the output.
```

----------------------------------------

TITLE: Dagger Env: Bind Directory Input
DESCRIPTION: Create or update a binding of type Directory in the environment. This method allows you to associate a Directory object with a given name and description within the environment.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Env.html#_snippet_15

LANGUAGE: APIDOC
CODE:
```
Method: Env withDirectoryInput(string $name, Directory $value, string $description)
Description: Create or update a binding of type Directory in the environment
Parameters:
  $name (string)
  $value (Directory)
  $description (string)
Returns: Env
```

----------------------------------------

TITLE: Dagger Default Path Resolution Flowchart
DESCRIPTION: This flowchart illustrates the logic Dagger uses to determine the context directory for resolving default paths. It differentiates between Git repositories and other cases, showing how the repository root or the directory containing 'dagger.json' is identified as the context.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/default-paths.mdx#_snippet_0

LANGUAGE: mermaid
CODE:
```
flowchart TD
    B[Git repository?] -->|Yes| C[Absolute path?]
    C -->|Yes| D[Context directory = Repository root]
    C -->|No| E[Context directory = Directory containing dagger.json]
    B -->|No| F[Context directory = Directory containing dagger.json]
```

----------------------------------------

TITLE: Install Dagger Workspace Submodule as Dependency
DESCRIPTION: Install the newly created Dagger workspace submodule as a dependency to the main Dagger module.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/quickstart/agent/inproject.mdx#_snippet_5

LANGUAGE: Shell
CODE:
```
dagger install ./.dagger/workspace
```

----------------------------------------

TITLE: API: Dagger Container withNewFile Method
DESCRIPTION: Documents the `withNewFile` method of the Dagger Container object. This method adds a new file with specified text content to the container's filesystem, allowing for custom permissions and ownership.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Container.html#_snippet_80

LANGUAGE: APIDOC
CODE:
```
Container:
  withNewFile(path: string, contents: string, permissions: int|null = 420, owner: string|null = '', expand: bool|null = false)
    path: string
    contents: string
    permissions: int|null
    owner: string|null
    expand: bool|null
    Returns: Container
```

----------------------------------------

TITLE: Obtain Dagger Command Exit Code
DESCRIPTION: Demonstrates how to retrieve the exit code of a Dagger command, even if it fails, using various Dagger CLI and shell execution methods.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_91

LANGUAGE: shell
CODE:
```
dagger -c 'test | exit-code'
```

LANGUAGE: shell
CODE:
```
test | exit-code
```

LANGUAGE: shell
CODE:
```
dagger call test exit-code
```

----------------------------------------

TITLE: Create New Secret (Dagger API)
DESCRIPTION: Creates a new Dagger Secret instance using a URI and an optional cache key.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Client.html#_snippet_77

LANGUAGE: APIDOC
CODE:
```
Method: secret(string $uri, string|null $cacheKey = null)
Description: Creates a new secret.
Parameters:
  $uri: string
  $cacheKey: string|null
Returns: Secret
```

----------------------------------------

TITLE: Define Dagger Module with Multiple Functions (Python)
DESCRIPTION: This Python code snippet demonstrates a Dagger module (`MyModule`) structured with multiple functions (`test`, `lint`) that return instances of other Dagger objects (`Test`, `Lint`). It shows how to import other local Dagger modules within the `src` layout.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/module-structure.mdx#_snippet_5

LANGUAGE: python
CODE:
```
import dagger

from .test import Test  # in src/my_module/test.py
from .lint import Lint  # in src/my_module/lint.py

@dagger.object_type
class MyModule:
    @dagger.function
    def test(self) -> Test:
        return Test()

    @dagger.function
    def lint(self) -> Lint:
        return Lint()
```

----------------------------------------

TITLE: Dagger Module Default Structure for Python
DESCRIPTION: This snippet shows the default file and directory structure created by `dagger develop` for a Python Dagger module. It includes `LICENSE`, `pyproject.toml` (project configuration), `uv.lock` (pinned dependencies), `sdk/` (vendored Python SDK client library), and `src/my_module/` (module code with `__init__.py` and `main.py`). This structure follows a Python convention for import packages, preventing accidental usage of development code.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/clients-sdk.mdx#_snippet_2

LANGUAGE: Python
CODE:
```
.
├── LICENSE
├── pyproject.toml
├── uv.lock
├── sdk
├── src
│   └── my_module
│       ├── __init__.py
│       └── main.py
└── dagger.json
```

----------------------------------------

TITLE: Call Dagger Function to Query Host MariaDB Service
DESCRIPTION: Demonstrates how to invoke a Dagger Function that queries a MariaDB service running on the host, accessible via tcp://localhost:3306. Examples are provided for System shell, Dagger Shell, and Dagger CLI.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/services.mdx#_snippet_7

LANGUAGE: shell
CODE:
```
dagger -c 'user-list tcp://localhost:3306'
```

LANGUAGE: shell
CODE:
```
user-list tcp://localhost:3306
```

LANGUAGE: shell
CODE:
```
dagger call user-list --svc=tcp://localhost:3306
```

----------------------------------------

TITLE: Mount Remote GitHub File to Dagger Container
DESCRIPTION: Illustrates mounting a file directly from a public GitHub repository into a Dagger container. This allows accessing remote files without local cloning, returning the updated container.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_18

LANGUAGE: shell
CODE:
```
dagger -c 'mount-file https://github.com/dagger/dagger.git#main:README.md'
```

LANGUAGE: shell
CODE:
```
mount-file https://github.com/dagger/dagger.git#main:README.md
```

LANGUAGE: shell
CODE:
```
dagger call mount-file --f=https://github.com/dagger/dagger.git#main:README.md
```

----------------------------------------

TITLE: Create Alpine Container
DESCRIPTION: Shows how to use Dagger Shell to build and return a basic Alpine Linux container.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/quickstart/basics/index.mdx#_snippet_1

LANGUAGE: shell
CODE:
```
container | from alpine
```

----------------------------------------

TITLE: Start MariaDB Database on Host with Docker
DESCRIPTION: This command starts a MariaDB Docker container on the host machine, detaching it and mapping port 3306 to allow Dagger Functions to connect. It sets a root password for the database.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/services.mdx#_snippet_6

LANGUAGE: shell
CODE:
```
docker run --rm --detach -p 3306:3306 --name my-mariadb --env MARIADB_ROOT_PASSWORD=secret mariadb:10.11.2
```

----------------------------------------

TITLE: Execute Dagger Function to Get Service Endpoint
DESCRIPTION: Demonstrates how to call a Dagger function to retrieve a service endpoint using various shell environments. This allows direct interaction with the service.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/services.mdx#_snippet_10

LANGUAGE: shell
CODE:
```
dagger -c get
```

LANGUAGE: shell
CODE:
```
get
```

LANGUAGE: shell
CODE:
```
dagger call get
```

----------------------------------------

TITLE: Call Dagger Function: Build Alpine Container
DESCRIPTION: Examples demonstrating how to invoke the Dagger Function that builds an Alpine container with specified packages. It shows usage with System shell, Dagger Shell, and Dagger CLI, passing package names as input.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/return-values.mdx#_snippet_12

LANGUAGE: shell
CODE:
```
dagger -c 'alpine-builder curl,openssh'
```

LANGUAGE: shell
CODE:
```
alpine-builder curl,openssh
```

LANGUAGE: shell
CODE:
```
dagger call alpine-builder --packages=curl,openssh
```

----------------------------------------

TITLE: Host: Create Service
DESCRIPTION: Creates a Dagger service that forwards network traffic from the host to a specified address. Requires at least one port to be defined for forwarding.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/api/reference/index.html#_snippet_247

LANGUAGE: APIDOC
CODE:
```
Host:
  service:
    description: Creates a service that forwards traffic to a specified address via the host.
    arguments:
      ports:
        type: "[PortForward!]!"
        description: "Ports to expose via the service, forwarding through the host network.\nIf a port's frontend is unspecified or 0, it defaults to the same as the backend port.\nAn empty set of ports is not valid; an error will be returned."
      host:
        type: "String"
        description: Upstream host to forward traffic to.
    returns: "Service!"
```

----------------------------------------

TITLE: Execute Generated Code within Agent Container
DESCRIPTION: After accessing the agent's output container, list its contents to identify generated files (e.g., `main.go`, `go.mod`) and then execute the generated program (e.g., `go run main.go`) to verify its functionality.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/quickstart/agent/index.mdx#_snippet_7

LANGUAGE: Shell
CODE:
```
> ls
# should see a main.go and a go.mod, maybe other files
> go run main.go https://example.com
```

----------------------------------------

TITLE: GraphQL Type Definition: Environment
DESCRIPTION: Defines the Environment GraphQL type, allowing for dynamic binding of various types, retrieval of specific bindings, and encoding of the environment state.
SOURCE: https://github.com/dagger/dagger/blob/main/core/environment-api.md#_snippet_1

LANGUAGE: graphql
CODE:
```
type Environment {
  with[Type]Binding(key: String!, value: [Type], overwrite: Bool, overwriteType: Bool): Environment!
  bindings: [Binding!]
  binding(key: String!): Binding
  encode: File!
}
```

----------------------------------------

TITLE: Dagger GitRepository Type Definition
DESCRIPTION: The GitRepository type represents a complete Git repository, providing access to its contents and history within Dagger operations.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger.html#_snippet_6

LANGUAGE: APIDOC
CODE:
```
GitRepository:
  description: A git repository.
```

----------------------------------------

TITLE: Dagger CLI Global and Inherited Options
DESCRIPTION: These options apply globally to Dagger CLI commands or are inherited from parent commands, allowing configuration of LLM access, module paths, debug logging, interactive mode, progress output, and verbosity.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/reference/cli.mdx#_snippet_14

LANGUAGE: APIDOC
CODE:
```
--allow-llm strings   List of URLs of remote modules allowed to access LLM APIs, or 'all' to bypass restrictions for the entire session
  -m, --mod string          Path to the module directory. Either local path or a remote git repo
  -d, --debug                        Show debug logs and full verbosity
  -i, --interactive                  Spawn a terminal on container exec failure
      --interactive-command string   Change the default command for interactive mode (default "/bin/sh")
  -E, --no-exit                      Leave the TUI running after completion
      --progress string              Progress output format (auto, plain, tty) (default "auto")
  -q, --quiet count                  Reduce verbosity (show progress, but clean up at the end)
  -s, --silent                       Do not show progress at all
  -v, --verbose count                Increase verbosity (use -vv or -vvv for more)
  -w, --web                          Open trace URL in a web browser
```

----------------------------------------

TITLE: Dagger TOML: Configure Multiple Registry Mirrors
DESCRIPTION: This example shows how to configure Dagger's `engine.toml` to use multiple mirrors for a single registry or to mirror different registries simultaneously, providing flexibility for image source management.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/configuration/engine.mdx#_snippet_11

LANGUAGE: toml
CODE:
```
[registry."docker.io"]
  mirrors = ["mirror.a.com", "mirror.b.com"]

[registry."some.other.registry.com"]
  mirrors = ["mirror.foo.com", "mirror.bar.com"]
```

----------------------------------------

TITLE: Documenting Dagger Modules, Functions, and Arguments
DESCRIPTION: This snippet demonstrates how to add module-level documentation in Java using the `package-info.java` file, which is crucial for Dagger modules to display descriptions in the CLI and API. The surrounding text indicates that similar documentation practices for modules, functions, and arguments are applicable across Go, Python, TypeScript, and PHP SDKs, though their specific code examples are referenced externally and not provided here.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/documentation.mdx#_snippet_0

LANGUAGE: Java
CODE:
```
/**
 * A simple example module to say hello.
 *
 * Further documentation for the module here.
 */
@Module
package io.dagger.modules.mymodule;

import io.dagger.module.annotation.Module;

```

----------------------------------------

TITLE: Exclude Git Metadata from Dagger Directory Operations
DESCRIPTION: Demonstrates how to configure directory options to exclude Git-related metadata files and directories, preventing them from being included in Dagger operations. This helps in reducing the size and complexity of transferred data.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/fs-filters.mdx#_snippet_5

LANGUAGE: python
CODE:
```
dir_opts = {"exclude": ["*.git"]}
```

LANGUAGE: typescript
CODE:
```
const dirOpts = { exclude: ["*.git"] }
```

LANGUAGE: php
CODE:
```
$dirOpts = ['exclude' => ['*.git']];
```

LANGUAGE: java
CODE:
```
var dirOpts = new Container.WithDirectoryArguments()
    .withExclude(List.of("*.git"));
```

----------------------------------------

TITLE: Configure Poetry for Dagger project environment
DESCRIPTION: Steps to add the local SDK as a development dependency using Poetry and how to open the editor with the Poetry environment.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/ide-integration.mdx#_snippet_7

LANGUAGE: Shell
CODE:
```
poetry add --group=dev -e ./sdk
```

LANGUAGE: Shell
CODE:
```
poetry run vim .
```

----------------------------------------

TITLE: Install Tekton git-clone Task
DESCRIPTION: Installs the `git-clone` Task from Tekton Hub, which provides repository cloning capabilities for Tekton Pipelines.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/ci/integrations/tekton.mdx#_snippet_0

LANGUAGE: shell
CODE:
```
tkn hub install task git-clone
```

----------------------------------------

TITLE: Dagger CLI: `config` Subcommand Syntax
DESCRIPTION: Shows the basic syntax for the `dagger config` subcommand, which is used to inspect or modify the configuration settings of a Dagger module.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/reference/cli.mdx#_snippet_5

LANGUAGE: APIDOC
CODE:
```
dagger config [options]
```

----------------------------------------

TITLE: Install Dagger Python SDK with uv
DESCRIPTION: Install the Dagger Python SDK into your project using `uv add dagger-io`. This command adds the SDK as a dependency for your Python application.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/clients-sdk.mdx#_snippet_14

LANGUAGE: Shell
CODE:
```
uv add dagger-io
```

----------------------------------------

TITLE: Remove Subdirectory from Snapshot (PHP Dagger API)
DESCRIPTION: Return a snapshot with a subdirectory removed
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Directory.html#_snippet_2

LANGUAGE: APIDOC
CODE:
```
withoutDirectory(string $path)
  $path: string
Returns: Directory
```

----------------------------------------

TITLE: Describe Dagger Engine DaemonSet Configuration
DESCRIPTION: Use this command to retrieve detailed information about the deployed Dagger Engine DaemonSet, including its configuration, status, and associated pods within the 'dagger' namespace.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/ci/integrations/kubernetes.mdx#_snippet_4

LANGUAGE: shell
CODE:
```
kubectl describe daemonset/dagger-dagger-helm-engine --namespace=dagger
```

----------------------------------------

TITLE: Host: Access File
DESCRIPTION: Accesses a specific file on the host machine, with an option to bypass caching. This method returns a File object.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/api/reference/index.html#_snippet_245

LANGUAGE: APIDOC
CODE:
```
Host:
  file:
    description: Accesses a file on the host.
    arguments:
      path:
        type: "String!"
        description: Location of the file to retrieve (e.g., "README.md").
      noCache:
        type: "Boolean"
        description: If true, the file will always be reloaded from the host.
    returns: "File!"
```

----------------------------------------

TITLE: API: Dagger Container withMountedTemp Method
DESCRIPTION: Documents the `withMountedTemp` method of the Dagger Container object. This method mounts a temporary directory into the container, with writes being ephemeral to a single execution.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Container.html#_snippet_79

LANGUAGE: APIDOC
CODE:
```
Container:
  withMountedTemp(path: string, size: int|null = null, expand: bool|null = false)
    path: string
    size: int|null
    expand: bool|null
    Returns: Container
```

----------------------------------------

TITLE: Google Gemini LLM Provider Configuration
DESCRIPTION: Details the environment variables for configuring Dagger to use Google Gemini LLMs, including the required API key and optional model selection.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/configuration/llm.mdx#_snippet_3

LANGUAGE: APIDOC
CODE:
```
GEMINI_API_KEY: required
GEMINI_MODEL: optional, defaults to "gemini-2.0-flash"
```

----------------------------------------

TITLE: Dagger Environment Variables for LiteLLM Bedrock
DESCRIPTION: Details the required environment variables for Dagger to connect to Amazon Bedrock via a LiteLLM proxy, specifying the OPENAI_MODEL and OPENAI_BASE_URL.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/configuration/llm.mdx#_snippet_5

LANGUAGE: APIDOC
CODE:
```
OPENAI_MODEL: required, use model_name from config.yml e.g. bedrock-claude-3-5-sonnet
OPENAI_BASE_URL: required, use actual IPv4 address of host and LiteLLM port, e.g. http://172.20.2.97:4000
```

----------------------------------------

TITLE: Container: Remove Secret Environment Variable
DESCRIPTION: Retrieves this container minus the given environment variable containing the secret.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/api/reference/index.html#_snippet_146

LANGUAGE: APIDOC
CODE:
```
Container.withoutSecretVariable(name: String!) -> Container!
  name: The name of the environment variable (e.g., "HOST").
```

----------------------------------------

TITLE: Create or Update File Input Binding
DESCRIPTION: Creates or updates a binding of type File in the environment. It requires the binding's name, the File value, and a description of its purpose.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/api/reference/index.html#_snippet_193

LANGUAGE: APIDOC
CODE:
```
withFileInput(name: String!, value: FileID!, description: String!): Env!
  description: Create or update a binding of type File in the environment
  Arguments:
    name: String! - The name of the binding
    value: FileID! - The File value to assign to the binding
    description: String! - The purpose of the input
```

----------------------------------------

TITLE: Common pre-call filter patterns for Dagger
DESCRIPTION: This snippet provides practical examples of common `.gitignore` style patterns that can be applied using Dagger's `ignore` parameter for pre-call filtering. These patterns help exclude various irrelevant files and directories, such as test files, compiled binaries, language-specific dependency folders (`.venv`, `node_modules`), and Git metadata, streamlining Dagger operations.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/fs-filters.mdx#_snippet_2

LANGUAGE: Go
CODE:
```
// exclude Go tests and test data
+ignore=["**_test.go", "**/testdata/**"]

// exclude binaries
+ignore=["bin"]

// exclude Python dependencies
+ignore=["**/.venv", "**/__pycache__"]

// exclude Node.js dependencies
+ignore=["**/node_modules"]

// exclude Git metadata
+ignore=[".git", "**/.gitignore"]
```

LANGUAGE: Python
CODE:
```
# exclude Pytest tests and test data
Ignore(["tests/", ".pytest_cache"])

# exclude binaries
Ignore(["bin"])

# exclude Python dependencies
Ignore(["**/.venv", "**/__pycache__"])

# exclude Node.js dependencies
Ignore(["**/node_modules"])
```

----------------------------------------

TITLE: Execute Dagger function to copy host directory with exclusions
DESCRIPTION: Demonstrates how to call the `copy-directory-with-exclusions` Dagger function from different shell environments (System, Dagger Shell, Dagger CLI) to copy the current host directory to `/src` in a container, excluding files/directories starting with `dagger`.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_25

LANGUAGE: shell
CODE:
```
dagger -c 'copy-directory-with-exclusions . --exclude=dagger*'
```

LANGUAGE: shell
CODE:
```
copy-directory-with-exclusions . --exclude=dagger*
```

LANGUAGE: shell
CODE:
```
dagger call copy-directory-with-exclusions --source=. --exclude=dagger*
```

----------------------------------------

TITLE: Create Nested Directories and File with Dagger GraphQL
DESCRIPTION: This GraphQL query utilizes Dagger's `directory` and `withNewDirectory` functions to establish a nested directory structure (e.g., 'foo/bar/baz'). It then adds a new file ('foo/bar/greeting') with specified content. Finally, it queries the entries within the created directories and retrieves the content of the new file to verify the operation.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/docs-graphql/data/examples/queries/directory/gql.md#_snippet_0

LANGUAGE: GraphQL
CODE:
```
query {
  directory {
    withNewDirectory(path: "foo") {
      withNewDirectory(path: "foo/bar/baz") {
        withNewFile(path: "foo/bar/greeting", contents: "hello, world!\n") {
          foo: entries(path: "foo")
          bar: entries(path: "foo/bar")
          greeting: file(path: "foo/bar/greeting") {
            contents
          }
        }
      }
    }
  }
}
```

----------------------------------------

TITLE: Dagger Directory API: withoutFiles method
DESCRIPTION: Returns a snapshot of the directory with multiple specified files removed. This provides a way to remove several files at once.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Directory.html#_snippet_32

LANGUAGE: APIDOC
CODE:
```
Method: withoutFiles
Description: Return a snapshot with files removed
Signature: withoutFiles(array $paths)
Parameters:
  $paths: array
Returns: Directory
```

----------------------------------------

TITLE: PHP Dagger Module File Structure
DESCRIPTION: This snippet illustrates the standard directory and file organization for a Dagger module written in PHP. It highlights the roles of dagger.json for configuration, composer.json for dependency management, src/ for module code, and sdk/ for the PHP SDK.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/clients-sdk.mdx#_snippet_5

LANGUAGE: PHP
CODE:
```
├── composer.json
├── composer.lock
├── entrypoint.php
├── sdk
├── src
│   └── MyModule.php
└── vendor
```

----------------------------------------

TITLE: Add PHP Packages with Composer
DESCRIPTION: Command to add a PHP package to `composer.json` using `composer require`, similar to any standard PHP project.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/packages.mdx#_snippet_4

LANGUAGE: shell
CODE:
```
composer require phpunit/phpunit
```

----------------------------------------

TITLE: Expected Output for Host Service Access
DESCRIPTION: This snippet shows the 'Hello, world!' response received when successfully accessing the Dagger HTTP service from the host. It confirms that the service is reachable and functioning correctly via the exposed port.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/services.mdx#_snippet_4

LANGUAGE: shell
CODE:
```
Hello, world!
```

----------------------------------------

TITLE: Open Dagger project in Visual Studio Code
DESCRIPTION: Explains the simplest way to get autocompletions and IntelliSense in VS Code by opening the directory containing `.venv` and `.pyproject.toml`.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/ide-integration.mdx#_snippet_8

LANGUAGE: Shell
CODE:
```
code .
```

----------------------------------------

TITLE: Java Dagger Module: Execute JAR
DESCRIPTION: This command is executed by the Dagger runtime run container to run the previously built Java module. It directly executes the generated JAR file, `module.jar`.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/module-structure.mdx#_snippet_26

LANGUAGE: shell
CODE:
```
java -jar module.jar
```

----------------------------------------

TITLE: Dagger CLI Output for Exposed Functions
DESCRIPTION: This snippet shows the output of `dagger call --help` or `.help my-module`, confirming the functions and arguments exposed by a Dagger module. It lists `greeting` and `message` as exposed functions, and `greeting` and `name` as available arguments.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/state.mdx#_snippet_0

LANGUAGE: cli
CODE:
```
FUNCTIONS
  greeting      The greeting to use
  message       Return the greeting message

ARGUMENTS
      --greeting string   The greeting to use (default "Hello")
      --name string       Who to greet (default "World")
```

----------------------------------------

TITLE: CLI: Copy and Modify Public Git Repository in Container
DESCRIPTION: Illustrates copying a public GitHub repository to '/src' in a Dagger container, adding a file, and returning the modified container using Dagger CLI commands.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_9

LANGUAGE: shell
CODE:
```
dagger -c 'copy-and-modify-directory github.com/dagger/dagger#main'
```

LANGUAGE: shell
CODE:
```
copy-and-modify-directory github.com/dagger/dagger#main
```

LANGUAGE: shell
CODE:
```
dagger call copy-and-modify-directory --source=github.com/dagger/dagger#main
```

----------------------------------------

TITLE: Read Remote File and Save to Container with Dagger
DESCRIPTION: This snippet demonstrates how to fetch a remote file via HTTPS, save it to a specified path within the Dagger container, and then return the container. It shows variations for System shell, Dagger Shell, and Dagger CLI.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_29

LANGUAGE: shell
CODE:
```
dagger -c 'read-file-http https://raw.githubusercontent.com/dagger/dagger/refs/heads/main/README.md'
```

LANGUAGE: shell
CODE:
```
read-file-http https://raw.githubusercontent.com/dagger/dagger/refs/heads/main/README.md
```

LANGUAGE: shell
CODE:
```
dagger call read-file-http --url=https://raw.githubusercontent.com/dagger/dagger/refs/heads/main/README.md
```

----------------------------------------

TITLE: API: directory method (PHP)
DESCRIPTION: Retrieves a directory from the container's root filesystem, including any mounted directories.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Container.html#_snippet_38

LANGUAGE: APIDOC
CODE:
```
Method: Directory directory(string $path, bool|null $expand = false)
Description: Retrieve a directory from the container's root filesystem
Mounts are included.
Parameters:
  $path: string
  $expand: bool|null
Return Value: Directory
```

----------------------------------------

TITLE: Dagger Container API: stdout
DESCRIPTION: Retrieves the buffered standard output stream of the last executed command. Returns an error if no command was executed.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/api/reference/index.html#_snippet_102

LANGUAGE: APIDOC
CODE:
```
stdout: String!
  description: The buffered standard output stream of the last executed command.
  error_condition: Returns an error if no command was executed.
```

----------------------------------------

TITLE: Dagger Directory API: withDirectory method
DESCRIPTION: Returns a new snapshot of the directory with another directory added at the specified path. This is useful for composing directory structures.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Directory.html#_snippet_23

LANGUAGE: APIDOC
CODE:
```
Method: withDirectory
Description: Return a snapshot with a directory added
Signature: withDirectory(string $path, Directory $directory, array|null $exclude = null, array|null $include = null)
Parameters:
  $path: string
  $directory: Directory
  $exclude: array|null
  $include: array|null
Returns: Directory
```

----------------------------------------

TITLE: List generated Dagger Functions
DESCRIPTION: After initializing a Dagger module, this command displays information about the auto-generated Dagger Functions. It helps verify the module setup and understand the available functions, such as `container-echo` and `grep-dir`.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/quickstart/ci/index.mdx#_snippet_3

LANGUAGE: shell
CODE:
```
dagger functions
```

----------------------------------------

TITLE: Set Up Dagger Release Branch and Remote Variables
DESCRIPTION: Defines environment variables for the release branch (defaulting to `main`, but adjustable for non-main branches like `release-vX.Y.Z`) and automatically detects the local Dagger repository remote name. These variables are crucial for subsequent release operations.
SOURCE: https://github.com/dagger/dagger/blob/main/RELEASING.md#_snippet_0

LANGUAGE: console
CODE:
```
# 🚨 change this from `main` to `release-vX.Y.Z` if releasing off a non-main branch
export RELEASE_BRANCH=main

# set to whatever github.com/dagger/dagger repo is named for you locally
export DAGGER_REPO_REMOTE=$(git remote -v | grep -E "(github.com.dagger/dagger)" | head -n 1 | awk '{print $1}')
```

----------------------------------------

TITLE: Authenticate to Container Registry using Docker CLI
DESCRIPTION: Dagger SDKs can utilize existing Docker credentials for container registry authentication. This snippet demonstrates how to log in to a container registry using the Docker CLI on the host machine where Dagger workflows are running, eliminating the need for separate authentication within Dagger.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/faq.mdx#_snippet_0

LANGUAGE: shell
CODE:
```
docker login <your-registry-url>
```

----------------------------------------

TITLE: Dagger CLI: Inherited Global Options
DESCRIPTION: This section lists common command-line options that are inherited by all Dagger commands. These options control logging verbosity, interactive mode behavior, progress output, and web browser integration for traces.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/reference/cli.mdx#_snippet_23

LANGUAGE: APIDOC
CODE:
```
Global Options:
  -d, --debug: Show debug logs and full verbosity
  -i, --interactive: Spawn a terminal on container exec failure
  --interactive-command string: Change the default command for interactive mode (default "/bin/sh")
  -E, --no-exit: Leave the TUI running after completion
  --progress string: Progress output format (auto, plain, tty) (default "auto")
  -q, --quiet count: Reduce verbosity (show progress, but clean up at the end)
  -s, --silent: Do not show progress at all
  -v, --verbose count: Increase verbosity (use -vv or -vvv for more)
  -w, --web: Open trace URL in a web browser
```

----------------------------------------

TITLE: Configure SSH Agent in GitHub Actions
DESCRIPTION: Ensures proper SSH agent setup when using SSH keys in GitHub Actions workflows. It evaluates the SSH agent and adds a private key from a GitHub secret, replacing '${{ secrets.SSH_PRIVATE_KEY }}' with your actual secret.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/ci/integrations/github-actions.mdx#_snippet_0

LANGUAGE: yaml
CODE:
```
- name: Set up SSH
  run: |
    eval "$(ssh-agent -s)"
    ssh-add - <<< '${{ secrets.SSH_PRIVATE_KEY }}'
```

----------------------------------------

TITLE: Call Dagger Function for Division by Zero Error
DESCRIPTION: Demonstrates how to call a Dagger function named 'divide' with a zero denominator (4 and 0) using different Dagger shell and CLI commands, illustrating the error handling. The expected output is 'cannot divide by zero'.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/error-handling.mdx#_snippet_1

LANGUAGE: shell
CODE:
```
dagger -c 'divide 4 0'
```

LANGUAGE: shell
CODE:
```
divide 4 0
```

LANGUAGE: shell
CODE:
```
dagger call divide --a=4 --b=0
```

----------------------------------------

TITLE: Start Dagger container terminal with custom shell
DESCRIPTION: This example illustrates how to override the default `sh` shell when starting an interactive terminal session in a Dagger container. By adding the `--cmd` argument to the `terminal()` API call, you can specify an alternative shell like `zsh`.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/chaining.mdx#_snippet_5

LANGUAGE: shell
CODE:
```
dagger -c 'github.com/dagger/dagger/modules/wolfi@v0.16.2 | container --packages=cowsay,zsh | terminal --cmd=zsh'
```

LANGUAGE: shell
CODE:
```
github.com/dagger/dagger/modules/wolfi@v0.16.2 | container --packages=cowsay,zsh | terminal --cmd=zsh
```

LANGUAGE: shell
CODE:
```
dagger -m github.com/dagger/dagger/modules/wolfi@v0.16.2 call \
  container --packages="cowsay,zsh" \
  terminal --cmd=zsh
```

----------------------------------------

TITLE: Dagger TOML: Mirror Docker Hub Registry
DESCRIPTION: This TOML configuration snippet demonstrates how to redirect image pulls from the default Docker Hub (`docker.io`) to a specified mirror, such as `mirror.gcr.io`, within Dagger's `engine.toml`.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/configuration/engine.mdx#_snippet_10

LANGUAGE: toml
CODE:
```
[registry."docker.io"]
  mirrors = ["mirror.gcr.io"]
```

----------------------------------------

TITLE: Configure Atlassian BitBucket CI Environment Variable
DESCRIPTION: This YAML snippet demonstrates how to set an environment variable within an Atlassian BitBucket pipeline. This pattern can be adapted to pass Dagger Cloud tokens or other necessary variables to your CI environment.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/configuration/cloud.mdx#_snippet_3

LANGUAGE: YAML
CODE:
```
environment:
  CIRCLE_PIPELINE_NUMBER: << pipeline.number >>
```

----------------------------------------

TITLE: Configure Jenkins Pipeline for Dagger Cloud Token
DESCRIPTION: This snippet outlines how to reference a pre-configured Jenkins credential named `DAGGER_CLOUD_TOKEN` within a Jenkins Pipeline. It makes the token available as an environment variable, enabling secure authentication with Dagger Cloud from your Jenkins CI environment.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/configuration/cloud.mdx#_snippet_4

LANGUAGE: Jenkins Pipeline
CODE:
```
DAGGER_CLOUD_TOKEN = credentials('DAGGER_CLOUD_TOKEN')
```

----------------------------------------

TITLE: Restart Dagger Engine After Host Network Changes
DESCRIPTION: If the host's network configuration changes (e.g., DNS or VPN), Dagger may fail with network-related errors. Restarting the Dagger Engine container ensures it picks up the new network settings, resolving these issues.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/troubleshooting.mdx#_snippet_2

LANGUAGE: shell
CODE:
```
DAGGER_ENGINE_DOCKER_CONTAINER="$(docker container list --all --filter 'name=^dagger-engine-*' --format '{{.Names}}')"
docker restart "$DAGGER_ENGINE_DOCKER_CONTAINER"
```

----------------------------------------

TITLE: Define Dagger Pipeline with GraphQL
DESCRIPTION: This GraphQL query defines a Dagger pipeline named 'build' with the description 'Builds the app container'. It then selects the 'id' of the container produced by this pipeline.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/docs-graphql/data/examples/queries/pipeline/gql.md#_snippet_0

LANGUAGE: GraphQL
CODE:
```
query {
  pipeline(name: "build", description: "Builds the app container") {
    container {
      id
    }
  }
}
```

----------------------------------------

TITLE: Container Method: withExec
DESCRIPTION: Executes a command inside the container and returns a new snapshot of the container's state after execution. This method supports various options for input/output redirection, error handling, and privileged execution.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/api/reference/index.html#_snippet_114

LANGUAGE: APIDOC
CODE:
```
Method: withExec
Return Type: Container!
Description: Execute a command in the container, and return a new snapshot of the container state after execution.
Parameters:
  args: [String!]! - Command to execute. Must be valid exec() arguments, not a shell command. Example: ["go", "run", "main.go"]. To run a shell command, execute the shell and pass the shell command as argument. Example: ["sh", "-c", "ls -l | grep foo"]. Defaults to the container's default arguments (see "defaultArgs" and "withDefaultArgs").
  useEntrypoint: Boolean - Apply the OCI entrypoint, if present, by prepending it to the args. Ignored by default.
  stdin: String - Content to write to the command's standard input. Example: "Hello world")
  redirectStdout: String - Redirect the command's standard output to a file in the container. Example: "./stdout.txt"
  redirectStderr: String - Like redirectStdout, but for standard error
  expect: ReturnType - Exit codes this command is allowed to exit with without error
  experimentalPrivilegedNesting: Boolean - Provides Dagger access to the executed command.
  insecureRootCapabilities: Boolean - Execute the command with all root capabilities. Like --privileged in Docker. DANGER: this grants the command full access to the host system. Only use when 1) you trust the command being executed and 2) you specifically need this level of access.
  expand: Boolean - Replace "${VAR}" or "$VAR" in the args according to the current environment variables defined in the container (e.g. "/$VAR/foo").
```

----------------------------------------

TITLE: Retrieve Key from Persisted Redis Service with Dagger
DESCRIPTION: Demonstrates how to retrieve data from a Redis service after its state has been recreated from a Dagger cache volume. This example retrieves the value of the key 'foo' using different Dagger command-line interfaces.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_88

LANGUAGE: shell
CODE:
```
dagger -c 'get foo'
```

LANGUAGE: shell
CODE:
```
get foo
```

LANGUAGE: shell
CODE:
```
dagger call get --key=foo
```

----------------------------------------

TITLE: Configure Dagger Environment Variables for Ollama
DESCRIPTION: These environment variables configure Dagger to connect to the Ollama service. OPENAI_BASE_URL specifies the endpoint of your Ollama service, and OPENAI_MODEL sets the default model to use. Replace YOUR-IP with the host's IP address and MODEL-NAME with your preferred model. The trailing slash in the URL is mandatory.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/configuration/llm.mdx#_snippet_11

LANGUAGE: plaintext
CODE:
```
OPENAI_BASE_URL=http://YOUR-IP:11434/v1/
OPENAI_MODEL=MODEL-NAME
```

LANGUAGE: shell
CODE:
```
OPENAI_BASE_URL=http://192.168.64.1:11434/v1/
OPENAI_MODEL=qwen2.5-coder:14b
```

----------------------------------------

TITLE: Output: Dagger Function Returning File
DESCRIPTION: This snippet displays the expected console output after successfully executing a Dagger Function that returns a `File` type. It includes metadata such as the file type, name, and size, confirming the build's success.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/return-values.mdx#_snippet_10

LANGUAGE: shell
CODE:
```
_type: File
name: out.zip
size: 13744
```

----------------------------------------

TITLE: Remove and verify file removal in a Dagger container
DESCRIPTION: This snippet demonstrates chaining multiple `Container.withExec()` calls to first remove the `/etc/os-release` file from a Wolfi container's filesystem, and then list the `/etc` directory to verify the removal. It showcases modifying a container's state and verifying changes within a single Dagger workflow.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/chaining.mdx#_snippet_2

LANGUAGE: shell
CODE:
```
dagger <<EOF
github.com/dagger/dagger/modules/wolfi@v0.16.2 |
  container |
  with-exec rm /etc/os-release |
  with-exec ls /etc |
  stdout
EOF
```

LANGUAGE: shell
CODE:
```
github.com/dagger/dagger/modules/wolfi@v0.16.2 |
  container |
  with-exec rm /etc/os-release |
  with-exec ls /etc |
  stdout
```

LANGUAGE: shell
CODE:
```
dagger -m github.com/dagger/dagger/modules/wolfi@v0.16.2 call \
  container \
  with-exec --args="rm","/etc/os-release" \
  with-exec --args="ls","/etc" \
  stdout
```

----------------------------------------

TITLE: Execute Dagger Function for Advanced Directory Operations with Custom Base Image
DESCRIPTION: This snippet shows how to execute a Dagger Function that performs similar directory operations as the previous example, but uses an `ubuntu` container image as the base and initializes the terminal with the `bash` shell. It includes commands for System shell, Dagger Shell, and Dagger CLI.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_95

LANGUAGE: shell
CODE:
```
dagger -c advanced-directory
```

LANGUAGE: shell
CODE:
```
advanced-directory
```

LANGUAGE: shell
CODE:
```
dagger call advanced-directory
```

----------------------------------------

TITLE: Configure Node.js Project Type to Module
DESCRIPTION: Updates the `package.json` file to set the project's 'type' field to 'module'. This is crucial for compatibility with the Dagger SDK, which exports its modules using the ES module syntax.
SOURCE: https://github.com/dagger/dagger/blob/main/sdk/typescript/README.md#_snippet_2

LANGUAGE: Shell
CODE:
```
npm pkg set type=module
```

----------------------------------------

TITLE: Run Dagger Operation to Get Kernel Info
DESCRIPTION: This Dagger query runs an operation that creates a container from the 'alpine' image, executes the 'uname -a' command inside it, and prints the standard output. This demonstrates a basic Dagger operation interacting with the deployed engine.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/ci/integrations/kubernetes.mdx#_snippet_7

LANGUAGE: shell
CODE:
```
dagger query <<EOF
{
    container {
        from(address:"alpine") {
            withExec(args: ["uname", "-a"]) { stdout }
        }
    }
}
EOF
```

----------------------------------------

TITLE: Standardize Dagger Python Test Function Signature
DESCRIPTION: This snippet illustrates a standardized test function signature for Dagger Python modules. It shows how to define an asynchronous test function within an `object_type` class, allowing for internal input generation, asynchronous task synchronization, and consistent error handling using exceptions within the test.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/module-tests.mdx#_snippet_6

LANGUAGE: Python
CODE:
```
@object_type
class Tests:
    @function
    async def your_test(self):
        # Your test here

        if false: # Your error condition here
            raise Exception("test failed")
```

----------------------------------------

TITLE: PHP Dagger: Ignoring Files and Directories in Directory Input
DESCRIPTION: This PHP code snippet illustrates the use of the `#[Ignore]` attribute on a `Directory` parameter within a Dagger function. It allows specifying patterns, similar to `.gitignore` syntax, to exclude certain files or directories (e.g., `vendor/`, `tests/`) from being included in the `Directory` object passed to the function.
SOURCE: https://github.com/dagger/dagger/blob/main/sdk/php/runtime/template/README.md#_snippet_15

LANGUAGE: php
CODE:
```
#[DaggerFunction]
public function myDaggerFunction(
    #[DefaultPath('.')]
    #[Ignore('vendor/', 'tests/')]
    Directory $dir,
): Container {
    // ...
}
```

----------------------------------------

TITLE: Dagger Env: Bind File Input
DESCRIPTION: Create or update a binding of type File in the environment. This method allows you to associate a File object with a given name and description within the environment.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Env.html#_snippet_19

LANGUAGE: APIDOC
CODE:
```
Method: Env withFileInput(string $name, File $value, string $description)
Description: Create or update a binding of type File in the environment
Parameters:
  $name (string)
  $value (File)
  $description (string)
Returns: Env
```

----------------------------------------

TITLE: Secret Type Definition
DESCRIPTION: Represents a reference to a secret value, providing a safer way to handle sensitive data. It includes properties like name, plaintext value, and URI for secure management.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/api/reference/index.html#_snippet_294

LANGUAGE: APIDOC
CODE:
```
Secret:
  id: SecretID! (A unique identifier for this Secret.)
  name: String! (The name of this secret.)
  plaintext: String! (The value of this secret.)
  uri: String! (The URI of this secret.)
```

----------------------------------------

TITLE: Container.stdout() API Reference
DESCRIPTION: Retrieves the buffered standard output stream of the last executed command within the Dagger Container. Returns an error if no command was executed.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Container.html#_snippet_59

LANGUAGE: APIDOC
CODE:
```
stdout(): string
  Description: The buffered standard output stream of the last executed command
  Returns an error if no command was executed
  Returns: string
```

----------------------------------------

TITLE: Build Multi-Architecture Image with Native Emulation using Dagger Functions
DESCRIPTION: This Dagger Function illustrates how to build a single multi-architecture image using native emulation, allowing it to run on different CPU architectures without explicit cross-compilation.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_42

LANGUAGE: Go
CODE:
```
file=./snippets/builds/multi-arch/go/main.go
```

LANGUAGE: Python
CODE:
```
file=./snippets/builds/multi-arch/python/main.py
```

LANGUAGE: TypeScript
CODE:
```
file=./snippets/builds/multi-arch/typescript/index.ts
```

----------------------------------------

TITLE: CLI: Copy and Modify Host Directory in Container
DESCRIPTION: Demonstrates how to copy a local host directory to '/src' in a Dagger container, add a file, and return the modified container using Dagger CLI commands.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_8

LANGUAGE: shell
CODE:
```
dagger -c 'copy-and-modify-directory ./myapp/'
```

LANGUAGE: shell
CODE:
```
copy-and-modify-directory ./myapp/
```

LANGUAGE: shell
CODE:
```
dagger call copy-and-modify-directory --source=./myapp/
```

----------------------------------------

TITLE: Build and Publish Docker Image with OCI Annotations using Dagger
DESCRIPTION: This snippet shows how to build and publish a Docker image while adding OpenContainer Initiative (OCI) annotations. Examples are provided for System shell, Dagger Shell, and Dagger CLI.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_49

LANGUAGE: shell
CODE:
```
dagger -c build
```

LANGUAGE: shell
CODE:
```
build
```

LANGUAGE: shell
CODE:
```
dagger call build
```

----------------------------------------

TITLE: Export Dagger Container as OCI Tarball
DESCRIPTION: This snippet illustrates how to export a container image produced by a Dagger Wolfi container builder function as an OCI tarball. The tarball is saved to a specified path on the host filesystem, useful for sharing or archiving container images.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/chaining.mdx#_snippet_10

LANGUAGE: System shell
CODE:
```
dagger -c 'github.com/dagger/dagger/modules/wolfi@v0.16.2 | container | export ./tarball.tar'
```

LANGUAGE: Dagger Shell
CODE:
```
github.com/dagger/dagger/modules/wolfi@v0.16.2 | container | export ./tarball.tar
```

----------------------------------------

TITLE: Dagger API: File Type Definition
DESCRIPTION: Defines the File object, representing a file within the Dagger engine. It provides methods to retrieve contents, digest, export to host, and modify file properties like name and timestamps.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/api/reference/index.html#_snippet_224

LANGUAGE: APIDOC
CODE:
```
File:
  Description: A file.
  Fields:
    contents: String!
      Description: Retrieves the contents of the file.
    digest: String!
      Description: Return the file's digest. The format of the digest is not guaranteed to be stable between releases of Dagger. It is guaranteed to be stable between invocations of the same Dagger engine.
      Arguments:
        excludeMetadata: Boolean
          Description: If true, exclude metadata from the digest.
    export: String!
      Description: Writes the file to a file path on the host.
      Arguments:
        path: String!
          Description: Location of the written directory (e.g., "output.txt").
        allowParentDirPath: Boolean
          Description: If allowParentDirPath is true, the path argument can be a directory path, in which case the file will be created in that directory.
    id: FileID!
      Description: A unique identifier for this File.
    name: String!
      Description: Retrieves the name of the file.
    size: Int!
      Description: Retrieves the size of the file, in bytes.
    sync: FileID!
      Description: Force evaluation in the engine.
    withName: File!
      Description: Retrieves this file with its name set to the given name.
      Arguments:
        name: String!
          Description: Name to set file to.
    withTimestamps: File!
      Description: Retrieves this file with its created/modified timestamps set to the given time.
      Arguments:
        timestamp: Int!
          Description: Timestamp to set dir/files in. Formatted in seconds following Unix epoch (e.g., 1672531199).
```

----------------------------------------

TITLE: GraphQL Query: Specialize two containers from a common base
DESCRIPTION: Illustrates how to create multiple specialized containers from a single base container. This example uses `withVariable` to set different environment variables and then executes a command to show the effect of these variables.
SOURCE: https://github.com/dagger/dagger/blob/main/core/schema/README.md#_snippet_4

LANGUAGE: graphql
CODE:
```
"""
Specialize two containers from a common base
"""
query twoContainers {
  container {
    from(address: "alpine") {
      debug: withVariable(name: "DEBUG", value: "1") {
        id
        exec(args: ["env"]) {
          stdout
        }
      }
      noDebug: withVariable(name: "DEBUG", value: "0") {
        id
        exec(args: ["env"]) {
          stdout
        }
      }
    }
  }
}
```

----------------------------------------

TITLE: APIDOC: sync
DESCRIPTION: Forces evaluation of the pipeline in the engine.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Container.html#_snippet_2

LANGUAGE: APIDOC
CODE:
```
Method: sync
  Signature: sync()
  Returns: Container
```

----------------------------------------

TITLE: Dagger GitRef Type Definition
DESCRIPTION: The GitRef type represents a reference within a Git repository, which can be a tag, a branch, or a specific commit hash. It is used to pinpoint a version of source code.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger.html#_snippet_4

LANGUAGE: APIDOC
CODE:
```
GitRef:
  description: A git ref (tag, branch, or commit).
```

----------------------------------------

TITLE: Standardize Dagger Go Test Function Signature
DESCRIPTION: This snippet illustrates a standardized test function signature for Dagger Go modules. It shows how to define a test function that takes a context and returns an error, allowing for internal input generation, asynchronous task synchronization, and consistent error handling within the test.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/module-tests.mdx#_snippet_5

LANGUAGE: Go
CODE:
```
func (m *Tests) YourTest(ctx context.Context) error {
	// Your test here

	if false { // Your error condition here
		return errors.New("test failed")
	}

	return nil
}
```

----------------------------------------

TITLE: Create and Manipulate Dagger Directory
DESCRIPTION: Example GraphQL query to create nested directories and a file within them, then query the entries of the directories and the contents of the file.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/api/reference/index.html#_snippet_10

LANGUAGE: GraphQL
CODE:
```
query {
  directory {
    withNewDirectory(path: "foo") {
      withNewDirectory(path: "foo/bar/baz") {
        withNewFile(path: "foo/bar/greeting", contents: "hello, world!\n") {
          foo: entries(path: "foo")
          bar: entries(path: "foo/bar")
          greeting: file(path: "foo/bar/greeting") {
            contents
          }
        }
      }
    }
  }
}
```

----------------------------------------

TITLE: Container API: Execute Command (PHP/APIDOC)
DESCRIPTION: Execute a command in the container, and return a new snapshot of the container state after execution.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Container.html#_snippet_70

LANGUAGE: APIDOC
CODE:
```
Container::withExec(array $args, bool|null $useEntrypoint = false, string|null $stdin = '', string|null $redirectStdout = '', string|null $redirectStderr = '', ReturnType|null $expect = null, bool|null $experimentalPrivilegedNesting = false, bool|null $insecureRootCapabilities = false, bool|null $expand = false, bool|null $noInit = false)
  Description: Execute a command in the container, and return a new snapshot of the container state after execution.
  Parameters:
    $args: array
    $useEntrypoint: bool|null (default: false)
    $stdin: string|null (default: '')
    $redirectStdout: string|null (default: '')
    $redirectStderr: string|null (default: '')
    $expect: ReturnType|null (default: null)
    $experimentalPrivilegedNesting: bool|null (default: false)
    $insecureRootCapabilities: bool|null (default: false)
    $expand: bool|null (default: false)
    $noInit: bool|null (default: false)
  Returns: Container
```

----------------------------------------

TITLE: Add Python Packages with Package Managers
DESCRIPTION: Commands to add Python packages using `uv` or `poetry`. For `uv pip` and `pip`, dependencies are added manually to `pyproject.toml` and then installed into the virtual environment.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/packages.mdx#_snippet_2

LANGUAGE: sh
CODE:
```
uv add requests
```

LANGUAGE: sh
CODE:
```
poetry add requests
```

LANGUAGE: toml
CODE:
```
[project]
dependencies = [
    "requirements>=2.32.3",
]
```

LANGUAGE: sh
CODE:
```
uv pip install -e ./sdk -e .
```

LANGUAGE: sh
CODE:
```
python -m pip install -e ./sdk -e .
```

----------------------------------------

TITLE: Create or Update GitRepository Input Binding
DESCRIPTION: Creates or updates a binding of type GitRepository in the environment. It requires the binding's name, the GitRepository value, and a description of its purpose.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/api/reference/index.html#_snippet_197

LANGUAGE: APIDOC
CODE:
```
withGitRepositoryInput(name: String!, value: GitRepositoryID!, description: String!): Env!
  description: Create or update a binding of type GitRepository in the environment
  Arguments:
    name: String! - The name of the binding
    value: GitRepositoryID! - The GitRepository value to assign to the binding
    description: String! - The purpose of the input
```

----------------------------------------

TITLE: Regenerate Dagger Module Directory with Vendored SDK
DESCRIPTION: Executes the `dagger develop` command to regenerate the module's `sdk` directory. This process vendors the Dagger SDK as a local library and updates the `tsconfig.json` file with new import paths, facilitating shared dependencies between the module and the Dagger Engine.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/configuration/modules.mdx#_snippet_12

LANGUAGE: shell
CODE:
```
dagger develop
```

----------------------------------------

TITLE: List arguments for a Dagger Function using help
DESCRIPTION: This example demonstrates how to use Dagger's context-sensitive help to display all optional and required arguments for a specific Dagger Function, like `scan-image` from the `trivy` module.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/clients-cli.mdx#_snippet_5

LANGUAGE: shell
CODE:
```
dagger -c 'github.com/jpadams/daggerverse/trivy@v0.5.0 | scan-image | .help'
```

LANGUAGE: shell
CODE:
```
github.com/jpadams/daggerverse/trivy@v0.5.0 | scan-image | .help
```

----------------------------------------

TITLE: Connect to Dagger and execute container commands (PHP)
DESCRIPTION: This snippet demonstrates how to connect to the Dagger engine, create a container from an Alpine image, install curl, fetch a URL, and capture its standard output. It then prints the first 300 characters of the output.
SOURCE: https://github.com/dagger/dagger/blob/main/sdk/php/README.md#_snippet_0

LANGUAGE: php
CODE:
```
$client = Dagger::connect();
$output = $client
    ->container()
    ->from('alpine')
    ->withExec(['apk', 'add', 'curl'])
    ->withExec(['curl', 'https://dagger.io'])
    ->stdout();

echo substr($output, 0, 300);
```

----------------------------------------

TITLE: Run Dagger Module Example with CLI
DESCRIPTION: Demonstrates how to execute an example function from the Dagger module using the Dagger CLI, showing the output.
SOURCE: https://github.com/dagger/dagger/blob/main/sdk/elixir/runtime/template/README.md#_snippet_0

LANGUAGE: Shell
CODE:
```
$ dagger call container-echo --string-arg=hello stdout
Hello
```

----------------------------------------

TITLE: Expected Output for Directory Return Dagger Function
DESCRIPTION: This snippet shows the expected output when the Dagger Function returning a 'Directory' is successfully executed. The output indicates that a 'Directory' type was returned, listing its entries, confirming the successful build and return of a 'just-in-time' directory.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/return-values.mdx#_snippet_7

LANGUAGE: shell
CODE:
```
_type: Directory
entries:
    - hello
```

----------------------------------------

TITLE: Dagger CLI: Common Parent Command Options
DESCRIPTION: Lists common command-line options inherited by Dagger subcommands, controlling debug logs, interactive mode, progress output, and verbosity. These options provide fine-grained control over Dagger's execution behavior and logging.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/reference/cli.mdx#_snippet_22

LANGUAGE: undefined
CODE:
```
undefined
```

----------------------------------------

TITLE: Override Dagger Python Module Base Image in pyproject.toml
DESCRIPTION: Shows how to specify an alternative base image for a Dagger Python module by adding a 'base-image' entry to the 'tool.dagger' section in pyproject.toml. This can be useful for adding system packages or environment variables.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/module-structure.mdx#_snippet_17

LANGUAGE: toml
CODE:
```
[tool.dagger]
base-image = "acme/python:3.11"
```

----------------------------------------

TITLE: Dagger: Use Secret from Environment Variable
DESCRIPTION: Demonstrates how to pass a secret to a Dagger function (e.g., github-api) by sourcing it from an environment variable using env://. This method allows Dagger to securely access sensitive information stored in the execution environment.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_51

LANGUAGE: shell
CODE:
```
dagger -c 'github-api env://GITHUB_API_TOKEN'
```

LANGUAGE: shell
CODE:
```
github-api env://GITHUB_API_TOKEN
```

LANGUAGE: shell
CODE:
```
dagger call github-api --token=env://GITHUB_API_TOKEN
```

----------------------------------------

TITLE: Export Dagger Container Image to Host Path
DESCRIPTION: This example demonstrates how to export a container image returned by a Dagger Function as an OCI tarball to a specified path on the host. The resulting tarball can then be loaded into Docker.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_80

LANGUAGE: shell
CODE:
```
dagger -c 'base | export /home/admin/mycontainer.tgz'
```

LANGUAGE: shell
CODE:
```
base | export /home/admin/mycontainer.tgz
```

LANGUAGE: shell
CODE:
```
dagger call base export --path=/home/admin/mycontainer.tgz
```

----------------------------------------

TITLE: Add Module Include Patterns
DESCRIPTION: Updates the module source by adding additional include patterns for files and directories from its context that are necessary for building the module. This ensures all required assets are included.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/ModuleSource.html#_snippet_43

LANGUAGE: APIDOC
CODE:
```
withIncludes(patterns: array): ModuleSource
  Description: Update the module source with additional include patterns for files+directories from its context that are required for building it
  Parameters:
    patterns: array
  Return Value: ModuleSource
```

----------------------------------------

TITLE: Configure Dagger TypeScript SDK for Bun Runtime
DESCRIPTION: Shows how to set the Dagger TypeScript SDK runtime to Bun in `package.json`. Includes an example of initializing a Bun project and Dagger module to enable automatic detection via `bun.lock` or `bun.lockb` files.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/configuration/modules.mdx#_snippet_2

LANGUAGE: json
CODE:
```
  "dagger": {
    "runtime": "bun"
  }
```

LANGUAGE: json
CODE:
```
  "dagger": {
    "runtime": "bun@1.0.11"
  }
```

LANGUAGE: shell
CODE:
```
bun init
bun install // to generate the bun.lock file
dagger init --sdk=typescript --name=example --source=.
```

----------------------------------------

TITLE: Dagger Env: Declare ModuleSource output
DESCRIPTION: Declares a desired ModuleSource output to be assigned in the Dagger environment. This method is used to specify a ModuleSource that will be produced as an output.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Env.html#_snippet_4

LANGUAGE: APIDOC
CODE:
```
Env::withModuleSourceOutput(name: string, description: string): Env
  name: The name of the output binding.
  description: A description of the output.
```

----------------------------------------

TITLE: Deploy Google Cloud Sample Application using Dagger CLI Function Call
DESCRIPTION: This example demonstrates calling a Dagger Function named `deploy` to deploy a Google Cloud sample application to Google Cloud Run. It requires updating project-name, service-location, image-address, service-port, and credential arguments with the correct values and filesystem path.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/ci/integrations/google-cloud-run.mdx#_snippet_4

LANGUAGE: shell
CODE:
```
dagger call deploy \
  --project-name=my-project \
  --service-location=us-central1 \
  --image-address=us-docker.pkg.dev/cloudrun/container/hello \
  --service-port=3000 \
  --credential=file://my-keyfile.json
```

----------------------------------------

TITLE: Dagger Shell: Interactive REPL Mode
DESCRIPTION: Shows how to use Dagger Shell in an interactive Read-Eval-Print Loop (REPL) mode. Users type `dagger` to enter this mode and then execute commands directly.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/features/shell.mdx#_snippet_5

LANGUAGE: shell
CODE:
```
container | from alpine | terminal
```

----------------------------------------

TITLE: Invoke Dagger Function with Host Unix Socket (Docker Client)
DESCRIPTION: These commands show how to grant a Dagger Function access to a host Unix socket, specifically the Docker daemon socket at /var/run/docker.sock. This enables the Dagger Function to execute Docker commands on the host.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/arguments.mdx#_snippet_27

LANGUAGE: shell
CODE:
```
dagger -c 'github.com/sipsma/daggerverse/docker-client@v0.0.1 /var/run/docker.sock | version'
```

LANGUAGE: shell
CODE:
```
github.com/sipsma/daggerverse/docker-client@v0.0.1 /var/run/docker.sock | version
```

LANGUAGE: shell
CODE:
```
dagger -m github.com/sipsma/daggerverse/docker-client@v0.0.1 call \
  --sock=/var/run/docker.sock version
```

----------------------------------------

TITLE: APIDOC: terminal
DESCRIPTION: Opens an interactive terminal for this container using its configured default terminal command if not overridden by args (or sh as a fallback default).
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Container.html#_snippet_3

LANGUAGE: APIDOC
CODE:
```
Method: terminal
  Signature: terminal(array|null $cmd = null, bool|null $experimentalPrivilegedNesting = false, bool|null $insecureRootCapabilities = false)
  Returns: void
  Parameters:
    cmd: array|null (default: null)
    experimentalPrivilegedNesting: bool|null (default: false)
    insecureRootCapabilities: bool|null (default: false)
```

----------------------------------------

TITLE: Dagger CLI: Develop Command Invocation
DESCRIPTION: Syntax for invoking the `dagger develop` command, which prepares a local Dagger module for development. This command ensures SDK installation, configuration, and file regeneration, and is idempotent.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/reference/cli.mdx#_snippet_11

LANGUAGE: CLI
CODE:
```
dagger develop [options]
```

----------------------------------------

TITLE: Call Dagger debug function to inspect directory
DESCRIPTION: Execute the 'debug' function to view the directory’s digest and top level entries. The digest is content addressed, so it changes if there are changes in the contents of the directory.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/fs-filters.mdx#_snippet_11

LANGUAGE: shell
CODE:
```
dagger -c 'debug .'
```

LANGUAGE: shell
CODE:
```
debug .
```

LANGUAGE: shell
CODE:
```
dagger call debug --source=.
```

----------------------------------------

TITLE: Python Dagger Function with No Return Value
DESCRIPTION: Demonstrates a Python Dagger function where no explicit value is returned, preventing 'string to Void' conversion errors. This pattern is suitable when the function's purpose is to perform an action without producing a direct output.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/arguments.mdx#_snippet_1

LANGUAGE: python
CODE:
```
@function
def hello(self):
    ...
    # no return
```

----------------------------------------

TITLE: Get Context-Sensitive Help in Dagger Shell
DESCRIPTION: Explains how to use the `.help` function in Dagger Shell to get assistance on available commands and options at any point in a workflow.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/quickstart/basics/index.mdx#_snippet_5

LANGUAGE: shell
CODE:
```
container | from alpine | .help
container | from alpine | .help with-directory
container | from alpine | .help with-exec
```

----------------------------------------

TITLE: Build Docker Image with Dagger from Remote Source and Different Dockerfile Context
DESCRIPTION: This example illustrates building a Docker image with Dagger where the source code is from one remote repository and the Dockerfile is located in a different remote repository. It includes commands for System shell, Dagger Shell, and Dagger CLI.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_48

LANGUAGE: shell
CODE:
```
dagger -c 'build https://github.com/dockersamples/python-flask-redis https://github.com/vimagick/dockerfiles#master:registry-cli/Dockerfile'
```

LANGUAGE: shell
CODE:
```
build https://github.com/dockersamples/python-flask-redis https://github.com/vimagick/dockerfiles#master:registry-cli/Dockerfile
```

LANGUAGE: shell
CODE:
```
dagger call \
  build --src="https://github.com/dockersamples/python-flask-redis" \
    --dockerfile=https://github.com/vimagick/dockerfiles#master:registry-cli/Dockerfile
```

----------------------------------------

TITLE: Copy Remote GitHub File to Dagger Container
DESCRIPTION: Provides an example of copying a file from a public GitHub repository directly into a Dagger container. This is useful for incorporating remote assets into container builds.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_22

LANGUAGE: shell
CODE:
```
dagger -c 'copy-file https://github.com/dagger/dagger.git#main:README.md'
```

LANGUAGE: shell
CODE:
```
copy-file https://github.com/dagger/dagger.git#main:README.md
```

LANGUAGE: shell
CODE:
```
dagger call copy-file --f=https://github.com/dagger/dagger.git#main:README.md
```

----------------------------------------

TITLE: Build and Load Container Image to Host Docker Engine (SDK)
DESCRIPTION: This Dagger Function example shows how to build a just-in-time container image and load it directly into the Docker Engine running on the host machine, using Dagger SDKs.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_74

LANGUAGE: go
CODE:
```
file=./snippets/load-image-host/go/main.go
```

LANGUAGE: python
CODE:
```
file=./snippets/load-image-host/python/main.py
```

LANGUAGE: typescript
CODE:
```
file=./snippets/load-image-host/typescript/index.ts
```

----------------------------------------

TITLE: Dagger Client Execution Exceptions
DESCRIPTION: Exceptions raised during the execution of Dagger client operations, including issues with query processing and general execution failures. These indicate problems encountered while running Dagger commands or queries.
SOURCE: https://github.com/dagger/dagger/blob/main/sdk/python/docs/exceptions.rst#_snippet_1

LANGUAGE: APIDOC
CODE:
```
class QueryError(DaggerError):
  # Raised when there is an issue with a Dagger query.

class ExecError(DaggerError):
  # Raised when an execution operation fails.
```

----------------------------------------

TITLE: Wait for Dagger Engine Pod to be Ready
DESCRIPTION: This command waits for the Dagger Engine pod, identified by its selector, to reach the 'Ready' condition within a 60-second timeout. This ensures the engine is fully operational before proceeding.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/ci/integrations/kubernetes.mdx#_snippet_3

LANGUAGE: shell
CODE:
```
kubectl wait --for condition=Ready --timeout=60s pod \
    --selector=name=dagger-dagger-helm-engine --namespace=dagger
```

----------------------------------------

TITLE: Create or Update GitRef Input Binding
DESCRIPTION: Creates or updates a binding of type GitRef in the environment. It requires the binding's name, the GitRef value, and a description of its purpose.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/api/reference/index.html#_snippet_195

LANGUAGE: APIDOC
CODE:
```
withGitRefInput(name: String!, value: GitRefID!, description: String!): Env!
  description: Create or update a binding of type GitRef in the environment
  Arguments:
    name: String! - The name of the binding
    value: GitRefID! - The GitRef value to assign to the binding
    description: String! - The purpose of the input
```

----------------------------------------

TITLE: Calling a Dagger Module with a Custom Constructor
DESCRIPTION: Examples of invoking a Dagger module with a custom constructor from different shell environments, passing a named argument.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/constructors.mdx#_snippet_0

LANGUAGE: shell
CODE:
```
dagger -c '. --name=Foo | message'
```

LANGUAGE: shell
CODE:
```
. --name=Foo | message
```

LANGUAGE: shell
CODE:
```
dagger call --name=Foo message
```

----------------------------------------

TITLE: Correct Dagger PHP List Return Value Specification with ReturnsListOfType
DESCRIPTION: This snippet demonstrates the correct method for specifying array subtypes for Dagger Function return values. The `#[ReturnsListOfType('int')]` attribute must be used to explicitly define the type of elements within the returned array.
SOURCE: https://github.com/dagger/dagger/blob/main/sdk/php/runtime/template/README.md#_snippet_13

LANGUAGE: php
CODE:
```
<?php

namespace DaggerModule;

use Dagger\Attribute\DaggerFunction;
use Dagger\Attribute\DaggerObject;
use Dagger\Attribute\Doc;
use Dagger\Attribute\ReturnsListOfType;

#[DaggerObject]
class Example
{
     #[DaggerFunction]
     #[Doc(('ReturnsListOfType attribute is supported'))]
     #[ReturnsListOfType('int')]
     public function myValidList(): array
     {
         // do something...
     }

     // ...
}
```

----------------------------------------

TITLE: Python Dagger Module main.py Other Object Imports
DESCRIPTION: Illustrates how main.py in a Python Dagger module should import other objects from their respective files to consolidate functionality. The provided example is incomplete in the source text.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/module-structure.mdx#_snippet_4

LANGUAGE: python
CODE:
```
pass
```

----------------------------------------

TITLE: Customize Dagger Secret Caching with Cache Key
DESCRIPTION: This example illustrates how to customize the caching behavior of secrets in Dagger by specifying a `cacheKey`. This allows operations to share layer cache entries even if the secret's plaintext value changes, which is useful for rotating secrets that are functionally equivalent.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_60

LANGUAGE: shell
CODE:
```
dagger -c 'github-api $(secret env://GITHUB_API_TOKEN --cache-key my-cache-key)'
```

LANGUAGE: shell
CODE:
```
github-api $(secret env://GITHUB_API_TOKEN --cache-key my-cache-key)
```

LANGUAGE: shell
CODE:
```
dagger call github-api --token=env://GITHUB_API_TOKEN?cacheKey=my-cache-key
```

----------------------------------------

TITLE: Export Dagger Container to Tarball
DESCRIPTION: This snippet demonstrates how to export a container built with a Dagger Function (e.g., Wolfi module) to a local tarball file using the `container export` command.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/chaining.mdx#_snippet_11

LANGUAGE: Dagger CLI
CODE:
```
dagger -m github.com/dagger/dagger/modules/wolfi@v0.16.2 call container export --path=./tarball.tar
```

----------------------------------------

TITLE: PHP Dagger Module with Multi-File Class Access
DESCRIPTION: Demonstrates how to structure a Dagger module in PHP, allowing the main `MyModule` class to access and return instances of other Dagger-enabled classes defined in separate files, such as `Test` and `Lint`.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/module-structure.mdx#_snippet_11

LANGUAGE: php
CODE:
```
// src/MyModule.php
<?php

declare(strict_types=1);

namespace DaggerModule;

use Dagger\Attribute\{DaggerObject, DaggerFunction};
use DaggerModule\Test; // in src/Test.php
use DaggerModule\Lint; // in src/Lint.php

use function Dagger\dag;

#[DaggerObject]
class MyModule
{
    #[DaggerFunction]
    public function test(): Test
    {
        return new Test();
    }

    #[DaggerFunction]
    public function lint(): Lint
    {
        return new Lint();
    }
}
```

----------------------------------------

TITLE: Container withoutDirectory
DESCRIPTION: Return a new container snapshot, with a directory removed from its filesystem
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/api/reference/index.html#_snippet_137

LANGUAGE: APIDOC
CODE:
```
withoutDirectory - Container!
  Arguments:
    path - String!
      Location of the directory to remove (e.g., ".github/").
    expand - Boolean
      Replace "${VAR}" or "$VAR" in the value of path according to the current environment variables defined in the container (e.g. "/$VAR/foo").
```

----------------------------------------

TITLE: Call Dagger Function: Create ZIP Archive
DESCRIPTION: Examples demonstrating how to invoke the Dagger Function that generates a ZIP archive. It shows usage with System shell, Dagger Shell, and Dagger CLI, passing a Git repository path as input.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/return-values.mdx#_snippet_9

LANGUAGE: shell
CODE:
```
dagger -c 'archiver https://github.com/dagger/dagger#main:./docs/current_docs/quickstart'
```

LANGUAGE: shell
CODE:
```
archiver https://github.com/dagger/dagger#main:./docs/current_docs/quickstart
```

LANGUAGE: shell
CODE:
```
dagger call archiver --src=https://github.com/dagger/dagger#main:./docs/current_docs/quickstart
```

----------------------------------------

TITLE: Inspect Dagger Functions in a Project
DESCRIPTION: This snippet shows how to navigate into a Daggerized project directory and list all available Dagger Functions, verifying the project's setup and the functions ready for use by the AI agent or CI/CD pipelines.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/quickstart/agent/inproject.mdx#_snippet_0

LANGUAGE: shell
CODE:
```
cd hello-dagger
dagger functions
```

----------------------------------------

TITLE: Check Dagger Function Help in Shell
DESCRIPTION: Use the Dagger Shell's `.help` command to view the documentation and usage instructions for a custom Dagger Function, such as `go-program`.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/quickstart/agent/index.mdx#_snippet_3

LANGUAGE: Shell
CODE:
```
.help go-program
```

----------------------------------------

TITLE: Dagger LLM: Append Prompt from File
DESCRIPTION: Appends the contents of a file to the LLM's context.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/LLM.html#_snippet_8

LANGUAGE: APIDOC
CODE:
```
withPromptFile(file: File): LLM
  Description: append the contents of a file to the llm context
  Parameters:
    file: File
  Return Value: LLM
```

----------------------------------------

TITLE: Dagger Container: Remove Secret Variable
DESCRIPTION: Retrieves this container minus the given environment variable containing the secret.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Container.html#_snippet_100

LANGUAGE: APIDOC
CODE:
```
Container withoutSecretVariable(string $name)
  Description: Retrieves this container minus the given environment variable containing the secret.
  Parameters:
    $name: string
  Returns: Container
```

----------------------------------------

TITLE: Dagger: Set Secret Value
DESCRIPTION: Sets a secret's plaintext value given a user-defined name and returns the secret object.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Client.html#_snippet_7

LANGUAGE: APIDOC
CODE:
```
setSecret(string $name, string $plaintext)
```

----------------------------------------

TITLE: Configure Composer for Dagger PHP Module Recognition
DESCRIPTION: This JSON snippet shows how to configure `composer.json` to include the Dagger PHP SDK as a local path dependency, allowing the IDE to recognize the `dagger/dagger` package for autocompletion and IntelliSense.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/ide-integration.mdx#_snippet_10

LANGUAGE: JSON
CODE:
```
"repositories": [
  {
    "type": "path",
    "url": "./sdk"
  }
],
"require": {
  "dagger/dagger": "*@dev"
}
```

----------------------------------------

TITLE: Default Dagger TypeScript Module package.json Structure
DESCRIPTION: Shows the initial package.json structure for a Dagger TypeScript module. By default, only TypeScript is a direct dependency, as the SDK is installed as a bundled local dependency.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/module-structure.mdx#_snippet_19

LANGUAGE: json
CODE:
```
{
  "dependencies": {
    "typescript": "^5.3.2"
  }
}
```

----------------------------------------

TITLE: Create symbolic link for Podman as Docker
DESCRIPTION: This command creates a symbolic link from the `podman` executable to `/usr/local/bin/docker`, allowing Dagger to use Podman as a drop-in replacement for Docker.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/ci/integrations/podman.mdx#_snippet_0

LANGUAGE: shell
CODE:
```
sudo ln -s $(which podman) /usr/local/bin/docker
```

----------------------------------------

TITLE: Submit Argo Workflow with Dagger Pipeline
DESCRIPTION: This command submits the `workflow.yaml` configuration to Argo Workflows, initiating the execution of a Dagger pipeline. The `--watch` argument provides real-time status updates of the workflow's progress.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/ci/integrations/argo-workflows.mdx#_snippet_0

LANGUAGE: Shell
CODE:
```
argo submit -n argo --watch ./workflow.yaml
```

----------------------------------------

TITLE: Configure Dagger Engine Default Garbage Collector Policy
DESCRIPTION: This snippet demonstrates how to adjust the default parameters for the Dagger Engine's garbage collector cache policy. Parameters like "maxUsedSpace", "reservedSpace", "minFreeSpace", and "sweepSize" control disk usage and collection behavior. Note that "sweepSize" is specific to "engine.json".
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/configuration/engine.mdx#_snippet_8

LANGUAGE: json
CODE:
```
{
  "gc": {
    "maxUsedSpace": "200GB",
    "reservedSpace": "10GB",
    "minFreeSpace": "20%",
    "sweepSize": "50%"
  }
}
```

LANGUAGE: toml
CODE:
```
[worker.oci]
maxUsedSpace = "200GB"
reservedSpace = "10GB"
minFreeSpace = "20%"
```

----------------------------------------

TITLE: Create and Configure Dagger Container
DESCRIPTION: Example GraphQL query to create a new scratch container and then pull an 'alpine' image, querying its default arguments, entrypoint, platform, and rootfs entries.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/api/reference/index.html#_snippet_3

LANGUAGE: GraphQL
CODE:
```
query {
  container {
    from(address: "alpine") {
      defaultArgs
      entrypoint
      platform
      rootfs {
        entries
      }
    }
  }
}
```

----------------------------------------

TITLE: List Dagger Functions in a module using help
DESCRIPTION: This example shows how to use Dagger's context-sensitive help to list all available Dagger Functions within a specified module, such as the `trivy` module from Daggerverse.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/clients-cli.mdx#_snippet_4

LANGUAGE: shell
CODE:
```
dagger -c '.help github.com/jpadams/daggerverse/trivy@v0.5.0'
```

LANGUAGE: shell
CODE:
```
.help github.com/jpadams/daggerverse/trivy@v0.5.0
```

LANGUAGE: shell
CODE:
```
dagger -m github.com/jpadams/daggerverse/trivy@v0.5.0 call --help
```

----------------------------------------

TITLE: API Documentation for LLM Response Retrieval
DESCRIPTION: Documents the `LLM.lastReply()` and `LLM.history()` API methods for obtaining responses from the LLM. `lastReply()` retrieves the most recent response, while `history()` provides the complete message history. Dagger handles LLM service rate limits with automatic retry and exponential backoff.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/llm.mdx#_snippet_2

LANGUAGE: APIDOC
CODE:
```
LLM:
  lastReply():
    description: Obtains the last reply from the LLM.
  history():
    description: Gets the complete message history from the LLM.
```

----------------------------------------

TITLE: Directory Method: withDirectory
DESCRIPTION: Returns a new directory snapshot with an existing directory copied into it. This method supports specifying include and exclude patterns for fine-grained control over copied artifacts.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/api/reference/index.html#_snippet_166

LANGUAGE: APIDOC
CODE:
```
Method: withDirectory - Directory!
  Arguments:
    path: String!
      Location of the written directory (e.g., "/src/").
    directory: DirectoryID!
      Identifier of the directory to copy.
    exclude: [String!]
      Exclude artifacts that match the given pattern (e.g., ["node_modules/", ".git*"]).
    include: [String!]
      Include only artifacts that match the given pattern (e.g., ["app/", "package.*"]).
```

----------------------------------------

TITLE: Configure Dagger Engine debug and trace logging in engine.toml
DESCRIPTION: These TOML snippets demonstrate how to enable or disable debug and trace logging for the Dagger Engine using the `engine.toml` configuration file. `debug = true` enables debug logging (default), `debug = false` disables it. Similarly, `trace = true` enables trace logging, and `trace = false` disables it.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/configuration/engine.mdx#_snippet_4

LANGUAGE: toml
CODE:
```
debug = true
```

LANGUAGE: toml
CODE:
```
debug = false
```

LANGUAGE: toml
CODE:
```
trace = true
```

LANGUAGE: toml
CODE:
```
trace = false
```

----------------------------------------

TITLE: Dagger: `Timeout` Class API
DESCRIPTION: Documents the `Timeout` class, which defines timeout settings for Dagger operations, allowing control over how long operations can run before being aborted.
SOURCE: https://github.com/dagger/dagger/blob/main/sdk/python/docs/connection.rst#_snippet_3

LANGUAGE: APIDOC
CODE:
```
class dagger.Timeout:
  Description: Defines timeout settings for Dagger operations.
```

----------------------------------------

TITLE: Define Dagger Agent Prompt File
DESCRIPTION: This markdown file defines the prompt for the Dagger agent, instructing it on its role as a developer for a Vue.js project, its assignment, and key constraints like analyzing the workspace, avoiding unnecessary changes, running tests, and completing the assignment until tests pass.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/quickstart/agent/inproject.mdx#_snippet_7

LANGUAGE: Markdown
CODE:
```
You are a developer on the HelloDagger Vue.js project.
You will be given an assignment and the tools to complete the assignment.
Your assignment is: $assignment

## Constraints
- Before writing code, analyze the Workspace to understand the project.
- Do not make unneccessary changes.
- Always run tests to validate your code changes.
- Do not stop until you have completed the assignment and the tests pass.
```

----------------------------------------

TITLE: Container API: Expose Port (PHP/APIDOC)
DESCRIPTION: Expose a network port, similar to EXPOSE in Dockerfile, but with healthcheck support. Exposed ports are used for health checks, introspection when running services, and for setting the EXPOSE OCI field when publishing the container.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Container.html#_snippet_71

LANGUAGE: APIDOC
CODE:
```
Container::withExposedPort(int $port, NetworkProtocol|null $protocol = null, string|null $description = null, bool|null $experimentalSkipHealthcheck = false)
  Description: Expose a network port. Like EXPOSE in Dockerfile (but with healthcheck support)

Exposed ports serve two purposes:

* For health checks and introspection, when running services
* For setting the EXPOSE OCI field when publishing the container
  Parameters:
    $port: int
    $protocol: NetworkProtocol|null (default: null)
    $description: string|null (default: null)
    $experimentalSkipHealthcheck: bool|null (default: false)
  Returns: Container
```

----------------------------------------

TITLE: List Files in Container from Saved State
DESCRIPTION: This GraphQL query demonstrates reusing a previously obtained container state ID. It initializes a container with the state identified by 'YOUR-ID-HERE', then executes the 'ls /tmp' command within that container to list its temporary directory contents, returning the standard output.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/internals.mdx#_snippet_6

LANGUAGE: GraphQL
CODE:
```
query {
  container(id: "YOUR-ID-HERE") {
    withExec(args: ["ls", "/tmp"]) {
      stdout
    }
  }
}
```

----------------------------------------

TITLE: Manually prune Dagger cache using default policy
DESCRIPTION: Triggers a cache prune operation that adheres to the rules defined by the engine's configured cache garbage collection policy, providing a policy-compliant cleanup.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/configuration/cache.mdx#_snippet_3

LANGUAGE: shell
CODE:
```
dagger core engine local-cache prune --use-default-policy
```

----------------------------------------

TITLE: Execute Python Dagger Test Workflow
DESCRIPTION: Run the Python test program using `dagger run uv run test.py`. This command executes the specified Python script within a Dagger session, displaying live progress as it tests the application against multiple Python versions concurrently.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/clients-sdk.mdx#_snippet_18

LANGUAGE: Shell
CODE:
```
dagger run uv run test.py
```

----------------------------------------

TITLE: Save Dagger Agent Output to Shell Variable
DESCRIPTION: Run the Dagger `develop` function with an assignment and capture its `Directory` output into a shell variable named `completed` for further processing.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/quickstart/agent/inproject.mdx#_snippet_12

LANGUAGE: Shell
CODE:
```
completed=$(develop "make the main page blue")
```

----------------------------------------

TITLE: Env.withSecretOutput API Method
DESCRIPTION: Declares a desired Secret output to be assigned in the environment.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/api/reference/index.html#_snippet_208

LANGUAGE: APIDOC
CODE:
```
Env.withSecretOutput(name: String!, description: String!) -> Env!
  name: The name of the binding
  description: A description of the desired value of the binding
```

----------------------------------------

TITLE: Document Dagger PHP Function Arguments
DESCRIPTION: This snippet demonstrates how to define arguments for Dagger Functions and how to add documentation to both functions and their arguments using the `#[Doc]` attribute. It shows examples with and without explicit `#[Argument]` and with `#[Doc]`.
SOURCE: https://github.com/dagger/dagger/blob/main/sdk/php/runtime/template/README.md#_snippet_9

LANGUAGE: php
CODE:
```
<?php

namespace DaggerModule;

use Dagger\Attribute\DaggerFunction;
use Dagger\Attribute\DaggerObject;
use Dagger\Attribute\Doc;

#[DaggerObject]
class Example
{
     //...

     #[DaggerFunction]
     public function myCoolDaggerFunction(
         string $value,
     ): string {
         // do something...
     }

     #[DaggerFunction]
     public function myEquallyCoolDaggerFunction(
         #[Argument]
         string $value,
     ): string {
         // do something...
     }

     #[DaggerFunction]
     #[Doc('documentation for function')]
     public function myWellDocumentedDaggerFunction(
         #[Doc('documentation for argument')]
         string $value,
     ): string {
         // do something...
     }

     // ...
}
```

----------------------------------------

TITLE: Anthropic LLM Provider Configuration
DESCRIPTION: Details the environment variables for configuring Dagger to use Anthropic LLMs, including the required API key and optional model selection.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/configuration/llm.mdx#_snippet_1

LANGUAGE: APIDOC
CODE:
```
ANTHROPIC_API_KEY: required
ANTHROPIC_MODEL: optional, defaults to "claude-3-5-sonnet-latest"
```

----------------------------------------

TITLE: Module void serve(bool|null $includeDependencies)
DESCRIPTION: Serve a module's API in the current session.

Note: this can only be called once per session. In the future, it could return a stream or service to remove the side effect.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Module.html#_snippet_2

LANGUAGE: APIDOC
CODE:
```
serve():
  description: Serve a module's API in the current session.\n\nNote: this can only be called once per session. In the future, it could return a stream or service to remove the side effect.
  parameters:
    - name: "$includeDependencies"
      type: "bool|null"
      description: ""
  return_value: "void"
```

----------------------------------------

TITLE: Execute Dagger Matrix Build from Shell
DESCRIPTION: This example demonstrates how to execute a Dagger matrix build from different shell environments, exporting the resulting binaries to a specified local directory. It shows commands for System shell, Dagger Shell, and Dagger CLI.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_40

LANGUAGE: System shell
CODE:
```
dagger -c 'build https://github.com/golang/example#master:hello | export /tmp/matrix-builds'
```

LANGUAGE: Dagger Shell
CODE:
```
build https://github.com/golang/example#master:hello | export /tmp/matrix-builds
```

LANGUAGE: Dagger CLI
CODE:
```
dagger call \\
  build --src="https://github.com/golang/example#master:hello" \\
  export --path=/tmp/matrix-builds
```

----------------------------------------

TITLE: Dagger CLI: Initialize New Python SDK Module Example
DESCRIPTION: An example demonstrating how to initialize a new Dagger module with the Python SDK installed. This command simplifies setting up a project with a specific SDK from the start.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/reference/cli.mdx#_snippet_16

LANGUAGE: bash
CODE:
```
dagger init --sdk=python
```

----------------------------------------

TITLE: Dagger Env: Create or update Module input
DESCRIPTION: Creates or updates a binding of type Module in the Dagger environment. This method allows you to define a Module as an input to your environment.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Env.html#_snippet_1

LANGUAGE: APIDOC
CODE:
```
Env::withModuleInput(name: string, value: Module, description: string): Env
  name: The name of the input binding.
  value: The Module object to bind.
  description: A description of the input.
```

----------------------------------------

TITLE: Container.terminal() API Reference
DESCRIPTION: Opens an interactive terminal for this container, using its configured default terminal command or 'sh' as a fallback.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Container.html#_snippet_61

LANGUAGE: APIDOC
CODE:
```
terminal(cmd: array|null = null, experimentalPrivilegedNesting: bool|null = false, insecureRootCapabilities: bool|null = false): Container
  Description: Opens an interactive terminal for this container using its configured default terminal command if not overridden by args (or sh as a fallback default).
  Parameters:
    cmd: array|null
    experimentalPrivilegedNesting: bool|null
    insecureRootCapabilities: bool|null
  Returns: Container
```

----------------------------------------

TITLE: Example Dagger Python SDK Debug Output
DESCRIPTION: This snippet shows an example of the verbose debug output generated when a Dagger Python SDK function is executed with debug logging enabled. It highlights the type of information available, such as function signatures, input arguments, and serialization/deserialization details, aiding in understanding the execution flow.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/troubleshooting.mdx#_snippet_8

LANGUAGE: text
CODE:
```
  ✔ connect 0.1s
✔ Debug.echo(msg: "hello"): String! 0.9s
┃ [DEBUG] dagger.mod._resolver: func => <Signature (msg: str) -> str>
┃ [DEBUG] dagger.mod._resolver: input args => {'msg': 'hello'}
┃ [DEBUG] dagger.mod._resolver: structured args => {'msg': 'hello'}
┃ [DEBUG] dagger.mod._module: result => 'hello'
┃ [DEBUG] dagger.mod._module: output => '"hello"'
┃ [DEBUG] dagger.client._session: Closing client session to GraphQL server

hello
```

----------------------------------------

TITLE: Configure tsconfig.json for Bundled Dagger SDK
DESCRIPTION: This JSON snippet shows how 'paths' are configured in tsconfig.json to correctly map imports for the bundled Dagger SDK from the 'sdk' directory, ensuring better performance and compatibility.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/configuration/modules.mdx#_snippet_10

LANGUAGE: json
CODE:
```
{
    "paths": {
      "@dagger.io/dagger": ["./sdk/index.ts"],
      "@dagger.io/dagger/telemetry": ["./sdk/telemetry.ts"]
    }
}
```

----------------------------------------

TITLE: Python Dagger Module __init__.py Main Object Import
DESCRIPTION: Example of __init__.py in a Python Dagger module, demonstrating how to import the main module object from main.py to make it accessible as the module's public interface.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/module-structure.mdx#_snippet_3

LANGUAGE: python
CODE:
```
# src/my_module/__init__.py
"""My very own Dagger module"""
from .main import MyModule as MyModule
```

----------------------------------------

TITLE: Set Vault Connection Environment Variables
DESCRIPTION: Sets the necessary environment variables (VAULT_ADDR, VAULT_TOKEN, VAULT_APPROLE_ROLE_ID) for Dagger to connect and authenticate with a Vault server. These variables configure the Vault client for secure access.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_56

LANGUAGE: shell
CODE:
```
export VAULT_ADDR="https://127.0.0.1:8200"
export VAULT_TOKEN="gue55me7"
export VAULT_APPROLE_ROLE_ID="roleid-xxx-yyy-zzz"
```

----------------------------------------

TITLE: APIDOC: host API Definition
DESCRIPTION: Defines the `host` query for interacting with the host environment. It provides capabilities to read directories, access environment variables, and write files.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/api/reference/index.html#_snippet_20

LANGUAGE: APIDOC
CODE:
```
host:
  Description: Queries the host environment.
  Type: Host!
```

----------------------------------------

TITLE: Configure Dagger TypeScript SDK for Deno Runtime
DESCRIPTION: Explains how Dagger automatically detects and configures Deno as the runtime when a `deno.json` file is present. Provides an example of initializing a Deno project and Dagger module.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/configuration/modules.mdx#_snippet_3

LANGUAGE: shell
CODE:
```
deno init
dagger init --sdk=typescript --name=example --source=.
```

----------------------------------------

TITLE: Directory Method: withNewFile
DESCRIPTION: Returns a new directory snapshot with a new file added at the specified path. The contents and permissions of the new file can be defined.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/api/reference/index.html#_snippet_170

LANGUAGE: APIDOC
CODE:
```
Method: withNewFile - Directory!
  Arguments:
    path: String!
      Path of the new file. Example: "foo/bar.txt"
    contents: String!
      Contents of the new file. Example: "Hello world!"
    permissions: Int
      Permissions of the new file. Example: 0600
```

----------------------------------------

TITLE: Configure Poetry-core for Single File Dagger Module (TOML)
DESCRIPTION: This `pyproject.toml` configuration snippet sets up Poetry-core as the build backend for a Dagger module. It defines the required build system and specifies `poetry.core.masonry.api` as the build backend, suitable for single-file or standard Poetry projects.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/module-structure.mdx#_snippet_7

LANGUAGE: toml
CODE:
```
[build-system]
requires = ["poetry-core>=1.0.0"]
build-backend = "poetry.core.masonry.api"
```

----------------------------------------

TITLE: Retrieve Dagger Secret Plaintext with GraphQL
DESCRIPTION: This GraphQL query demonstrates how to retrieve the plaintext value of a Dagger secret by providing its ID. The `plaintext` field is then accessed to get the secret's content.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/api/reference/index.html#_snippet_67

LANGUAGE: GraphQL
CODE:
```
query {
  secret(id: "eyJob3N0X2VudiI6IkhPTUUifQ==") {
    plaintext
  }
}
```

----------------------------------------

TITLE: Java Dagger Module File Structure
DESCRIPTION: This snippet outlines the typical directory and file layout for a Dagger module developed in Java. It details the functions of dagger.json for module configuration, pom.xml for dependency management, src/main/java/... for the module's source code, and target for generated Java classes.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/clients-sdk.mdx#_snippet_6

LANGUAGE: Java
CODE:
```
.
├── LICENSE
├── dagger.json
├── pom.xml
├── src
│   └── main
│       └── java
│           └── io
│               └── dagger
│                   └── modules
│                       └── mymodule
│                           ├── MyModule.java
│                           └── package-info.java
└── target

9 directories, 5 files
```

----------------------------------------

TITLE: AbstractClient: Query Leaf Node
DESCRIPTION: Queries a specific leaf node within a Dagger Query and returns its value, which can be a scalar or array.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Client.html#_snippet_13

LANGUAGE: APIDOC
CODE:
```
AbstractClient:
  queryLeaf(Query $query, string $leafKey): null|array|string|int|float|bool
    No description
    Parameters:
      $query (Query)
      $leafKey (string)
    Returns: null|array|string|int|float|bool
```

----------------------------------------

TITLE: AbstractObject Query Leaf Method
DESCRIPTION: Queries a leaf node within the object's structure.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/ModuleSource.html#_snippet_12

LANGUAGE: APIDOC
CODE:
```
protected queryLeaf(QueryBuilder $leafQueryBuilder, string $leafKey)
  leafQueryBuilder: QueryBuilder
  leafKey: string
Returns: null|array|string|int|float|bool
```

----------------------------------------

TITLE: API: asService method (PHP)
DESCRIPTION: Converts the current container instance into a Dagger Service. It's crucial to configure any exposed ports before this conversion.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Container.html#_snippet_34

LANGUAGE: APIDOC
CODE:
```
Method: Service asService(array|null $args = null, bool|null $useEntrypoint = false, bool|null $experimentalPrivilegedNesting = false, bool|null $insecureRootCapabilities = false, bool|null $expand = false, bool|null $noInit = false)
Description: Turn the container into a Service.
Be sure to set any exposed ports before this conversion.
Parameters:
  $args: array|null
  $useEntrypoint: bool|null
  $experimentalPrivilegedNesting: bool|null
  $insecureRootCapabilities: bool|null
  $expand: bool|null
  $noInit: bool|null
Return Value: Service
```

----------------------------------------

TITLE: Call Dagger Function with Overridden Path Argument
DESCRIPTION: Demonstrates how to call a Dagger Function and override its module-wide default path by providing a specific constructor argument. The example uses /src/myapp as the new directory path.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_37

LANGUAGE: shell
CODE:
```
dagger -c 'my-module --source $(host | directory /src/myapp) | foo'
```

LANGUAGE: shell
CODE:
```
my-module --source $(host | directory /src/myapp) | foo
```

LANGUAGE: shell
CODE:
```
dagger call --source=/src/myapp foo
```

----------------------------------------

TITLE: List Dagger Functions
DESCRIPTION: Executes the `dagger functions` command to display all available functions within the current Dagger module, useful for verifying newly added functions.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/quickstart/agent/inproject.mdx#_snippet_20

LANGUAGE: shell
CODE:
```
dagger functions
```

----------------------------------------

TITLE: Open Dagger directory in an interactive terminal
DESCRIPTION: Pipe the output of the 'debug' function to 'terminal' to open an interactive terminal session, enabling direct filesystem inspection.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/fs-filters.mdx#_snippet_13

LANGUAGE: shell
CODE:
```
dagger -c 'debug . | terminal'
```

LANGUAGE: shell
CODE:
```
debug . | terminal
```

LANGUAGE: shell
CODE:
```
dagger call debug --source=. terminal
```

----------------------------------------

TITLE: Dagger CLI: Print Version and Check Updates
DESCRIPTION: The `dagger version` command displays the current Dagger CLI version. It includes an option to check for available updates.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/reference/cli.mdx#_snippet_26

LANGUAGE: CLI
CODE:
```
dagger version
```

LANGUAGE: APIDOC
CODE:
```
Options:
  --check: Check for updates
```

----------------------------------------

TITLE: Map NGINX Service Port to Custom Host Port with Dagger
DESCRIPTION: This example shows how to start a Dagger service and map a specific container port (NGINX port 80) to a different host port (8080) using the additional `--ports` argument with `Service.up()`. This provides flexibility in port assignments for services exposed on the host.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/chaining.mdx#_snippet_18

LANGUAGE: shell
CODE:
```
dagger -c 'github.com/kpenfound/dagger-modules/nginx@v0.1.0 | container | as-service | up --ports=8080:80'
```

LANGUAGE: shell
CODE:
```
github.com/kpenfound/dagger-modules/nginx@v0.1.0 | container | as-service | up --ports=8080:80
```

LANGUAGE: shell
CODE:
```
dagger -m github.com/dagger/dagger/modules/wolfi@v0.16.2 call container as-service up --ports=8080:80
```

----------------------------------------

TITLE: Export Dagger Linter Report File
DESCRIPTION: This example demonstrates exporting a JSON report file generated by a Dagger `ruff` linter function to a temporary path on the host. It showcases exporting non-build related files produced by Dagger modules.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/chaining.mdx#_snippet_9

LANGUAGE: System shell
CODE:
```
dagger <<EOF
github.com/dagger/dagger/modules/ruff |
  lint https://github.com/dagger/dagger |
  report |
  export /tmp/report.json
EOF
```

LANGUAGE: Dagger Shell
CODE:
```
github.com/dagger/dagger/modules/ruff |
  lint https://github.com/dagger/dagger |
  report |
  export /tmp/report.json
```

LANGUAGE: Dagger CLI
CODE:
```
dagger -m github.com/dagger/dagger/modules/ruff call \
  lint --source https://github.com/dagger/dagger \
  report \
  export --path=/tmp/report.json
```

----------------------------------------

TITLE: Dagger Module Dependency Entry in dagger.json
DESCRIPTION: Illustrates how a module dependency is recorded in the `dagger.json` configuration file after being installed, showing its name and source.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/module-dependencies.mdx#_snippet_1

LANGUAGE: json
CODE:
```
...
"dependencies": [
  {
    "name": "hello",
    "source": "github.com/shykes/daggerverse/hello@54d86c6002d954167796e41886a47c47d95a626d"
  }
]
```

----------------------------------------

TITLE: Create Dagger Go Example Module with Greeter Function
DESCRIPTION: This snippet demonstrates how to set up a Dagger Go example module, including directory creation and initialization, followed by adding a `GreeterHello` function. This function calls a `Greeter` module to get a greeting and handles potential errors, showcasing a basic Dagger module interaction.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/module-tests.mdx#_snippet_2

LANGUAGE: Bash
CODE:
```
mkdir -p examples/go
cd examples/go
dagger init --name=examples/go --sdk=go --source=.
dagger install ../..
```

LANGUAGE: Go
CODE:
```
func (m *Examples) GreeterHello(ctx context.Context) error {
	greeting, err := dag.Greeter().Hello(ctx, "World")
	if err != nil {
		return err
	}

	// Do something with the greeting
	_ = greeting

	return nil
}
```

----------------------------------------

TITLE: Dagger CLI: `config` Subcommand Examples
DESCRIPTION: Provides practical examples demonstrating how to use the `dagger config` subcommand to view the configuration of a Dagger module, whether it's a local directory or a remote Git repository.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/reference/cli.mdx#_snippet_6

LANGUAGE: bash
CODE:
```
dagger config -m /path/to/some/dir
dagger config -m github.com/dagger/hello-dagger
```

----------------------------------------

TITLE: Verify LLM Provider Model Configuration
DESCRIPTION: Confirm that your Large Language Model (LLM) provider is correctly configured within Dagger by checking the active model using the `llm | model` command in Dagger Shell.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/quickstart/agent/index.mdx#_snippet_4

LANGUAGE: Shell
CODE:
```
llm | model
```

----------------------------------------

TITLE: Dagger/Directory
DESCRIPTION: Represents a directory within the Dagger environment. This class provides methods for managing directory contents, such as reading, writing, and manipulating files and subdirectories.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/classes.html#_snippet_36

LANGUAGE: APIDOC
CODE:
```
Directory: A directory.
```

----------------------------------------

TITLE: Python Example: Dynamic GraphQL Query Building
DESCRIPTION: Illustrates how to programmatically construct GraphQL queries using Python's gql library's DSL (Domain Specific Language) module. This method offers more structure than raw strings but still involves string-based field names.
SOURCE: https://github.com/dagger/dagger/blob/main/sdk/CONTRIBUTING.md#_snippet_4

LANGUAGE: python
CODE:
```
ds = DSLSchema(session.client.schema)
query = dsl_gql(
    DSLQuery(
        ds.Query.container.select(
            getattr(ds.Container, "from")(address="python").select(
                ds.Container.with_exec(args=["python", "-V"]).select(
                    ds.Container.stdout
                )
            )
        )
))
result = session.execute(query)
print(result['container']['from']['withExec']['stdout'])
```

----------------------------------------

TITLE: Initialize Dagger Go Module and Install Google Cloud Run Dependency
DESCRIPTION: Commands to create a new Dagger module with the Go SDK and install the `google-cloud-run` Dagger module as a dependency. This sets up the project to call the module from Go code.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/ci/integrations/google-cloud-run.mdx#_snippet_1

LANGUAGE: shell
CODE:
```
dagger init --name=my-module --sdk=go --source=./dagger
```

LANGUAGE: shell
CODE:
```
dagger install github.com/vvaswani/daggerverse/google-cloud-run@v0.1.5
```

----------------------------------------

TITLE: Check Available Dagger Module Functions
DESCRIPTION: Command to list the functions available within a Dagger module. This helps discover callable methods, such as 'echo' and 'grep-dir', which are typically defined in `src/Example.php`.
SOURCE: https://github.com/dagger/dagger/blob/main/sdk/php/runtime/template/README.md#_snippet_2

LANGUAGE: text
CODE:
```
dagger functions -m <path-to-module>
```

----------------------------------------

TITLE: List available Dagger development tasks
DESCRIPTION: Run this shell command to list all available development tasks defined within the Dagger module located in the `./dev` directory. This helps developers discover and utilize predefined build and test routines.
SOURCE: https://github.com/dagger/dagger/blob/main/sdk/python/README.md#_snippet_5

LANGUAGE: shell
CODE:
```
dagger call -m dev
```

----------------------------------------

TITLE: Dagger API: Function Type Definition
DESCRIPTION: Defines the Function object, representing a resolver provided by a Dagger Module. Functions evaluate against a parent object and accept named arguments.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/api/reference/index.html#_snippet_226

LANGUAGE: APIDOC
CODE:
```
Function:
  Description: Function represents a resolver provided by a Module. A function always evaluates against a parent object and is given a set of named arguments.
```

----------------------------------------

TITLE: Dagger Env: Declare Module Output
DESCRIPTION: Declare a desired Module output to be assigned in the environment. This method specifies a named Module output that the environment is expected to produce.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Env.html#_snippet_30

LANGUAGE: APIDOC
CODE:
```
Method: Env withModuleOutput(string $name, string $description)
Description: Declare a desired Module output to be assigned in the environment
Parameters:
  $name (string)
  $description (string)
Returns: Env
```

----------------------------------------

TITLE: Create and Export Dagger File
DESCRIPTION: Example GraphQL query to retrieve the contents of a Dagger file by its ID and export it to a specified path.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/api/reference/index.html#_snippet_15

LANGUAGE: GraphQL
CODE:
```
query {
  file(id: "eyJsbGIiOnsiZGVmIjpbIklqWVNOQWovLy8vLy8vLy8vLzhCRVAvLy8vLy8vLy8vL3dFcUhBb0VMMlp2YnhDa0F4b0dTR1ZzYkc4aEtQLy8vLy8vLy8vLy93RlNBRm9BIiwiQ2trS1IzTm9ZVEkxTmpwak1EQTVPV1U1TURrNFpEVmlObUkyWVdWaFpXWXpObVpsTnpsaU9UUTVOVEF4TnpoalptRmpPRGxsWVdKbE5XRmtZbUprTkdZeFptWXdNV0l3TkdWbSJdLCJtZXRhZGF0YSI6eyJzaGEyNTY6NWNjOGQ1M2VkZTRjYzUyODQ0OTIyYWFhZDlhYjIzMzc3MzY3NWMwMDJjOTM5NGZhYTk0OTg1OTZmNGFjMWRiNiI6eyJjYXBzIjp7ImNvbnN0cmFpbnRzIjp0cnVlLCJwbGF0Zm9ybSI6dHJ1ZX19LCJzaGEyNTY6YzAwOTllOTA5OGQ1YjZiNmFlYWVmMzZmZTc5Yjk0OTUwMTc4Y2ZhYzg5ZWFiZTVhZGJiZDRmMWZmMDFiMDRlZiI6eyJjYXBzIjp7ImZpbGUuYmFzZSI6dHJ1ZX19fSwiU291cmNlIjp7ImxvY2F0aW9ucyI6eyJzaGEyNTY6YzAwOTllOTA5OGQ1YjZiNmFlYWVmMzZmZTc5Yjk0OTUwMTc4Y2ZhYzg5ZWFiZTVhZGJiZDRmMWZmMDFiMDRlZiI6e319fX0sImZpbGUiOiJmb28iLCJwbGF0Zm9ybSI6eyJhcmNoaXRlY3R1cmUiOiIiLCJvcyI6IiJ9fQ==") {
    contents
    export(path: "greeting")
  }
}
```

----------------------------------------

TITLE: Enable Debug Logging for Dagger Python SDK
DESCRIPTION: This Python code demonstrates how to configure the Dagger Python SDK to output detailed debug logs using the standard Python logging module. It includes a simple Dagger module example to illustrate where to place the logging configuration.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/troubleshooting.mdx#_snippet_7

LANGUAGE: python
CODE:
```
import logging

from dagger import function, object_type
from dagger.log import configure_logging

configure_logging(logging.DEBUG)


@object_type
class MyModule:
    @function
    def echo(self, msg: str) -> str:
        return msg
```

----------------------------------------

TITLE: Dagger Service Type API Reference
DESCRIPTION: The `Service` type represents a content-addressed service providing TCP connectivity. It allows retrieving endpoints, hostnames, ports, and creating tunnels for network access.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/types.mdx#_snippet_8

LANGUAGE: APIDOC
CODE:
```
Service Type:
  Description: Represents a content-addressed service providing TCP connectivity.
  Fields:
    endpoint: Returns a URL or host:port pair to reach the service
    hostname: Returns a hostname to reach the service
    ports: Returns the list of ports provided by the service
    up: Creates a tunnel that forwards traffic from the caller's network to the service
```

----------------------------------------

TITLE: Install Node.js Dependencies
DESCRIPTION: Installs all required Node.js packages for the React application and Dagger build scripts using npm.
SOURCE: https://github.com/dagger/dagger/blob/main/sdk/rust/crates/dagger-sdk/examples/test-the-application/app/README.md#_snippet_0

LANGUAGE: Shell
CODE:
```
npm install
```

----------------------------------------

TITLE: Dagger Env: Create or update String input
DESCRIPTION: Creates or updates an input value of type string in the Dagger environment. This method allows you to define a string as an input to your environment.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Env.html#_snippet_11

LANGUAGE: APIDOC
CODE:
```
Env::withStringInput(name: string, value: string, description: string): Env
  name: The name of the input binding.
  value: The string value to bind.
  description: A description of the input.
```

----------------------------------------

TITLE: Execute Dagger Rust Application
DESCRIPTION: After writing your Dagger Rust application, use this command to compile and run it like any other Rust program.
SOURCE: https://github.com/dagger/dagger/blob/main/sdk/rust/README.md#_snippet_3

LANGUAGE: bash
CODE:
```
cargo run
```

----------------------------------------

TITLE: Dagger CLI: Get Help for Module Function
DESCRIPTION: This command uses the Dagger CLI to call the 'scan-image' function from the 'github.com/jpadams/daggerverse/trivy@v0.5.0' module and displays its help documentation. It's useful for understanding the available parameters and usage of a module's function.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/clients-cli.mdx#_snippet_6

LANGUAGE: shell
CODE:
```
dagger -m github.com/jpadams/daggerverse/trivy@v0.5.0 call scan-image --help
```

----------------------------------------

TITLE: Export Dagger Build Directory with Wipe Option
DESCRIPTION: This example illustrates exporting a Dagger build directory to the host, using the `--wipe` argument. This option ensures that the target host directory exactly matches the exported directory, deleting and replacing any existing files as needed.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/chaining.mdx#_snippet_7

LANGUAGE: System shell
CODE:
```
dagger <<EOF
github.com/kpenfound/dagger-modules/golang@v0.2.1 |
  build ./cmd/dagger --source=https://github.com/dagger/dagger |
  export ./my-build --wipe
EOF
```

LANGUAGE: Dagger Shell
CODE:
```
github.com/kpenfound/dagger-modules/golang@v0.2.1 |
  build ./cmd/dagger --source=https://github.com/dagger/dagger |
  export ./my-build --wipe
```

LANGUAGE: Dagger CLI
CODE:
```
dagger -m github.com/kpenfound/dagger-modules/golang@v0.2.1 call \
  build --source=https://github.com/dagger/dagger --args=./cmd/dagger \
  export --path=./my-build --wipe
```

----------------------------------------

TITLE: Query Dagger Secret Plaintext (GraphQL)
DESCRIPTION: This GraphQL query retrieves the plaintext value of a secret identified by its ID. The secret ID is a base64-encoded string representing the secret's identifier within Dagger. The 'plaintext' field is used to access the decrypted value.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/docs-graphql/data/examples/queries/secret/gql.md#_snippet_0

LANGUAGE: GraphQL
CODE:
```
query {
  secret(id: "eyJob3N0X2VudiI6IkhPTUUifQ==") {
    plaintext
  }
}
```

----------------------------------------

TITLE: Dagger\Host::file Method
DESCRIPTION: Accesses a file on the host machine, with an option to bypass cache.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Host.html#_snippet_4

LANGUAGE: APIDOC
CODE:
```
file(string $path, bool|null $noCache = false)
  Description: Accesses a file on the host.
  Parameters:
    $path: string
    $noCache: bool|null (default: false)
  Return Value: Dagger\File
```

----------------------------------------

TITLE: Configure Dagger to use Remote Engine on Fly.io
DESCRIPTION: Exports an environment variable to direct Dagger function calls to the remote Dagger Engine running on Fly.io. This command is typically provided as output after successfully deploying the runner on Fly.io.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/configuration/custom-runner.mdx#_snippet_3

LANGUAGE: shell
CODE:
```
export _EXPERIMENTAL_DAGGER_RUNNER_HOST=tcp://dagger-v0-14-0-smart-gerhard-2024-12-06.internal:2345
```

----------------------------------------

TITLE: Authenticate Dagger CLI for Dagger Cloud Login
DESCRIPTION: This command initiates the interactive authentication flow for the Dagger CLI to connect with Dagger Cloud. It opens a browser window for user verification and displays a unique confirmation code that needs to be matched in the web interface to complete the login process.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/configuration/cloud.mdx#_snippet_0

LANGUAGE: shell
CODE:
```
$ dagger login
Browser opened to: https://auth.dagger.cloud/activate?user_code=XXXX-YYYY
Confirmation code: XXXX-YYYY
```

----------------------------------------

TITLE: Dagger File Type API Reference
DESCRIPTION: The `File` type represents a single file within the Dagger environment. It provides methods to access its contents and export it to the host filesystem.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/types.mdx#_snippet_5

LANGUAGE: APIDOC
CODE:
```
File Type:
  Description: Represents a single file.
  Fields:
    contents: Returns the contents of the file
    export: Writes the file to a path on the host
```

----------------------------------------

TITLE: Install Dagger Elixir SDK
DESCRIPTION: Adds the Dagger Elixir SDK as a dependency in your `mix.exs` file, fetching it from the Dagger GitHub repository.
SOURCE: https://github.com/dagger/dagger/blob/main/sdk/elixir/README.md#_snippet_0

LANGUAGE: Elixir
CODE:
```
def deps do
  [
    {:dagger, github: "dagger/dagger", sparse: "sdk/elixir"}
  ]
end
```

----------------------------------------

TITLE: Authenticate Dagger CLI with Dagger Cloud
DESCRIPTION: This command initiates the Dagger Cloud authentication process, opening a browser link for device verification. It connects your Dagger CLI to a Dagger Cloud organization, enabling workflow visualization and detailed logging.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/quickstart/agent/index.mdx#_snippet_0

LANGUAGE: shell
CODE:
```
dagger login
```

----------------------------------------

TITLE: Java Dagger Module: Build JAR with Maven
DESCRIPTION: This command is executed by the Dagger runtime build container to compile and package Java module code into a JAR file using Maven. It requires specific `maven-compiler-plugin` and `maven-shade-plugin` configurations in the `pom.xml`.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/module-structure.mdx#_snippet_25

LANGUAGE: shell
CODE:
```
mvn clean package
```

----------------------------------------

TITLE: Configure Setuptools for Single File Dagger Module (TOML)
DESCRIPTION: This `pyproject.toml` configuration snippet demonstrates how to use Setuptools as the build backend for a Dagger module. It lists `setuptools` and `wheel` as requirements and configures Setuptools to recognize `main.py` as a Python module.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/module-structure.mdx#_snippet_8

LANGUAGE: toml
CODE:
```
[build-system]
requires = ["setuptools", "wheel"]
build-backend = "setuptools.build_meta"

[tool.setuptools]
py-modules = ["main"]
```

----------------------------------------

TITLE: PHP Dagger Module: Install Dependencies with Composer
DESCRIPTION: This command is executed by the Dagger runtime container to install PHP module code. It uses `composer install` to resolve and install dependencies based on the `composer.json` file, allowing the project to be used as a library.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/module-structure.mdx#_snippet_24

LANGUAGE: shell
CODE:
```
composer install
```

----------------------------------------

TITLE: Initialize Container and Create File
DESCRIPTION: This GraphQL query initializes a Dagger container from the 'alpine:latest' image, then creates an empty file named '/tmp/myfile' within its filesystem. It returns an ID representing the container's state after these operations, including the new file.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/internals.mdx#_snippet_5

LANGUAGE: GraphQL
CODE:
```
query {
  container {
    from(address: "alpine:latest") {
      withExec(args: ["touch", "/tmp/myfile"]) {
        id
      }
    }
  }
}
```

----------------------------------------

TITLE: Configure Go Workspace for Dagger Module Recognition
DESCRIPTION: To enable IDE features like go-to-definition for a Dagger Go module within a larger Go project, set up a Go workspace. This involves initializing a `go.work` file in the repository root and adding paths to both the main project and the Dagger module. This configuration helps the IDE correctly resolve dependencies and navigate code.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/ide-integration.mdx#_snippet_0

LANGUAGE: shell
CODE:
```
# in the root of your repository
go work init
go work use ./
go work use ./path/to/mod
```

----------------------------------------

TITLE: Launch Dagger Shell
DESCRIPTION: Demonstrates how to launch the interactive Dagger Shell client for interacting with the Dagger API.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/quickstart/basics/index.mdx#_snippet_0

LANGUAGE: shell
CODE:
```
dagger
```

----------------------------------------

TITLE: Install Dagger PHP SDK
DESCRIPTION: Instructions to install the Dagger PHP SDK using the Composer package manager.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/clients-sdk.mdx#_snippet_23

LANGUAGE: shell
CODE:
```
composer require dagger/dagger
```

----------------------------------------

TITLE: Load Module from ID
DESCRIPTION: Loads a Module object from its unique ID. This function is used to retrieve previously stored or referenced Dagger objects.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Client.html#_snippet_63

LANGUAGE: APIDOC
CODE:
```
Module loadModuleFromID(Module $id)
  $id: Module
  Returns: Module
```

----------------------------------------

TITLE: Dagger: Create Module Source
DESCRIPTION: Creates a new module source instance from a source reference string, with optional pinning, lookup control, and kind requirements.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Client.html#_snippet_5

LANGUAGE: APIDOC
CODE:
```
moduleSource(string $refString, string|null $refPin = '', bool|null $disableFindUp = false, bool|null $allowNotExists = false, ModuleSourceKind|null $requireKind = null)
```

----------------------------------------

TITLE: Dagger Container API: stderr
DESCRIPTION: Retrieves the buffered standard error stream of the last executed command. Returns an error if no command was executed.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/api/reference/index.html#_snippet_101

LANGUAGE: APIDOC
CODE:
```
stderr: String!
  description: The buffered standard error stream of the last executed command.
  error_condition: Returns an error if no command was executed.
```

----------------------------------------

TITLE: Dagger Function: Get External Secret from Vault
DESCRIPTION: Illustrates how to access a KvV2 secret from Vault using the scheme `vault://PATH/TO/SECRET.ITEM`. Dagger leverages the configured Vault connection to retrieve the specified secret.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/arguments.mdx#_snippet_24

LANGUAGE: shell
CODE:
```
dagger -c 'github-api vault://infra/github.credential'
```

LANGUAGE: shell
CODE:
```
github-api vault://infra/github.credential
```

LANGUAGE: shell
CODE:
```
dagger call github-api --token=vault://infra/github.credential
```

----------------------------------------

TITLE: Pass Local File to Dagger Function
DESCRIPTION: Demonstrates how to pass a local filesystem path as a `File` argument to a Dagger Function using various Dagger CLI invocation methods, including system shell, Dagger Shell, and Dagger CLI.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/arguments.mdx#_snippet_13

LANGUAGE: shell
CODE:
```
dagger -c 'read-file /my/file/path/README.md'
```

LANGUAGE: shell
CODE:
```
read-file /my/file/path/README.md
```

LANGUAGE: shell
CODE:
```
dagger call read-file --source=/my/file/path/README.md
```

----------------------------------------

TITLE: Dagger: Initialize Environment
DESCRIPTION: Initializes a new environment, with options for privileged access and writability.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Client.html#_snippet_22

LANGUAGE: APIDOC
CODE:
```
env(bool|null $privileged = false, bool|null $writable = false): Env
  Initialize a new environment
  Parameters:
    $privileged (bool|null)
    $writable (bool|null)
  Returns: Env
```

----------------------------------------

TITLE: Call Dagger Function with Optional Argument (Provided)
DESCRIPTION: These commands demonstrate how to invoke a Dagger Function and explicitly provide a value for an optional argument. The function will use the provided value, in this case, 'John'.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/arguments.mdx#_snippet_29

LANGUAGE: shell
CODE:
```
dagger -c 'hello --name=John'
```

LANGUAGE: shell
CODE:
```
hello --name=John
```

LANGUAGE: shell
CODE:
```
dagger call hello --name=John
```

----------------------------------------

TITLE: Exclude Markdown Files from Dagger Directory Operations
DESCRIPTION: Shows how to use the 'exclude' option to filter out all Markdown files (e.g., *.md, *.mdx) from a directory when performing Dagger operations. This is useful for focusing on source code or build artifacts.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/fs-filters.mdx#_snippet_6

LANGUAGE: typescript
CODE:
```
const dirOpts = { exclude: ["*.md*"] }
```

LANGUAGE: php
CODE:
```
$dirOpts = ['exclude' => ['*.md*']];
```

LANGUAGE: java
CODE:
```
var dirOpts = new Container.WithDirectoryArguments()
    .withExclude(List.of("*.md*"));
```

----------------------------------------

TITLE: Dagger\Container Class API Reference
DESCRIPTION: Detailed API documentation for the Dagger\Container class, including properties and methods for managing OCI-compatible containers. This class extends AbstractObject and implements IdAble, providing core functionalities for container manipulation within the Dagger ecosystem.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Container.html#_snippet_0

LANGUAGE: APIDOC
CODE:
```
Class: Dagger\Container
  Extends: Dagger\Client\AbstractObject
  Implements: Dagger\Client\IdAble
  Description: An OCI-compatible container, also known as a Docker container.

Properties:
  $lastQuery:
    Source: Dagger\Client\AbstractObject

Methods:
  __construct(Dagger\Client\AbstractClient $client, QueryBuilderChain $queryBuilderChain)
    Source: Dagger\Client\AbstractObject

  queryLeaf(QueryBuilder $leafQueryBuilder, string $leafKey)
    Returns: null|array|string|int|float|bool
    Source: Dagger\Client\AbstractObject

  asService(array|null $args = null, bool|null $useEntrypoint = false, bool|null $experimentalPrivilegedNesting = false, bool|null $insecureRootCapabilities = false, bool|null $expand = false, bool|null $noInit = false)
    Returns: Dagger\Service
    Description: Turn the container into a Service.

  asTarball(array|null $platformVariants = null, ImageLayerCompression|null $forcedCompression = null, ImageMediaTypes|null $mediaTypes = null)
    Returns: Dagger\File
    Description: Package the container state as an OCI image, and return it as a tar archive

  build(Directory $context, string|null $dockerfile = 'Dockerfile', string|null $target = '', array|null $buildArgs = null, array|null $secrets = null, bool|null $noInit = false)
    Returns: Dagger\Container
    Description: Initializes this container from a Dockerfile build.

  defaultArgs()
    Returns: array
    Description: Return the container's default arguments.

  directory(string $path, bool|null $expand = false)
    Returns: Dagger\Directory
    Description: Retrieve a directory from the container's root filesystem

  entrypoint()
    Returns: array
    Description: Return the container's OCI entrypoint.

  envVariable(string $name)
    Returns: string
    Description: Retrieves the value of the specified environment variable.

  envVariables()
    Returns: array
    Description: Retrieves the list of environment variables passed to commands.

  exitCode()
    Returns: int
    Description: The exit code of the last executed command

  experimentalWithAllGPUs()
    Returns: Dagger\Container
    Description: EXPERIMENTAL API! Subject to change/removal at any time.

  experimentalWithGPU(array $devices)
    Returns: Dagger\Container
    Description: EXPERIMENTAL API! Subject to change/removal at any time.

  export(string $path, array|null $platformVariants = null, ImageLayerCompression|null $forcedCompression = null, ImageMediaTypes|null $mediaTypes = null, bool|null $expand = false)
    Returns: string
    Description: Writes the container as an OCI tarball to the destination file path on the host.

  exposedPorts()
    Returns: array
    Description: Retrieves the list of exposed ports.

  file(string $path, bool|null $expand = false)
    Returns: Dagger\File
    Description: Retrieves a file at the given path.

  from(string $address)
    Returns: Dagger\Container
    Description: Download a container image, and apply it to the container state. All previous state will be lost.

  id()
    Returns: Dagger\Client\AbstractId
    Description: A unique identifier for this Container.

  imageRef()
    Returns: string
    Description: The unique image reference which can only be retrieved immediately after the 'Container.From' call.

  import(File $source, string|null $tag = '')
    Returns: Dagger\Container
    Description: Reads the container from an OCI tarball.

  label(string $name)
    Returns: string
    Description: Retrieves the value of the specified label.

  labels()
    Returns: array
    Description: Retrieves the list of labels passed to container.

  mounts()
    Returns: array
    Description: Retrieves the list of paths where a directory is mounted.

  platform()
    Returns: Dagger\Platform
    Description: The platform this container executes and publishes as.

  publish(string $address, array|null $platformVariants = null, ImageLayerCompression|null $forcedCompression = null, ImageMediaTypes|null $mediaTypes = null)
    Returns: string
    Description: Package the container state as an OCI image, and publish it to a registry

  rootfs()
    Returns: Dagger\Directory
    Description: Return a snapshot of the container's root filesystem. The snapshot can be modified then written back using withRootfs. Use that method for filesystem modifications.

  stderr()
    Returns: string
    Description: Retrieves the standard error output of the last executed command.
```

----------------------------------------

TITLE: Pull Ollama Models
DESCRIPTION: These commands pull specified models from the Ollama library to your local Ollama service. Replace MODEL-NAME with the desired model. For example, qwen2.5-coder:14b is a good model for code-related tasks and can fit in roughly 16 GB of memory.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/configuration/llm.mdx#_snippet_9

LANGUAGE: shell
CODE:
```
ollama pull MODEL-NAME
```

LANGUAGE: shell
CODE:
```
ollama pull qwen2.5-coder:14b
```

----------------------------------------

TITLE: Inspect Dagger Matrix Build Output Directory
DESCRIPTION: This snippet shows the expected directory structure and contents after performing a Dagger matrix build and exporting the results. It illustrates how binaries for different OS and architectures are organized.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_41

LANGUAGE: Shell
CODE:
```
/tmp/matrix-builds
└── build
    ├── darwin
    │   ├── amd64
    │   │   └── hello
    │   └── arm64
    │       └── hello
    └── linux
        ├── amd64
        │   └── hello
        └── arm64
            └── hello

8 directories, 4 files
```

----------------------------------------

TITLE: Initialize Dagger Test Module Directory
DESCRIPTION: Commands to create a new directory for a Dagger test module, initialize it with the specified SDK, and install the main module to be tested. This setup is a prerequisite for writing Dagger Functions that act as tests.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/module-tests.mdx#_snippet_0

LANGUAGE: Bash
CODE:
```
mkdir tests
cd tests
dagger init --name=tests --sdk=go --source=.
dagger install ..
```

LANGUAGE: Bash
CODE:
```
mkdir tests
cd tests
dagger init --name=tests --sdk=python --source=.
dagger install ..
```

LANGUAGE: Bash
CODE:
```
mkdir tests
cd tests
dagger init --name=tests --sdk=typescript --source=.
dagger install ..
```

----------------------------------------

TITLE: Dagger Env: Bind GitRepository Input
DESCRIPTION: Create or update a binding of type GitRepository in the environment. This method allows you to associate a GitRepository object with a given name and description within the environment.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Env.html#_snippet_23

LANGUAGE: APIDOC
CODE:
```
Method: Env withGitRepositoryInput(string $name, GitRepository $value, string $description)
Description: Create or update a binding of type GitRepository in the environment
Parameters:
  $name (string)
  $value (GitRepository)
  $description (string)
Returns: Env
```

----------------------------------------

TITLE: Dagger CLI: `config` Subcommand Options
DESCRIPTION: Lists the specific command-line options for the `dagger config` subcommand. These options enable control over LLM access, output format (JSON), and specifying the target module's path.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/reference/cli.mdx#_snippet_7

LANGUAGE: APIDOC
CODE:
```
--allow-llm strings   List of URLs of remote modules allowed to access LLM APIs, or 'all' to bypass restrictions for the entire session
    --json                output in JSON format
  -m, --mod string          Path to the module directory. Either local path or a remote git repo
```

----------------------------------------

TITLE: Copy Host File to Dagger Runtime Container
DESCRIPTION: This example demonstrates how to copy a local host file (`data.json`) into the Dagger module runtime container for further processing. It provides commands for System shell, Dagger Shell, and Dagger CLI.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/cookbook/cookbook.mdx#_snippet_32

LANGUAGE: shell
CODE:
```
dagger -c 'copy-file ../data.json'
```

LANGUAGE: shell
CODE:
```
copy-file ../data.json
```

LANGUAGE: shell
CODE:
```
dagger call copy-file --source=../data.json
```

----------------------------------------

TITLE: Container withRegistryAuth Method
DESCRIPTION: Attach credentials for future publishing to a registry. Use in combination with publish.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/api/reference/index.html#_snippet_126

LANGUAGE: APIDOC
CODE:
```
Container.withRegistryAuth(
  address: String!,
  username: String!,
  secret: SecretID!
): Container!
  address: The image address that needs authentication. Same format as "docker push". Example: "registry.dagger.io/dagger:latest".
  username: The username to authenticate with. Example: "alice".
  secret: The API key, password or token to authenticate to this registry.
```

----------------------------------------

TITLE: Dagger Core API Classes and Scalar Types
DESCRIPTION: Definitions and brief descriptions of the main classes and scalar identifier types within the Dagger API. These types represent fundamental Dagger concepts such as containers, directories, cache volumes, module definitions, and various identifiers used throughout the Dagger ecosystem.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger.html#_snippet_0

LANGUAGE: APIDOC
CODE:
```
Binding
```

LANGUAGE: APIDOC
CODE:
```
BindingId: The BindingID scalar type represents an identifier for an object of type Binding.
```

LANGUAGE: APIDOC
CODE:
```
BuildArg: Key value object that represents a build argument.
```

LANGUAGE: APIDOC
CODE:
```
CacheVolume: A directory whose contents persist across runs.
```

LANGUAGE: APIDOC
CODE:
```
CacheVolumeId: The CacheVolumeID scalar type represents an identifier for an object of type CacheVolume.
```

LANGUAGE: APIDOC
CODE:
```
Client: The root of the DAG.
```

LANGUAGE: APIDOC
CODE:
```
Connection
```

LANGUAGE: APIDOC
CODE:
```
Container: An OCI-compatible container, also known as a Docker container.
```

LANGUAGE: APIDOC
CODE:
```
ContainerId: The ContainerID scalar type represents an identifier for an object of type Container.
```

LANGUAGE: APIDOC
CODE:
```
CurrentModule: Reflective module API provided to functions at runtime.
```

LANGUAGE: APIDOC
CODE:
```
CurrentModuleId: The CurrentModuleID scalar type represents an identifier for an object of type CurrentModule.
```

LANGUAGE: APIDOC
CODE:
```
Dagger
```

LANGUAGE: APIDOC
CODE:
```
Directory: A directory.
```

LANGUAGE: APIDOC
CODE:
```
DirectoryId: The DirectoryID scalar type represents an identifier for an object of type Directory.
```

LANGUAGE: APIDOC
CODE:
```
Engine: The Dagger engine configuration and state
```

LANGUAGE: APIDOC
CODE:
```
EngineCache: A cache storage for the Dagger engine
```

LANGUAGE: APIDOC
CODE:
```
EngineCacheEntry: An individual cache entry in a cache entry set
```

LANGUAGE: APIDOC
CODE:
```
EngineCacheEntryId: The EngineCacheEntryID scalar type represents an identifier for an object of type EngineCacheEntry.
```

LANGUAGE: APIDOC
CODE:
```
EngineCacheEntrySet: A set of cache entries returned by a query to a cache
```

LANGUAGE: APIDOC
CODE:
```
EngineCacheEntrySetId: The EngineCacheEntrySetID scalar type represents an identifier for an object of type EngineCacheEntrySet.
```

LANGUAGE: APIDOC
CODE:
```
EngineCacheId: The EngineCacheID scalar type represents an identifier for an object of type EngineCache.
```

LANGUAGE: APIDOC
CODE:
```
EngineId: The EngineID scalar type represents an identifier for an object of type Engine.
```

LANGUAGE: APIDOC
CODE:
```
EnumTypeDef: A definition of a custom enum defined in a Module.
```

LANGUAGE: APIDOC
CODE:
```
EnumTypeDefId: The EnumTypeDefID scalar type represents an identifier for an object of type EnumTypeDef.
```

LANGUAGE: APIDOC
CODE:
```
EnumValueTypeDef: A definition of a value in a custom enum defined in a Module.
```

LANGUAGE: APIDOC
CODE:
```
EnumValueTypeDefId: The EnumValueTypeDefID scalar type represents an identifier for an object of type EnumValueTypeDef.
```

LANGUAGE: APIDOC
CODE:
```
Env
```

LANGUAGE: APIDOC
CODE:
```
EnvId: The EnvID scalar type represents an identifier for an object of type Env.
```

LANGUAGE: APIDOC
CODE:
```
EnvVariable: An environment variable name and value.
```

LANGUAGE: APIDOC
CODE:
```
EnvVariableId: The EnvVariableID scalar type represents an identifier for an object of type EnvVariable.
```

LANGUAGE: APIDOC
CODE:
```
Error
```

LANGUAGE: APIDOC
CODE:
```
ErrorId: The ErrorID scalar type represents an identifier for an object of type Error.
```

LANGUAGE: APIDOC
CODE:
```
ErrorValue
```

LANGUAGE: APIDOC
CODE:
```
ErrorValueId: The ErrorValueID scalar type represents an identifier for an object of type ErrorValue.
```

LANGUAGE: APIDOC
CODE:
```
FieldTypeDef: A definition of a field on a custom object defined in a Module.
```

LANGUAGE: APIDOC
CODE:
```
FieldTypeDefId: The FieldTypeDefID scalar type represents an identifier for an object of type FieldTypeDef.
```

LANGUAGE: APIDOC
CODE:
```
File: A file.
```

LANGUAGE: APIDOC
CODE:
```
FileId: The FileID scalar type represents an identifier for an object of type File.
```

LANGUAGE: APIDOC
CODE:
```
FunctionArg: An argument accepted by a function.
```

LANGUAGE: APIDOC
CODE:
```
FunctionArgId: The FunctionArgID scalar type represents an identifier for an object of type FunctionArg.
```

LANGUAGE: APIDOC
CODE:
```
FunctionCall: An active function call.
```

LANGUAGE: APIDOC
CODE:
```
FunctionCallArgValue: A value passed as a named argument to a function call.
```

LANGUAGE: APIDOC
CODE:
```
FunctionCallArgValueId: The FunctionCallArgValueID scalar type represents an identifier for an object of type FunctionCallArgValue.
```

LANGUAGE: APIDOC
CODE:
```
FunctionCallId: The FunctionCallID scalar type represents an identifier for an object of type FunctionCall.
```

LANGUAGE: APIDOC
CODE:
```
FunctionId: The FunctionID scalar type represents an identifier for an object of type Function.
```

----------------------------------------

TITLE: Dagger Shell: Executing a Dagger Script
DESCRIPTION: Illustrates how to create and execute a Dagger Shell script file with a shebang (`#!/usr/bin/env dagger`). This allows for more organized and reusable Dagger workflows.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/features/shell.mdx#_snippet_4

LANGUAGE: shell
CODE:
```
#!/usr/bin/env dagger

container |
from alpine |
with-exec cat /etc/os-release |
stdout
```

----------------------------------------

TITLE: Dagger Shell: Running a Module Function
DESCRIPTION: Illustrates how to invoke a function from a loaded Dagger module, such as `server | up`, to execute a predefined workflow like starting a documentation server.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/features/shell.mdx#_snippet_8

LANGUAGE: shell
CODE:
```
server | up
```

----------------------------------------

TITLE: Specify Custom Base Image in package.json
DESCRIPTION: Shows how to set a custom base image for the Dagger module's runtime by adding the 'dagger.baseImage' field in package.json. This is for advanced use cases such as adding environment variables or authentication files.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/configuration/modules.mdx#_snippet_9

LANGUAGE: json
CODE:
```
{
  "dagger": {
    "baseImage": "node:23.2.0-alpine@sha256:ecefaffd4706c5879af52e022fdb8ea30cbd6590e2a30d05347790d690727c6c"
  }
}
```

----------------------------------------

TITLE: Dagger Query: View High-Level Cache Usage Summary
DESCRIPTION: This command provides a high-level summary of the Dagger Engine's local cache usage. It returns the total count of cache entries and the aggregated disk space consumed by the cache, offering a quick overview of cache footprint.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/engine.mdx#_snippet_1

LANGUAGE: shell
CODE:
```
dagger query <<EOF
{
  engine {
    localCache {
      entrySet {
        entryCount
        diskSpaceBytes
      }
    }
  }
}
EOF
```

----------------------------------------

TITLE: Go Dagger Module File Layout with Multiple Files
DESCRIPTION: Demonstrates how to split a Dagger module into multiple Go files within the same package, allowing access to private variables, functions, and types. It also shows how to organize into Go subpackages, where only exported elements are accessible.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/module-structure.mdx#_snippet_0

LANGUAGE: text
CODE:
```
.
│── ...
│── main.go
│── utils.go
└── dagger.json
```

LANGUAGE: text
CODE:
```
.
│── ...
│── main.go
|── utils
│   └── utils.go
└── dagger.json
```

----------------------------------------

TITLE: Dagger API: CacheVolume Type
DESCRIPTION: Defines the `CacheVolume` type, representing a directory whose contents persist across Dagger runs, identified by a unique ID.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/api/reference/index.html#_snippet_73

LANGUAGE: APIDOC
CODE:
```
CacheVolume:
  Description: A directory whose contents persist across runs.
  Fields:
    id: CacheVolumeID! - A unique identifier for this CacheVolume.
```

----------------------------------------

TITLE: Dagger Function API Definition
DESCRIPTION: API definition for creating a Dagger function.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/api/reference/index.html#_snippet_16

LANGUAGE: APIDOC
CODE:
```
function:
  Description: Creates a function.
  Type: Function!
```

----------------------------------------

TITLE: Dagger: Create New Secret
DESCRIPTION: Creates a new secret object from a URI, with an optional cache key.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Client.html#_snippet_6

LANGUAGE: APIDOC
CODE:
```
secret(string $uri, string|null $cacheKey = null)
```

----------------------------------------

TITLE: Dagger CLI: Core Command Specific Options
DESCRIPTION: Options specific to the `dagger core` command. The `--json` flag presents results as JSON, and the `--output` flag saves the result to a local file or directory.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/reference/cli.mdx#_snippet_10

LANGUAGE: APIDOC
CODE:
```
  -j, --json            Present result as JSON
  -o, --output string   Save the result to a local file or directory
```

----------------------------------------

TITLE: Container Method: withEntrypoint
DESCRIPTION: Sets an OCI-style entrypoint for the container. This entrypoint will be included in the container's OCI configuration, but is ignored by `withExec` by default unless explicitly enabled.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/api/reference/index.html#_snippet_112

LANGUAGE: APIDOC
CODE:
```
Method: withEntrypoint
Return Type: Container!
Description: Set an OCI-style entrypoint. It will be included in the container's OCI configuration. Note, withExec ignores the entrypoint by default.
Parameters:
  args: [String!]! - Arguments of the entrypoint. Example: ["go", "run"].
  keepDefaultArgs: Boolean - Don't reset the default arguments when setting the entrypoint. By default it is reset, since entrypoint and default args are often tightly coupled.
```

----------------------------------------

TITLE: Define Dagger PHP Function with Directory Argument
DESCRIPTION: This snippet shows a basic Dagger PHP module with a `test` function that accepts a `Directory` object as an argument. It demonstrates how to define a Dagger function within a module class.
SOURCE: https://github.com/dagger/dagger/blob/main/sdk/php/runtime/template/README.md#_snippet_7

LANGUAGE: php
CODE:
```
#[DaggerObject]
final class MyModule
{
    #[DaggerFunction]
    public function test(Directory $source): Container
    {
        // ...
    }

    // ...
```

LANGUAGE: cli
CODE:
```
dagger call test --dir="path/to/dir"
```

----------------------------------------

TITLE: Include Only ZIP Files in Dagger Directory Operations
DESCRIPTION: Demonstrates filtering a directory to include only files with a '.zip' extension. This is useful for scenarios where only compressed archives are relevant for the Dagger workflow.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/fs-filters.mdx#_snippet_8

LANGUAGE: typescript
CODE:
```
const dirOpts = { include: ["*.zip"] }
```

LANGUAGE: php
CODE:
```
$dirOpts = ['include' => ['*.zip']];
```

LANGUAGE: java
CODE:
```
var dirOpts = new Container.WithDirectoryArguments()
    .withInclude(List.of("*.zip"));
```

----------------------------------------

TITLE: Dagger CLI: Log in to Dagger Cloud Command Syntax
DESCRIPTION: This snippet shows the basic syntax for the `dagger login` command, used to authenticate with Dagger Cloud. An optional organization name can be provided.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/reference/cli.mdx#_snippet_21

LANGUAGE: bash
CODE:
```
dagger login [options] [org]
```

----------------------------------------

TITLE: Dagger\Dagger Class API Reference
DESCRIPTION: API documentation for the Dagger\Dagger PHP class, outlining its static methods, their parameters, and return values. This class provides core functionalities for interacting with the Dagger client.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Dagger.html#_snippet_0

LANGUAGE: APIDOC
CODE:
```
Dagger\Dagger Class:
  Methods:
    static getClientInstance():
      Description: No description provided.
      Return Value: Client

    static connect(string $workingDir = ''):
      Description: No description provided.
      Parameters:
        $workingDir (string): 
      Return Value: Client
```

----------------------------------------

TITLE: Container Method: directory
DESCRIPTION: Retrieve a directory from the container's root filesystem. Mounts are included.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/api/reference/index.html#_snippet_79

LANGUAGE: APIDOC
CODE:
```
directory - Directory!
  Arguments:
    path - String!
      The path of the directory to retrieve (e.g., "./src").
    expand - Boolean
      Replace "${VAR}" or "$VAR" in the value of path according to the current environment variables defined in the container (e.g. "/$VAR/foo").
```

----------------------------------------

TITLE: Dagger\Client Class API Reference
DESCRIPTION: Defines the Dagger\Client class, which serves as the root of the Directed Acyclic Graph (DAG) for interacting with the Dagger engine. It extends AbstractClient and provides methods for managing various Dagger resources like containers, directories, files, and interacting with the host environment.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Client.html#_snippet_0

LANGUAGE: APIDOC
CODE:
```
class Dagger\Client extends Dagger\Client\AbstractClient
  Description: The root of the DAG.

  Properties:
    $client: Dagger\Client\AbstractClient (from Dagger\Client\AbstractClient)
    $graphQlClient: Dagger\Client (from Dagger\Client\AbstractClient)

  Methods:
    __construct(Client $clientOrConnection, QueryBuilderChain $queryBuilderChain = new QueryBuilderChain())
      Description: No description (from Dagger\Client\AbstractClient)
    runQuery(Query $query): null|array|string|int|float|bool
      Description: No description (from Dagger\Client\AbstractClient)
    queryLeaf(Query $query, string $leafKey): Dagger\CacheVolume
      Description: No description (from Dagger\Client\AbstractClient)
    cacheVolume(string $key, string|null $namespace = ''): Dagger\CacheVolume
      Description: Constructs a cache volume for a given cache key.
    container(Platform|null $platform = null): Dagger\Container
      Description: Creates a scratch container, with no image or metadata.
    currentFunctionCall(): Dagger\FunctionCall
      Description: The FunctionCall context that the SDK caller is currently executing in.
    currentModule(): Dagger\CurrentModule
      Description: The module currently being served in the session, if any.
    currentTypeDefs(): array
      Description: The TypeDef representations of the objects currently being served in the session.
    defaultPlatform(): Dagger\Platform
      Description: The default platform of the engine.
    directory(): Dagger\Directory
      Description: Creates an empty directory.
    engine(): Dagger\Engine
      Description: The Dagger engine container configuration and state
    env(bool|null $privileged = false, bool|null $writable = false): Dagger\Env
      Description: Initialize a new environment
    error(string $message): Dagger\Error
      Description: Create a new error.
    file(string $name, string $contents, int|null $permissions = 420): Dagger\File
      Description: Creates a file with the specified contents.
    function(string $name, TypeDef $returnType): Dagger\Function_
      Description: Creates a function.
    generatedCode(Directory $code): Dagger\GeneratedCode
      Description: Create a code generation result, given a directory containing the generated code.
    git(string $url, bool|null $keepGitDir = true, string|null $sshKnownHosts = '', Socket|null $sshAuthSocket = null, Secret|null $httpAuthToken = null, Secret|null $httpAuthHeader = null, Service|null $experimentalServiceHost = null): Dagger\GitRepository
      Description: Queries a Git repository.
    host(): Dagger\Host
      Description: Queries the host environment.
    http(string $url, string|null $name = null, int|null $permissions = null, Secret|null $authHeader = null, Service|null $experimentalServiceHost = null): Dagger\File
      Description: Returns a file containing an http remote url content.
    llm(string|null $model = null, int|null $maxAPICalls = null): Dagger\LLM
      Description: Initialize a Large Language Model (LLM)
    loadBindingFromID(Binding $id): Dagger\Binding
      Description: Load a Binding from its ID.
    loadCacheVolumeFromID(CacheVolume $id): Dagger\CacheVolume
      Description: Load a CacheVolume from its ID.
    loadContainerFromID(Container $id): Dagger\Container
      Description: Load a Container from its ID.
    loadCurrentModuleFromID(CurrentModule $id): Dagger\CurrentModule
      Description: Load a CurrentModule from its ID.
    loadDirectoryFromID(Directory $id): Dagger\Directory
      Description: Load a Directory from its ID.
    loadEngineCacheEntryFromID(EngineCacheEntry $id): Dagger\EngineCacheEntry
      Description: Load a EngineCacheEntry from its ID.
    loadEngineCacheEntrySetFromID(EngineCacheEntrySet $id): Dagger\EngineCacheEntrySet
      Description: Load a EngineCacheEntrySet from its ID.
```

----------------------------------------

TITLE: Test Dagger Module with GitHub PR URL
DESCRIPTION: Illustrates how to test a Dagger module located within a GitHub repository by invoking it with the corresponding pull request URL, allowing for branch-specific module testing.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/ci/integrations/github.mdx#_snippet_1

LANGUAGE: shell
CODE:
```
dagger call -m github.com/ORGANIZATION/REPOSITORY@pull/NUMBER/merge --help
```

----------------------------------------

TITLE: Dagger Directory Type API Reference
DESCRIPTION: Detailed API documentation for the Directory type in Dagger, outlining its available fields (methods) for interacting with file system directories, including arguments and return types.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/api/reference/index.html#_snippet_160

LANGUAGE: APIDOC
CODE:
```
Type: Directory
  Description: A directory.

  Fields:
    asGit:
      Description: Converts this directory to a local git repository
      Returns: GitRepository!
    asModule:
      Description: Load the directory as a Dagger module source
      Returns: Module!
      Arguments:
        sourceRootPath:
          Type: String
          Description: An optional subpath of the directory which contains the module's configuration file. If not set, the module source code is loaded from the root of the directory.
    asModuleSource:
      Description: Load the directory as a Dagger module source
      Returns: ModuleSource!
      Arguments:
        sourceRootPath:
          Type: String
          Description: An optional subpath of the directory which contains the module's configuration file. If not set, the module source code is loaded from the root of the directory.
    diff:
      Description: Return the difference between this directory and an another directory. The difference is encoded as a directory.
      Returns: Directory!
      Arguments:
        other:
          Type: DirectoryID!
          Description: The directory to compare against
    digest:
      Description: Return the directory's digest. The format of the digest is not guaranteed to be stable between releases of Dagger. It is guaranteed to be stable between invocations of the same Dagger engine.
      Returns: String!
    directory:
      Description: Retrieves a directory at the given path.
      Returns: Directory!
      Arguments:
        path:
          Type: String!
          Description: Location of the directory to retrieve. Example: "/src"
    dockerBuild:
      Description: Use Dockerfile compatibility to build a container from this directory. Only use this function for Dockerfile compatibility. Otherwise use the native Container type directly, it is feature-complete and supports all Dockerfile features.
      Returns: Container!
      Arguments:
        dockerfile:
          Type: String
          Description: Path to the Dockerfile to use (e.g., "frontend.Dockerfile").
        platform:
          Type: Platform
          Description: The platform to build.
        buildArgs:
          Type: [BuildArg!]
          Description: Build arguments to use in the build.
        target:
          Type: String
          Description: Target build stage to build.
        secrets:
          Type: [SecretID!]
          Description: Secrets to pass to the build. They will be mounted at /run/secrets/[secret-name].
        noInit:
          Type: Boolean
          Description: If set, skip the automatic init process injected into containers created by RUN statements. This should only be used if the user requires that their exec processes be the pid 1 process in the container. Otherwise it may result in unexpected behavior.
    entries:
      Description: Returns a list of files and directories at the given path.
      Returns: [String!]!
      Arguments:
        path:
          Type: String
          Description: Location of the directory to look at (e.g., "/src").
    export:
      Description: Writes the contents of the directory to a path on the host.
      Returns: String!
      Arguments:
        path:
          Type: String!
          Description: Location of the copied directory (e.g., "logs/").
        wipe:
          Type: Boolean
          Description: If true, then the host directory will be wiped clean before exporting so that it exactly matches the directory being exported; this means it will delete any files on the host that aren't in the exported dir. If false (the default), the contents of the directory will be merged with any existing contents of the host directory, leaving any existing files on the host that aren't in the exported directory alone.
    file:
      Description: Retrieve a file at the given path.
      Returns: File!
      Arguments:
        path:
          Type: String!
          Description: Location of the file to retrieve (e.g., "README.md").
    filter:
      Description: Return a snapshot with some paths included or excluded
      Returns: Directory!
      Arguments:
        exclude:
          Type: [String!]
          Description: If set, paths matching one of these glob patterns is excluded from the new snapshot. Example: ["node_modules/", ".git*", ".env"]
        include:
          Type: [String!]
          Description: If set, only paths matching one of these glob patterns is included in the new snapshot. Example: (e.g., ["app/", "package.*"]).
    glob:
      Description: Returns a list of files and directories that matche the given pattern.
      Returns: [String!]!
      Arguments:
        (Arguments section is incomplete in source text)
```

----------------------------------------

TITLE: Execute Dagger TypeScript Program
DESCRIPTION: Command to run the TypeScript Dagger program using 'ts-node' via 'dagger run', which executes the command in a Dagger session and shows live progress.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/clients-sdk.mdx#_snippet_22

LANGUAGE: shell
CODE:
```
dagger run node --loader ts-node/esm ./build.mts
```

----------------------------------------

TITLE: Dagger API: CacheSharingMode Enum
DESCRIPTION: Defines the `CacheSharingMode` enum, specifying how a cache volume is shared across different build pipelines, with options for shared, private, or locked access.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/api/reference/index.html#_snippet_72

LANGUAGE: APIDOC
CODE:
```
CacheSharingMode:
  Description: Sharing mode of the cache volume.
  Values:
    SHARED: Shares the cache volume amongst many build pipelines
    PRIVATE: Keeps a cache volume for a single build pipeline
    LOCKED: Shares the cache volume amongst many build pipelines, but will serialize the writes
  Example: "SHARED"
```

----------------------------------------

TITLE: Dagger: Create Empty Directory
DESCRIPTION: Creates a new, empty directory object within Dagger.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Client.html#_snippet_20

LANGUAGE: APIDOC
CODE:
```
directory(): Directory
  Creates an empty directory.
  Returns: Directory
```

----------------------------------------

TITLE: Dagger API Type: Secret
DESCRIPTION: A reference to a secret value, which can be handled more safely than the value itself.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/classes.html#_snippet_89

LANGUAGE: APIDOC
CODE:
```
Secret
```

----------------------------------------

TITLE: Standardize Dagger TypeScript Test Function Signature
DESCRIPTION: This snippet illustrates a standardized test function signature for Dagger TypeScript modules. It shows how to define an asynchronous test function within an `object` class that returns a Promise, allowing for internal input generation, asynchronous task synchronization, and consistent error handling using exceptions within the test.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/module-tests.mdx#_snippet_7

LANGUAGE: TypeScript
CODE:
```
@object()
export class Tests {
  @func()
  hello(): Promise<void> {
    return dag
      .yourModule()
      .yourFunction()
      .then(() => {
        if (false) { // Your error condition here
          throw new Error("test failed");
        }

        return;
      });
  }
}
```

----------------------------------------

TITLE: Dagger LLM Type API Reference
DESCRIPTION: The `LLM` type initializes a Large Language Model and provides methods to interact with it. It allows setting the model, managing prompts, and accessing conversation history and replies.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/api/types.mdx#_snippet_6

LANGUAGE: APIDOC
CODE:
```
LLM Type:
  Description: Initializes a Large Language Model (LLM).
  Fields:
    model: Returns the model used by the LLM
    lastReply: Returns the last reply from the LLM
    history: Returns the LLM message history
    withEnv: Allows the LLM to interact with an environment
    withPrompt: Appends a prompt to the LLM context
    withPromptFile: Appends a prompt file to the LLM context
    withPromptVar: Adds a string variable to the LLM context
    withModel: Sets the model used by the LLM
```

----------------------------------------

TITLE: Declare File Output Binding
DESCRIPTION: Declares a desired File output to be assigned in the environment. This method specifies the name and a description for the output.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/api/reference/index.html#_snippet_194

LANGUAGE: APIDOC
CODE:
```
withFileOutput(name: String!, description: String!): Env!
  description: Declare a desired File output to be assigned in the environment
  Arguments:
    name: String! - The name of the binding
    description: String! - A description of the desired value of the binding
```

----------------------------------------

TITLE: List Dagger Workspace Module Functions
DESCRIPTION: Execute the `dagger functions` command to list all available Dagger Functions within the newly created workspace module.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/quickstart/agent/inproject.mdx#_snippet_3

LANGUAGE: Shell
CODE:
```
dagger -m .dagger/workspace functions
```

----------------------------------------

TITLE: Create a new Dagger Java module
DESCRIPTION: Initialize a new Dagger Java module using the Dagger CLI, which sets up the basic project structure including `dagger.json`, `pom.xml`, and source directories for Java modules.
SOURCE: https://github.com/dagger/dagger/blob/main/sdk/java/README.md#_snippet_0

LANGUAGE: console
CODE:
```
$ dagger init --sdk=java my-java-module

$ tree my-java-module
my-java-module
├── dagger.json
├── pom.xml
└── src
    └── main
        └── java
            └── io
                └── dagger
                    └── modules
                        └── myjavamodule
                            ├── MyJavaModule.java
                            └── package-info.java

8 directories, 4 files
```

----------------------------------------

TITLE: Export Directory Contents to Host (PHP Dagger API)
DESCRIPTION: Writes the contents of the directory to a path on the host.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Directory.html#_snippet_15

LANGUAGE: APIDOC
CODE:
```
export(string $path, bool|null $wipe = false)
  $path: string
  $wipe: bool|null (default: false)
Returns: string
```

----------------------------------------

TITLE: Remove Dagger Cache and Configuration on macOS
DESCRIPTION: Commands to remove the Dagger cache and application support directories on macOS. These paths are default locations and may require adjustment based on specific environment configurations.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/install.mdx#_snippet_4

LANGUAGE: shell
CODE:
```
rm -rf ~/Library/Caches/dagger
rm -rf ~/Library/Application\ Support/dagger
```

----------------------------------------

TITLE: Assistant Calls Potato.slice Method
DESCRIPTION: The assistant proceeds to slice the peeled potato ('Potato#3') into 'STICKS' using the 'Potato.slice' method. The user's response confirms the slicing operation by providing a new ID for the sliced potato.
SOURCE: https://github.com/dagger/dagger/blob/main/core/llm_docs.md#_snippet_10

LANGUAGE: json
CODE:
```
{"tool_name": "call_method", "parameters": {"method": "Potato.slice", "self": "Potato#3", "args": {"shape": "STICKS"}}}
```

LANGUAGE: json
CODE:
```
{"result": "Potato#4"}
```

----------------------------------------

TITLE: Dagger Shell: Test Registry Mirror Configuration
DESCRIPTION: Use this shell command to verify that Dagger is correctly pulling container images from the configured registry mirror. It queries a simple 'hello-world' container and prints its stdout.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/configuration/engine.mdx#_snippet_12

LANGUAGE: shell
CODE:
```
dagger query --progress=plain <<< '{ container { from(address:"hello-world") { stdout } } }'
```

----------------------------------------

TITLE: Dagger\Service Class API Reference
DESCRIPTION: Detailed API documentation for the Dagger\Service class, including properties and methods for managing content-addressed services providing TCP connectivity. This class extends AbstractObject and implements IdAble, offering functionalities like retrieving endpoints, managing hostnames, and controlling service lifecycle.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Service.html#_snippet_0

LANGUAGE: APIDOC
CODE:
```
class Dagger\Service extends Dagger\Client\AbstractObject implements Dagger\Client\IdAble
  Description: A content-addressed service providing TCP connectivity.

  Properties:
    $lastQuery: from Dagger\Client\AbstractObject

  Methods:
    __construct(client: Dagger\Client\AbstractClient, queryBuilderChain: QueryBuilderChain)
      Description: No description
      Source: Dagger\Client\AbstractObject
      Parameters:
        $client: Dagger\Client\AbstractClient
        $queryBuilderChain: QueryBuilderChain
      Return: void

    queryLeaf(leafQueryBuilder: QueryBuilder, leafKey: string)
      Description: No description
      Source: Dagger\Client\AbstractObject
      Parameters:
        $leafQueryBuilder: QueryBuilder
        $leafKey: string
      Return: null|array|string|int|float|bool

    endpoint(port: int|null = null, scheme: string|null = '')
      Description: Retrieves an endpoint that clients can use to reach this container. If no port is specified, the first exposed port is used. If none exist an error is returned. If a scheme is specified, a URL is returned. Otherwise, a host:port pair is returned.
      Parameters:
        $port: int|null
        $scheme: string|null
      Return: string

    hostname()
      Description: Retrieves a hostname which can be used by clients to reach this container.
      Return: string

    id()
      Description: A unique identifier for this Service.
      Return: Dagger\Client\AbstractId

    ports()
      Description: Retrieves the list of ports provided by the service.
      Return: array

    start()
      Description: Start the service and wait for its health checks to succeed. Services bound to a Container do not need to be manually started.
      Return: Dagger\ServiceId

    stop(kill: bool|null = false)
      Description: Stop the service.
      Parameters:
        $kill: bool|null
      Return: Dagger\ServiceId

    up(ports: array|null = null, random: bool|null = false)
      Description: Creates a tunnel that forwards traffic from the caller's network to this service.
      Parameters:
        $ports: array|null
        $random: bool|null
      Return: void

    withHostname(hostname: string)
      Description: Configures a hostname which can be used by clients within the session to reach this container.
      Parameters:
        $hostname: string
      Return: Dagger\Service
```

----------------------------------------

TITLE: Initialize Dagger Function SDK
DESCRIPTION: Initializes a new Dagger Function project with the specified SDK (Elixir) and project name. Note: Compatibility issues exist with `dagger` versions 0.11.6 and earlier when using the `main` branch runtime.
SOURCE: https://github.com/dagger/dagger/blob/main/sdk/elixir/README.md#_snippet_3

LANGUAGE: shell
CODE:
```
$ dagger init --sdk=elixir <name>
```

----------------------------------------

TITLE: PHP Dagger: Specifying a Default Path for Directory Input
DESCRIPTION: This PHP code snippet demonstrates how to use the `#[DefaultPath]` attribute on a `Directory` parameter in a Dagger function. It allows the module to access files from a specified path relative to or absolute from the `dagger.json` file's location or Git repository root. The example uses `.` to refer to the directory containing `dagger.json`.
SOURCE: https://github.com/dagger/dagger/blob/main/sdk/php/runtime/template/README.md#_snippet_14

LANGUAGE: php
CODE:
```
#[DaggerFunction]
public function myDaggerFunction(
    #[DefaultPath('.')]
    Directory $dir,
): Container {
    // ...
}
```

----------------------------------------

TITLE: Directory Method: withFiles
DESCRIPTION: Retrieves the current directory with multiple specified files copied to a given path. This method allows setting permissions for all copied files.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/api/reference/index.html#_snippet_168

LANGUAGE: APIDOC
CODE:
```
Method: withFiles - Directory!
  Arguments:
    path: String!
      Location where copied files should be placed (e.g., "/src").
    sources: [FileID!]!
      Identifiers of the files to copy.
    permissions: Int
      Permission given to the copied files (e.g., 0600).
```

----------------------------------------

TITLE: API: from method (PHP)
DESCRIPTION: Downloads a container image from the specified address and applies its state to the current container, overwriting any previous state.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Container.html#_snippet_48

LANGUAGE: APIDOC
CODE:
```
Method: Container from(string $address)
Description: Download a container image, and apply it to the container state. All previous state will be lost.
Parameters:
  $address: string
Return Value: Container
```

----------------------------------------

TITLE: API: exposedPorts method (PHP)
DESCRIPTION: Retrieves a list of all ports exposed by the container, including those inherited from the base image.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/reference/php/Dagger/Container.html#_snippet_46

LANGUAGE: APIDOC
CODE:
```
Method: array exposedPorts()
Description: Retrieves the list of exposed ports.
This includes ports already exposed by the image, even if not explicitly added with dagger.
Return Value: array
```

----------------------------------------

TITLE: Dagger: `Retry` Class API
DESCRIPTION: Documents the `Retry` class, used to configure retry policies for Dagger operations that might fail transiently, ensuring robustness.
SOURCE: https://github.com/dagger/dagger/blob/main/sdk/python/docs/connection.rst#_snippet_4

LANGUAGE: APIDOC
CODE:
```
class dagger.Retry:
  Description: Defines retry policies for Dagger operations.
```

----------------------------------------

TITLE: Service Type Definition
DESCRIPTION: Represents a content-addressed service providing TCP connectivity. It includes methods for retrieving endpoints, managing service lifecycle (start/stop), and creating network tunnels.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/static/api/reference/index.html#_snippet_296

LANGUAGE: APIDOC
CODE:
```
Service:
  endpoint: String! (Retrieves an endpoint that clients can use to reach this container. If no port is specified, the first exposed port is used. If none exist an error is returned. If a scheme is specified, a URL is returned. Otherwise, a host:port pair is returned.)
    Arguments:
      port: Int (The exposed port number for the endpoint)
      scheme: String (Return a URL with the given scheme, eg. http for http://)
  hostname: String! (Retrieves a hostname which can be used by clients to reach this container.)
  id: ServiceID! (A unique identifier for this Service.)
  ports: [Port!]! (Retrieves the list of ports provided by the service.)
  start: ServiceID! (Start the service and wait for its health checks to succeed. Services bound to a Container do not need to be manually started.)
  stop: ServiceID! (Stop the service.)
    Arguments:
      kill: Boolean (Immediately kill the service without waiting for a graceful exit)
  up: Void (Creates a tunnel that forwards traffic from the caller's network to this service.)
    Arguments:
      ports: [PortForward!] (List of frontend/backend port mappings to forward. Frontend is the port accepting traffic on the host, backend is the service port.)
      random: Boolean (Bind each tunnel port to a random port on the host.)
  withHostname: Service! (Configures a hostname which can be used by clients within the session to reach this container.)
    Arguments:
      hostname: String! (The hostname to use.)
```

----------------------------------------

TITLE: APIDOC: Dagger Tool - list_outputs
DESCRIPTION: Discovers outputs explicitly declared by the Dagger system. This tool should be used to identify the task to complete, as the goal is to save these outputs.
SOURCE: https://github.com/dagger/dagger/blob/main/core/llm_docs.md#_snippet_0

LANGUAGE: APIDOC
CODE:
```
list_outputs():
  description: Discover what outputs can be saved.
  purpose: Identify explicitly declared outputs.
  usage_notes: Your task is to work towards saving these outputs. Never end your turn without saving outputs.
```

----------------------------------------

TITLE: Dagger Module Function: field
DESCRIPTION: Defines a field within a Dagger object type. This function is used to specify properties or attributes of a Dagger object.
SOURCE: https://github.com/dagger/dagger/blob/main/sdk/python/docs/module.rst#_snippet_1

LANGUAGE: APIDOC
CODE:
```
field()
```

----------------------------------------

TITLE: Migrate Dagger Module from Vendored to Bundled SDK
DESCRIPTION: Provides commands to revert a Dagger module from using a local vendored SDK back to the bundled SDK. This involves removing the `sdk` directory, deleting the `@dagger.io/dagger` dependency from `package.json`, and then regenerating the module directory to use the default bundled SDK.
SOURCE: https://github.com/dagger/dagger/blob/main/docs/current_docs/configuration/modules.mdx#_snippet_14

LANGUAGE: shell
CODE:
```
rm -rf ./sdk

npm pkg delete "dependencies[@dagger.io/dagger]"

dagger develop
```

----------------------------------------

TITLE: Compile and Run Dagger Java Sample Without Building SDK
DESCRIPTION: These commands demonstrate how to compile and run a Dagger Java sample using a pre-built SDK JAR. It requires the SDK JAR to be in the classpath during compilation and execution, typically downloaded as an artifact from CI/CD workflows.
SOURCE: https://github.com/dagger/dagger/blob/main/sdk/java/README.md#_snippet_16

LANGUAGE: bash
CODE:
```
# Compile
javac -cp dagger-java-sdk-[version]-jar-with-dependencies.jar GetDaggerWebsite.java
# Run
java -cp dagger-java-sdk-[version]-jar-with-dependencies.jar:. GetDaggerWebsite
```