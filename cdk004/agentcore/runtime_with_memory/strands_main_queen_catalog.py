# Example payload for the AgentCore console test window:
#  {
#    "prompt": "My favourite Queen member is Brian May. Which songs did he write in 1975?",
#    "sessionAttributes": {
#      "session_id": "session-1111222233334444555566667777",
#      "actor_id": "queen_fan"
#    }
#  }

from bedrock_agentcore.runtime import BedrockAgentCoreApp
from strands_tools_queen_catalog import QueenCatalogTools
from strands_agent_queen_catalog import QueenAgent
from custom_cloudwatch_logger import CustomCloudWatchLogger
import traceback
import os

logger = CustomCloudWatchLogger(name=__name__, default_fields={"agent_name": "queen_catalog_agent"})

#Initializing the AgentCore app
app = BedrockAgentCoreApp()

#Initializing the class-based strands tools
catalog = QueenCatalogTools("queen_catalog.csv")

#Initializing the Queen agent with memory
queen_agent = QueenAgent(
    catalog = catalog,
    model_id = os.environ["BEDROCK_MODEL_ID"], #injected by CloudFormation as a runtime environment variable
    memory_id = os.environ["AGENTCORE_MEMORY_ID"], #injected by CloudFormation as a runtime environment variable
    region = os.environ.get("AWS_REGION", os.environ.get("AWS_DEFAULT_REGION", "us-east-1")), #defined by Bedrock Runtime
)

#Informing entrypoint for the AgentCore runtime to call /invocations
@app.entrypoint
def strands_agent_bedrock(payload, context):
    try:
        return queen_agent.invoke(payload, context)
    except Exception as e:
        logger.error("Problem invoking agent", error=str(e), exc_info=True)
        raise

#Giving AgentCore Runtime the control to run the app
if __name__ == "__main__":
    app.run()
