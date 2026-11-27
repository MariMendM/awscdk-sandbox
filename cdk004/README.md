[![Generic badge](https://img.shields.io/badge/Status-InWork-lavender.svg)](https://shields.io/)

# AWS 004: Strands Agent in Bedrock AgentCore Runtime, with CodePipeline for build and deploy

## Key words

**CodePipeline** (Code source from S3 + CodeBuild + Deploy target to CloudFormation) :black_small_square: **S3** (Bucket) :black_small_square: **ECR** (Repo, Lifecycle) :black_small_square: **KMS** (Key) :black_small_square: **Bedrock** (Runtime, Memory, Endpoint, models) :black_small_square: **Sagemaker AI** (Jupiter Notebook) :black_small_square: **IAM** (Roles, Policies) :black_small_square: **Docker** (dockerfile) :black_small_square: **Ollama** (local testing) :black_small_square: **CloudFormation** (Interface, Parameters, Resources, Outputs, Mappings) :black_small_square: **Strands** (Agent, FileSessionManager) :black_small_square: **Python**

## Content

* [Demo description](#demo-description)
* [Repo files overview](#repo-files-overview)
* [Preparing the environment](#preparing-the-environment)
  * [CodePipeline: preparing file with code for source stage](#codepipeline-preparing-file-with-code-for-source-stage)
  * [Creating AWS CloudFormation stack](#creating-aws-cloudformation-stack)
* [Notes and improvement opportunities](#notes-and-improvement-opportunities)
* [Testing](#testing)
* [Cleaning up](#cleaning-up)

```diff
# Reminder: all diagrams included in documentation are Draw.io's editable layered PNGs.
```

## Demo description

The main purpose of this demo is to have a Strands Agent built and deployed to AWS Bedrock AgentCore Runtime by IaC. A CloudFormation stack provisions a CodePipeline to: get source code files from an S3 Bucket; build the docker image over the python-strands code, pushing it into an KMS-encrypted ECR; and deploy/update the stack provisioning the Bedrock Agent Runtime to host the agent.

<p align="center"><img src="documents/architecture-diagram-summary.png" width="60%" height="60%"></p>

The Strands Agent acts as a "Queen music historian assistant", built over the 'Amazon Nova 2 Lite' as foundational model, and powered by datasets and custom tools generated with Gemini over requirements of what the agent should be able to answer. The agent includes a structured log class to provide CloudWatch with messages that can be further used with Log Insights. Two version are provided, with and without memory. Code is provided in Python.

> <details><summary>Expand for Agent diagram!</summary><img src="documents/architecture-agent-diagram.png"></details>

About the agent usage: it is configured to only respond about Queen's discography using the tools provided with the CSV dataset. Also, a cap of 4096 tokens was defined as default for the Agent class, which right now is not connected to any parameter configuration
 
:bangbang: Attention: This demo have costs, although not significant ones if running for just a couple of hours.


## Repo files overview

> NOTE: No CDK provided for this project!

* **documents/**: diagrams to support documentation;
* **cloudformation-pipeline.yml**:
  * ECR
    * 1 Repository
    * 1 KMS Key
  * Pipeline to get code from source, build docker image for Agent, and deploy it to Bedrock AgentCore Runtime
    * 1 S3 Bucket for artifacts
    * 1 CodeBuild
    * 1 CodePipeline
      * source stage: monitors the Bucket Artifacts for the upload of a zip file with source code
      * build stage: CodeBuild (build of agent's dockerfile)
      * deploy stage: creates/updates the Bedrock AgentCore Runtime stack, via CloudFormation, using the image from ECR
  * IAM roles
    * 1 CodePipeline role
    * 1 CodeBuild role
    * 1 Deployment role, for the CloudFormation step of CodePipeline
  * CloudFormation
    * Metadata Interface, Parameters (user input), Resources, Outputs
* **cloudformation-agent.yml**:
  * Bedrock
    * 1 AgentCore Runtime
    * 1 AgentCore Memory
  * IAM roles
    * 1 AgentCore Runtime role
    * 1 AgentCore Memory role
  * CloudWatch
    * 1 LogGroup for the Runtime
  * CloudFormation
    * Parameters (parameter overrides), Resources, Outputs, Mappings
* **buildspec.yml**:
  * CodeBuild yaml spec, defining what to run in each of the CodeBuild internal stages
    * pre build: logs in the ECR
    * build: builds the agent's docker image using provided dockerfile
    * post build: tags and pushes the built image, creating the 'imageDetail' file required for the CodePipeline Deploy stage
    * artifacts: exposes the 'imageDetail' and 'cloudformation-agent' (passed forward from the source) as artifacts for CodePipeline's next stage
* **agentcore/**
  * **runtime/**: the version of the Strands Agent <ins>without</ins> memory
    * **custom_cloudwatch_logger.py**: structured logger class created with Gemini over python's logging library, to ensure structured logging for CloudWatch (allowing further usage of CloudWatch Log Insights)
    * **dockerfile**: builds the agent's docker image to be stored in ECR
    * **queen_catalog.csv**: CSV file generated with Gemini, containing Queen's catalogue with information like albums, songs, writers, singers, years and genres, to serve as source information for the agent's Strands tools
    * **requirements.txt**: python dependencies
    * **strands_main_queen_catalog.py**: Strands agent main file, wrapping the agent in Bedrock app and providing the entry_point for invocations
    * **strands_agent_queen_catalog.py**: class QueenAgent, coded with some support of Claude AI, providing Agent creation/invocation logic, with some extra logging functions
    * **strands_tools_queen_catalog.py**: class QueenCatalogTools, created entirely with Gemini, providing tools to handle the catalogue of Queen's songs.
    * **sagemakerai-agent-playground.ipynb**: Jupiter Notebook exported from SageMaker AI, where code was developed/tested before be encapsulated in an BedrockAgentCoreApp for the AgentCore Runtime
  * **runtime_with_memory/**: the version of the Strands Agent <ins>with</ins> memory; same file structure
  * **manual_tests**:
    * **setup_python_env.sh**: script to create the python environment
    * **test_requirements.txt**: python dependencies
    * **test_runtime.py**: python code to be manually executed to test the classes QueenAgent/QueenCatalogTools; this file tests the classes for the agent <ins>without</ins> memory (no AWS deployment required, only Ollama locally installed); more details [here](agentcore/README.md)


## Preparing the environment

### CodePipeline: preparing file with code for source stage

<ins>SOURCE STAGE</ins>: The source code stage from the pipeline will be simplified by using a zip file manually dropped within an S3 Bucket instead of source code repos. This stage has 'PollForSourceChanges' set to true, so each upload of the file in the bucket will automatically trigger the pipeline.
The source code zipped file has to be prepared with the content of this GIT repository structured like follows:

```
    code.zip
    |___ agentcore/
         |___ COPY HERE THE FILES EITHER FROM 'agentcore/runtime' OR 'agentcore/runtime_with_memory' (the choice of the files defines whether Bedrock AgentCore Memory is used or not; it is always provisioned regardless)
    |___ buildspec.yml
    |___ cloudformation-agent.yml
```

Name it with the same value provided for the Stack variable 'Filename of zipped code to be uploaded to S3' (default value 'code.zip'). Then, manually upload it into to the artifacts bucket, whose name can be acquired from the outputs in the CloudFormation console, after cloudformation-pipeline.yml execution.

<ins>BUILD STAGE</ins>: Accomplished by CodeBuild, this stage creates the docker image for the Strands agent to be hosted in Bedrock AgentCore Runtime, pushing it to the ECR repository. As artifacts, it produces the 'imageDetail.json' file, storing the URI of the pushed container image (ECR URI + tag), also passing forward the file 'cloudformation-agent.yml' from the source. Both files are required by the deploy stage.

<ins>DEPLOY STAGE</ins>: This stage uses CloudFormation as Deploy Provider, getting the container image URI from the 'imageDetail.json' and injecting it along with other parameters as Parameter Overrides for the stack cloudformation-agent.yml, provisioning the Bedrock resources to host the agent.

> <details><summary>Expand for the CodePipeline Diagram and stages!</summary><img src="documents/codepipeline-diagram.png"></details>

### Creating AWS CloudFormation stack

Create the stack by uploading the 'cloudformation-pipeline.yml' into CloudFormation. Parameters:
* Environment Name: the name to be used for naming resources created by stack (default 'cdk004')
* Filename of zipped code to be uploaded to S3: file name of the zipped code explained in the previous section (default 'code.zip')
* Container name: the name to be used for the container images in ECR (default 'queen_catalog_agent')
* Agent name: the name to be used for the Bedrock Agent (default 'queen_catalog_agent')

## Notes and improvement opportunities

* There is no region hard-coded within CloudFormation Pipeline and Agent templates, fully parameterized to use the region of the deployment of the Stacks. The Pipeline stack deployment region then will define the region of the whole deployment.

* The artifacts bucket for the CodePipeline/CodeBuild is created within the Stack. This means that as soon as the pipeline is created, it already runs and fails, once the bucket is empty. After stack creation, the file 'code.zip' must be uploaded to the bucket.

* The SourceCode Stage of the pipeline has 'PollForSourceChanges' set to true, which indicates that the artifacts bucket will be polled for uploads. This is the legacy polling mechanism, being an (not recommended!) alternative approach to what was implemented in cdk003 (EventBridge rule over CloudTrail logs). This polling works by having CodePipeline periodically check if the defined S3 Object Key has been modified (by comparing the object's ETag or last modified timestamp). Being so, it is a bit slower to react to an uploaded file, and it is expected to have a delay when compared to cdk003 strategy.

* IAM roles, although very granular in their policies, are not extensively tested for least-privilege.

* ECR is configured with a Lifecycle Policy to keep only the last 5 images at the repository, but only images that have not been pulled for a period of time are eligible for expiration. ECR's recently-pulled protection window is not publicly documented with a fixed duration, but because of its existence, the repository will sometimes have more than 5 images.

* The Agent has some scope definitions in its prompt, with instructions to only respond data over the Queen's discography provided by the CSV and tools, but no extensive testing was performed about scope creep and hallucination. The agent could be improved by adding Strands and/or Bedrock guardrails, but this was not included in the scope of this demo.

* Amazon Bedrock AgentCore Runtime provides compute isolation by dedicating a separate microVM (CPU, memory, and filesystem) to each 'runtimeSessionId', whereas AgentCore Memory provides logical isolation within a shared resource by scoping short-term events to 'actorId/sessionId' and long-term facts to 'actorId'. So fundamentally, the application's architecture and design are responsible for authenticating users and dynamically manage runtimeSessionId/actorId/sessionId and to prevent cross-tenant data leaks. This demo only illustrates logical memory isolation via manual console payloads (actorId/sessionId) and does not enforce Runtime session isolation.

* For the Strands agent implementation, the version with no memory (agentcore/runtime folder) is completely stateless, having each prompt answered with no knowledge of the previous one due to the rebuild of the Agent at every request. This ensures no in-memory history is shared among multiple requests, at the cost of roughly a few hundred extra milliseconds for the rebuilding, acceptable for a demo.

* The agent container image is instrumented with OpenTelemetry. AgentCore Runtime agents use per-agent span delivery by default, with telemetry spans landing at agent-specific Log Group stream 'spans' instead of the shared 'aws/spans' Log Group from where its GenAI Observability dashboard reads from. To change the behaviour, the container has to configure the variable UNIFIED_TRACES_DESTINATION_ENABLED, telling Bedrock AgentCore Runtime to route the spans to the right shared centralized Log Group. This variable only has effect if the CloudWatch "transaction search" (panel settings, X-ray) is enabled, otherwise the spans will be routed to the agent-specific Log Group anyways.

* The agent container is instrumented with OpenTelemetry. By default, AgentCore Runtime sends the agent's telemetry spans to an agent-specific CloudWatch log group ('spans' log stream under Runtime's Log Group) instead of the shared 'aws/spans' group used by the GenAI Observability dashboard. In order to use the centralized dashboard, the container changes default's Bedrock Runtime routing behaviour by setting UNIFIED_TRACES_DESTINATION_ENABLED=0.
  * Set UNIFIED_TRACES_DESTINATION_ENABLED=0 in the container only have effect when Transaction Search in CloudWatch X-Ray settings is enabled for the account. If disabled, the default behaviour takes place.


## Testing

Instructions for manual testing of the Strands Agent classes can be found in [Agent's documentation](agentcore/README.md). For the testing in AWS:

* Create a CloudFormation stack for the cloudformation-pipeline.yml
* After stack gets completed, upload the 'code.zip' file (prepared according to the instructions laid before in this document) into the bucket created for the pipeline's artifacts (name of bucket in the outputs of the stack)
  * the pipeline will start running
* When CodePipeline finishes with success:
  * to test the agent:
    * go to the Bedrock AgentCore Console, Agents menu, and click over the provisioned agent
    * click 'Test Agent'
    * configure payload according to the version of the agent deployed, including any prompt about Queen discography (suggestions below)
      * payload for agent <ins>without</ins> memory:
        ```{"prompt": "Type prompt here"}```
      * payload for agent <ins>with</ins> memory:
        ```{"prompt": "Type prompt here", "sessionAttributes": {"actor_id": "user-123", "session_id": "s-00001111222233334444555566667777"} }```
    * click 'Run'

Prompt suggestions:
> "List all songs written by John Deacon" \
> "Find all Hard Rock tracks from 1974 where Freddie Mercury is the singer" \
> "What are the most predominant Queen genres?" \
> "Show me all ballads released between 1974 and 1977" \
> "Who wrote the most songs in the catalogue in the 80's?" \
> "Find all songs sung by Brian May" \
> "List all singers that are not members of the band" \

To test short-memory:
* TEST1) Retrieval of memory
  * with actor_id "actor1" and session_id "session1111-for-actor1" in payload:
    * run the prompt "Tell me how many songs each band member wrote"
    * run the prompt "Can you tell me the last questions I asked?"
    * what is expected:
      * for the 'no memory' agent the answer must be in the lines of "I don't know"
      * for the 'with memory' agent the answer must be in the lines of "The last questions were..."
* TEST1) Memory isolation (per session)
  * with actor_id "actor1" and session_id "session2222-for-actor1" in payload:
    * run the prompt "Can you tell me the last questions I asked?"
    * what is expected:
      * for the 'no memory' agent the answer must be in the lines of "I don't know"
      * for the 'with memory' agent the answer must be in the lines of "I don't know" (short memory doesn't have anything to retrieve for this session)

To test long-memory:
* TEST1) Retrieval of memory
  * with actor_id "actor1" and session_id "session1111-for-actor1" in payload:
    * run the prompt "My favourite member is Brian, can you tell me all songs written by him?"
    * run the prompt "List the songs written by my favourite band member", but changing session_id to "session2222-for-actor1" before running
    * what is expected:
      * for the 'no memory' agent the answer must be in the lines of "I don't know your favourite band member"
      * for the 'with memory' agent the answer must be in the lines of "Brian..."
* TEST2) Memory isolation (per actor)
  * after TEST1, with actor_id "actor2" and any session_id
    * run the prompt "List the songs written by my favourite band member"
    * what is expected:
      * for the 'no memory' agent the answer must be in the lines of "I don't know your favourite band member"
      * for the 'with memory' agent the answer must be in the lines of "I don't know your favourite band member" (this fact is only known for actor1)

To check observability:
    * The agent is instrumented with OpenTelemetry in the container, but can only be checked in CloudWatch's GenAI Observability panel if enabling "transaction search" for the account (incurring in extra cost).
      <p align="center"><img src="documents/img-cloudwatch-spans-genai.png" width="40%" height="40%"></p>
    *In case it is not enabled, the span generated can be seen at the LogStream named "spans" under the Bedrock Runtime LogGroup in CloudWatch.
      <p align="center"><img src="documents/img-cloudwatch-spans-logstream.png" width="40%" height="40%"></p>


## Cleaning up

* Delete stack created over cloudformation-agent.yml, and then the stack created over cloudformation-pipeline.yml, in this order. Only start pipeline deletion after to ensure that Agent stack was completely cleaned, otherwise, the CodePipeline role that handles CloudFormation creation/updates will be wiped out and the agent stack will not be removed without lots of manual intervention!
* Delete the ECR repository;
* Delete all the S3 artifacts bucket objects, and then the Bucket itself.
* Delete all CloudWatch Logs resources provisioned outside the stack (like the Bedrock AgentCore Runtime LogGroup, provisioned by the Runtime itself outside CloudFormation reach)

Note: ECR and Bucket are protected by deletion policy 'RetainExceptOnCreate'. If the stack fails during creation, they will get deleted, but both will need manual deletion once used.

:bulb: TIP! All resources created by the stacks have an 'Environment' tag applied with the name specified in the CloudFormation's Input Parameter, having names that also include this same value. AWS Resource Explorer can be used to check for resources that need manual exclusion.