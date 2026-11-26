# Example queries the agent can answer:
#  agent("List all songs written by John Deacon.")
#  agent("Find all Hard Rock tracks from 1974 where Freddie Mercury is the singer.")
#  agent("How many songs are on each album in the dataset?")
#  agent("Show me all ballads released between 1974 and 1977.")
#  agent("Who wrote the most songs in the catalog between 1973 and 1979?")

from strands import Agent
from strands.models import BedrockModel
from custom_cloudwatch_logger import CustomCloudWatchLogger
import json
import logging

logger = CustomCloudWatchLogger(name=__name__, default_fields={"agent_name": "queen_catalog_agent"})

class QueenAgent:
    """ Queen Discography Catalog Assistant

    * Hosting at AWS Bedrock AgentCore: requires input parameters model_id / region
    * Testing locally: requires model_factory to replace AWS model (scripts at tests folder)

    Example of queries the agent can answer:
        "List all songs written by John Deacon."
        "Find all Hard Rock tracks from 1974 where Freddie Mercury is the singer."
        "How many songs are on each album in the dataset?"
        "Show me all ballads released between 1974 and 1977."
        "Who wrote the most songs in the catalog between 1973 and 1979?"
    """

    #Agent's prompt
    SYSTEM_PROMPT = (
        "You are a Queen Discography Catalog Assistant."
        "Your source of truth is the data returned by your catalog tools."
        "STRICT RULES:"
        "1. Answer ONLY questions that can be directly answered using data returned by your CSV tools."
        "2. If the user asks about band members' personal lives, biographies, or anything not related to discography, refuse it."
        "3. Every claim in your response must come directly from a tool result, do not guess or invent data."
    )

    def __init__(self, catalog, model_id=None, max_tokens=4096, region=None, model_factory=None):
        """
          - AWS Bedrock AgentCore (default): requires model_id / region
          - Local testing: requires model_factory to replace AWS model, e.g.:
              model_factory = lambda: OllamaModel(...)
        """
        if model_id and region:
            #Ensuring None for the test factory, because if it has values, it'll break the 'AWS as default' logic
            self.model_factory = None
        elif model_factory:
            self.model_factory = model_factory
        else:
            raise ValueError("QueenAgent: Specify either model_id/region (AWS Bedrock AgentCore) OR model_factory (Local Testing)")
        self.model_id = model_id
        self.max_tokens = max_tokens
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

    @staticmethod
    def _log_invocation_summary(turn_messages, response, max_input_chars=300):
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

    def build_agent(self):
        """Create a Strands agent bound to memory for the given actor/session"""
        return Agent(
            model = self._create_model(), #Either BedrockModel or Local Testing model
            tools = [self.catalog.search_queen_songs, self.catalog.get_catalog_stats],
            system_prompt = self.SYSTEM_PROMPT,
            #callback_handler = stopping Strands from streaming to stdout, silencing console/log printing like model text chunks, reasoning... (CloudWatch unstructured logging) 
            callback_handler = None,
        )

    def invoke(self, payload):
        """Handle one AgentCore invocation and return the agent's text answer"""
        user_input = payload.get("prompt")
        if not user_input:
            return "QueenAgent: Missing 'prompt' in the payload!"

        #Builds a new agent per invocation
        agent = self.build_agent()

        #Invoking agent...
        logger.info("Invocation data", prompt=user_input)
        response = agent(user_input)
        #... and then logging summary of the invocation for this turn
        self._log_invocation_summary(agent.messages, response)

        #Join all text blocks of the final message and logs
        # { "role": "assistant", "content": [ {"text": "..."}, {"text": "..."}, ... ] }
        response_final = "".join(block.get("text", "") for block in response.message["content"] if "text" in block)
        logger.info("Agent response", answer=response_final)

        return response_final