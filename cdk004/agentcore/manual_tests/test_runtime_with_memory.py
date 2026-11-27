# Local test of the QueenAgent logic, with no AWS at all:
#  - model: a local Ollama model instead of Bedrock Nova
#  - short-term memory: Strands FileSessionManager (JSON files in ./local_sessions) instead of AgentCore Memory
#  - long-term semantic memory: NOT available locally
#
# Setup (once):
#   1. Navigate to folder /manual_tests and run ./setup_python_env.sh (activate environment after installing it)
#   2. Install Ollama in the environment (https://ollama.com) and pull a model that supports tool calling (the same passed as arg):
#      >>> curl -fsSL https://ollama.com/install.sh -o .venv/bin/install_ollama.sh
#      >>> chmod +x .venv/bin/install_ollama.sh && ./.venv/bin/install_ollama.sh
#      >>> ollama pull qwen3:8b
#   3. Navigate back to the folder /agentcore; run "python3 -m manual_tests.test_runtime" (pass args accordingly)

from strands.models.ollama import OllamaModel
from strands.session.file_session_manager import FileSessionManager
from runtime_with_memory.strands_tools_queen_catalog import QueenCatalogTools
from runtime_with_memory.strands_agent_queen_catalog import QueenAgent
from pathlib import Path
import argparse
import logging

ollama_model_default = "qwen3:8b"

current_folder_path = Path(__file__).resolve().parent
tools_csv_filename = current_folder_path.parent / "runtime_with_memory" / "queen_catalog.csv"

def main():
    parser = argparse.ArgumentParser(description="Run QueenAgent locally with Ollama and file-based session memory")
    parser.add_argument("--prompt", help="Single prompt to send; omit for an interactive chat")
    parser.add_argument("--actor", default="local_tester", help="actor_id sent in sessionAttributes")
    parser.add_argument("--session", default="local-session-001", help="session_id sent in sessionAttributes")
    parser.add_argument("--model", default=ollama_model_default, help="Ollama model id (must support tool calling)")
    parser.add_argument("--ollama-host", default="http://localhost:11434", help="Ollama server URL")
    parser.add_argument("--storage-dir", default="./local_sessions", help="Folder for the local session files")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

    #Building the agent with model/memory factories for QueenAgent class (not using Bedrock model_id/memory_id/region parameters will define usage of factories)
    queen_agent = QueenAgent(
        catalog = QueenCatalogTools(tools_csv_filename),
        model_factory =
            lambda: OllamaModel(host=args.ollama_host, model_id=args.model),
        #One folder per actor, so different actors never share conversation history
        session_manager_factory =
            lambda actor_id, session_id: FileSessionManager(
                session_id = session_id,
                storage_dir = f"{args.storage_dir}/{actor_id}",
            ),
    )

    def invoke(prompt):
        payload = {
            "prompt": prompt,
            "sessionAttributes": {"actor_id": args.actor, "session_id": args.session},
        }
        #context=None: there is no AgentCore runtime context locally
        return queen_agent.invoke(payload, context=None)

    if args.prompt:
        print(invoke(args.prompt))
        return

    print(f"Chatting as actor_id={args.actor} session_id={args.session} (empty line or Ctrl+C to quit)")
    try:
        while True:
            prompt = input("\nYou: ").strip()
            if not prompt:
                break
            print(f"\nAgent: {invoke(prompt)}")
    except (KeyboardInterrupt, EOFError):
        pass


if __name__ == "__main__":
    main()
