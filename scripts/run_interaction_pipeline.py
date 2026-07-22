import argparse
import _bootstrap  # noqa: F401

from chat_analysis.config import load_project_config
from chat_analysis.session_extractor import generate_single_table_sessions
from chat_analysis.topic_extractor import run


def main() -> None:
    config = load_project_config().get("interaction_pipeline", {})
    parser = argparse.ArgumentParser(description="运行完整单表互动聊点流水线")
    parser.add_argument("--input", default="e_vdata_message_202511.csv")
    parser.add_argument("--session-limit", type=int, default=config.get("candidate_limit", 120))
    parser.add_argument("--ai-limit", type=int, default=config.get("ai_candidate_limit", 80))
    parser.add_argument("--batch-size", type=int, default=config.get("batch_size", 8))
    args = parser.parse_args()
    session_path = "output_202511/v2/interaction_sessions.json"
    generate_single_table_sessions(args.input, session_path, args.session_limit)
    run(session_path, "output_202511/v2/topics.json", "output_202511/v2/topics.md", args.ai_limit, args.batch_size)


if __name__ == "__main__":
    main()
