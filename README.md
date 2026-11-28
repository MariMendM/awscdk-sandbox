# AWS Sandbox Projects

This repo started as a sandbox for demos of AWS CDK, but it turn out to be simply a sandbox for AWS services and integrations. All projects will have a CloudFormation template to deploy the proposed stacks, but only some will also have the respective CDK included (the ones that have a "Constructs" description).

<!--How to use badges?

The static badge accepts a single required path parameter which encodes either:
- Label grey (any text), message (you like) and color of the message, all separated by a dash
  Example: https://img.shields.io/badge/any_text-you_like-blue
- Message (just the message) and color of the message, separated by a dash
  Example: https://img.shields.io/badge/just_the_message-8A2BE2
- Colors can be names (yellow, green...) or codes (8A2BE2...)
-->

See [Wiki](https://github.com/MariMendM/awscdk-sandbox/wiki) for more content and the list of all tools and AWS services used across projects!

---

## CDK001
[![Generic badge](https://img.shields.io/badge/Status-Finished-green.svg)](https://shields.io/)

**Purpose:** Provisions a VPC, with some subnets and gateways required for proper routing (documentation [here](cdk001/README.md)).

<p align="center"><img src="cdk001/documents/archict-diagram-summary.png" width="60%" height="60%"></p>

**Services:** VPC (Subnets, Route Tables, NACLs, Internet Gateway)

**Constructs:** @aws-cdk/core :black_small_square: @aws-cdk/aws-ec2

---

## CDK002
[![Generic badge](https://img.shields.io/badge/Status-Fixing_CDK,_CFN_ok-red.svg)](https://shields.io/)

**Purpose:** Provisions a stack with a private S3 bucket and some IAM users configured to access it according to user policy chosen for each. AWS CLI or CyberDuck can be used for testing, configured with protocol Amazon S3. (documentation [here](cdk002/README.md)).

**Services:** S3 :black_small_square: IAM (ManagedPolicy, PolicyStatement, Group, User, AccessKey) :black_small_square: CloudFormation (Interface, Parameters, Resources, Outputs, Conditions)

**Constructs:** @aws-cdk/core (CfnOutput) :black_small_square: @aws-cdk/aws-s3 (Bucket) :black_small_square: @aws-cdk/aws-iam (ManagedPolicy, PolicyStatement, Group, User, CfnAccessKey)

---

## CDK003
[![Generic badge](https://img.shields.io/badge/Status-Finished-green.svg)](https://shields.io/)

**Purpose:** Provisions an AWS CodePipeline that builds a Docker image for a C++ REST API, pushes it into ECR, and deploys it to a private ECS. (documentation [here](cdk003/README.md)).

<p align="center"><img src="cdk003/documents/archict-diagram-summary.png" width="60%" height="60%"></p>

**Services:** CodePipeline (S3 Source Action + CodeBuild + ECS Deploy Action) :black_small_square: S3 (Bucket, PolicyBucket) :black_small_square: ECR :black_small_square: ECS (Cluster, Service, Task Definition) :black_small_square: ELB (Application Balancer, Listener, Target Group) :black_small_square: EventBridge (Rule) :black_small_square: CloudTrail (Trail) :black_small_square: VPC (Subnets, Route Tables, NACLs, SGs, Internet Gateway, NAT Gateway) :black_small_square: IAM (Roles, Policies) :black_small_square: Docker (dockerfile) :black_small_square: CloudFormation (Interface, Parameters, Resources, Outputs, Conditions, Transforms)

**Constructs:** No CDK for this demo

---

## CDK004
[![Generic badge](https://img.shields.io/badge/Status-Finished-green.svg)](https://shields.io/)

**Purpose:** Provisions an AWS CodePipeline that builds a Docker image for a python Strands Agent, pushes it to a KMS-encrypted ECR repository, and deploys it to Amazon Bedrock AgentCore Runtime via CloudFormation (documentation [here](cdk004/README.md)). Hosted on AgentCore Runtime, the agent acts as a "Queen Discography Catalogue Assistant" powered by datasets and python custom tools generated with Gemini. Two versions for the agent are provided, one with no memory, and one backed by AgentCore Memory for short/long-term memories. Testing scripts for local manual testing are also included, backed by Ollama models and Strands FileSessionManager simulating AWS Bedrock Memory resources.

<p align="center"><img src="cdk004/documents/architecture-diagram-summary.png" width="60%" height="60%"></p>

**Services:** CodePipeline (S3 Source Action + CodeBuild + CloudFormation Deploy Action) :black_small_square: S3 (Bucket) :black_small_square: ECR (Repo, Lifecycle) :black_small_square: KMS (Key) :black_small_square: Bedrock (Runtime, Memory, Endpoint) :black_small_square: Sagemaker AI (Jupiter Notebook) :black_small_square: IAM (Roles, Policies) :black_small_square: Docker (dockerfile) :black_small_square: Ollama (local testing) :black_small_square: CloudFormation (Interface, Parameters, Resources, Outputs, Mappings)

**Constructs:** No CDK for this demo
