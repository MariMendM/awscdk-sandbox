# Example payload for the AgentCore console test window:
#  {
#    "prompt": "Which songs did Brian May write in 1975?",
#  }

from bedrock_agentcore.runtime import BedrockAgentCoreApp
from strands_tools_queen_catalog import QueenCatalogTools
from strands_agent_queen_catalog import QueenAgent
import logging
import os

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

#Initializing the agentcore app
app = BedrockAgentCoreApp()

#Initializing the class-based strands tools
catalog = QueenCatalogTools("queen_catalog.csv")

#Initializing the Queen agent
queen_agent = QueenAgent(
    catalog = catalog,
    model_id = os.environ["BEDROCK_MODEL_ID"], #injected by CloudFormation as a runtime environment variable
    region = os.environ.get("AWS_REGION", os.environ.get("AWS_DEFAULT_REGION", "us-east-1")), #defined by Bedrock Runtime
)

#Informing entrypoint for the AgentCore runtime to call /invocations
@app.entrypoint
def strands_agent_bedrock(payload):
    # user_input = payload.get("prompt")
    # response = agent(user_input)
    # return response.message['content'][0]['text']
    return queen_agent.invoke(payload)

#Giving AgentCore Runtime the control to run the app
if __name__ == "__main__":
    app.run()