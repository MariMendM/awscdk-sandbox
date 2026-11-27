# Example queries the agent can answer:
#  agent("List all songs written by John Deacon.")
#  agent("Find all Hard Rock tracks from 1974 where Freddie Mercury is the singer.")
#  agent("How many songs are on each album in the dataset?")
#  agent("Show me all ballads released between 1974 and 1977.")
#  agent("Who wrote the most songs in the catalog between 1973 and 1979?")

from strands import Agent
from strands.models import BedrockModel

from bedrock_agentcore.memory.integrations.strands.config import AgentCoreMemoryConfig, RetrievalConfig
from bedrock_agentcore.memory.integrations.strands.session_manager import AgentCoreMemorySessionManager
from custom_cloudwatch_logger import CustomCloudWatchLogger
import json

logger = CustomCloudWatchLogger(name=__name__, default_fields={"agent_name": "queen_catalog_agent"})

class QueenAgent:
    """ Queen Discography Catalog Assistant backed by Bedrock AgentCore Memory

    * Short-term memory: each message is stored as an event for actor_id/session_id, and earlier
    messages are loaded into the conversation when the agent is created
    * Long-term memory: the SemanticMemoryStrategy (cloudformation-agent.yml) extracts facts from those
    events asynchronously, and retrieves them as context for each user turn

    * Hosting at AWS Bedrock AgentCore: requires input parameters model_id / memory_id / region
    * Testing locally: requires model_factory / session_manager_factory to replace AWS model and memory (scripts at tests folder)

    Example of queries the agent can answer:
        "List all songs written by John Deacon."
        "Find all Hard Rock tracks from 1974 where Freddie Mercury is the singer."
        "How many songs are on each album in the dataset?"
        "Show me all ballads released between 1974 and 1977."
        "Who wrote the most songs in the catalog between 1973 and 1979?"
    """

    #Long-term memory namespace, must match the SemanticMemoryStrategy in cloudformation-agent.yml
    SEMANTIC_FACTS_NAMESPACE = "/users/{actorId}/facts"

    #Agent's prompt
    SYSTEM_PROMPT = (
        "You are a Queen Discography Catalog Assistant."
        "Your source of truth is the data returned by your catalog tools."
        "STRICT RULES:"
        "1. Answer ONLY questions that can be directly answered using data returned by your CSV tools."
        "2. If the user asks about band members' personal lives, biographies, or anything not related to discography, refuse it."
        "3. Every claim in your response must come directly from a tool result, do not guess or invent data."
        "MEMORY: You may receive context retrieved from long-term memory with facts about the user making the request (for example their favourite band member or genre). Use it only to personalize which catalog data you look up and how you present it."
    )

    def __init__(self, catalog, model_id=None, max_tokens=4096, memory_id=None, region=None, model_factory=None, session_manager_factory=None):
        """
          - AWS Bedrock AgentCore (default): requires model_id / memory_id / region
          - Local testing: requires model_factory / session_manager_factory to replace AWS model and memory, e.g.:
              model_factory = lambda: OllamaModel(...)
              session_manager_factory = lambda actor_id, session_id: FileSessionManager(...)
        """
        if model_id and memory_id and region:
            #Ensuring None for the test factories, because if they have values, they'll break the 'AWS as default' logic
            self.model_factory = None
            self.session_manager_factory = None
        elif model_factory and session_manager_factory:
            self.model_factory = model_factory
            self.session_manager_factory = session_manager_factory
        else:
            raise ValueError("QueenAgent: Specify either model_id/memory_id/region (AWS Bedrock AgentCore) OR model_factory/session_manager_factory (Local Testing)")
        self.model_id = model_id
        self.max_tokens = max_tokens
        self.memory_id = memory_id
        self.region = region
        self.catalog = catalog

    def _create_model(self):
        """Model for the agent: the injected factory (local testing) or Bedrock (default)"""
        if self.model_factory is not None:
            return self.model_factory()
        return BedrockModel(
            model_id = self.model_id,
            region_name = self.region,
            max_tokens = self.max_tokens, #max_tokens = thinking + final answer + tool calls, capping outputTokens
            additional_request_fields = {"reasoningConfig": {"type": "disabled"}}, #configured for Amazon Nova Lite, can differ for other foundational models
        )

    def _create_session_manager(self, actor_id, session_id):
        """Session manager for the agent: the injected factory (local testing) or AgentCore Memory (default)"""
        if self.session_manager_factory is not None:
            return self.session_manager_factory(actor_id, session_id)

        memory_config = AgentCoreMemoryConfig(
            memory_id = self.memory_id,
            actor_id = actor_id,
            session_id = session_id,
            #Long-term semantic memory: relevant facts are retrieved and added as context to each user turn
            retrieval_config = {
                self.SEMANTIC_FACTS_NAMESPACE: RetrievalConfig(top_k=5, relevance_score=0.3),
            },
        )
        return AgentCoreMemorySessionManager(
            agentcore_memory_config = memory_config,
            region_name = self.region,
        )

    @staticmethod
    def _log_invocation_summary(turn_messages, response, actor_id, session_id, max_input_chars=300):
        """
        Log JSON line per invocation with the tools used and the token usage
        """
        try:
            #"tool_calls": [{"name": "search_queen_songs", "input": "{\"writer\": \"John Deacon\"}"}, ...]
            tool_calls = []
            for message in turn_messages:
                if message.get("role") != "assistant":
                    continue
                for block in message.get("content", []):
                    if "toolUse" in block:
                        tool_input = json.dumps(block["toolUse"].get("input", {}), default=str)
                        tool_calls.append({"name": block["toolUse"].get("name"), "input": tool_input[:max_input_chars]})

            metrics = response.metrics

            #"tool_stats": {"search_queen_songs": {"calls": 1, "success": 1, "errors": 0, "seconds": 0.123}},
            tool_stats = {
                name: {
                    "calls": tool_metric.call_count,
                    "success": tool_metric.success_count,
                    "errors": tool_metric.error_count,
                    "seconds": round(tool_metric.total_time, 3),
                }
                for name, tool_metric in metrics.tool_metrics.items()
            }

            summary = {
                "actor_id": actor_id,
                "session_id": session_id,
                "stop_reason": response.stop_reason,
                "cycles": metrics.cycle_count,
                "tool_calls": tool_calls,
                "tool_stats": tool_stats,
                "tokens": dict(metrics.accumulated_usage), #"tokens": {"inputTokens": 900, "outputTokens": 80, "totalTokens": 980}}
            }
            logger.info("Invocation summary", **summary)
        except Exception as e:
            #Logging must never break the answer to the user
            logger.error("Problem building invocation summary", error=str(e), exc_info=True)

    def resolve_memory_ids(self, payload, context):
        """ Resolve actor_id and session_id for memory from the payload contract:
              {"prompt": "...", "sessionAttributes": {"actor_id": "...", "session_id": "..."}}
        """
        session_attributes = payload.get("sessionAttributes") or {}

        actor_id = session_attributes.get("actor_id") or ""
        session_id = (
            session_attributes.get("session_id")
            or ""
        )
        return actor_id, session_id

    def build_agent(self, actor_id, session_id):
        """Create a Strands agent bound to memory for the given actor/session"""
        return Agent(
            model = self._create_model(), #Either BedrockModel or Local Testing model
            tools = [self.catalog.search_queen_songs, self.catalog.get_catalog_stats],
            session_manager = self._create_session_manager(actor_id, session_id), #Either Bedrock or Local Testing Session Memory
            system_prompt = self.SYSTEM_PROMPT,
            #callback_handler = stopping Strands from streaming to stdout, silencing console/log printing like model text chunks, reasoning... (CloudWatch unstructured logging) 
            callback_handler = None,
        )
        
        
    def invoke(self, payload, context):
        """Handle one AgentCore invocation and return the agent's text answer"""
        user_input = payload.get("prompt")
        if not user_input:
            logger.info("Not invoking", error="Missing 'prompt' in the payload")
            return "QueenAgent: Missing 'prompt' in the payload!"

        actor_id, session_id = self.resolve_memory_ids(payload, context)
        if not actor_id or not session_id:
            logger.info("Not invoking", error="Missing 'actor_id' and/or 'session_id' in the 'sessionAttributes' of the payload")
            return "QueenAgent: Missing 'actor_id' and/or 'session_id' in the 'sessionAttributes' of the payload!"

        #Builds a new agent per invocation, because actor_id/session_id can change between calls
        agent = self.build_agent(actor_id, session_id)

        #At this point, AgentCoreMemorySessionManager loaded earlier turns from memory into agent.messages, so remembering where this turn starts...
        history_length = len(agent.messages)
        #... before invoking agent
        logger.info("Invocation data", prompt=user_input, actor_id=actor_id, session_id=session_id)
        response = agent(user_input)
        #... and then logging summary of the invocation ONLY for this turn (from 'history_length' forward)
        self._log_invocation_summary(agent.messages[history_length:], response, actor_id, session_id)

        #Join all text blocks of the final message and logs
        # { "role": "assistant", "content": [ {"text": "..."}, {"text": "..."}, ... ] }
        response_final = "".join(block.get("text", "") for block in response.message["content"] if "text" in block)
        logger.info("Agent response", answer=response_final)

        return response_final