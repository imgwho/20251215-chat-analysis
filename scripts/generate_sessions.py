import argparse
import _bootstrap  # noqa: F401

from chat_analysis.session_extractor import generate_single_table_sessions


def main() -> None:
    parser = argparse.ArgumentParser(description="生成真实互动 Session")
    parser.add_argument("--input", default="e_vdata_message_202511.csv")
    parser.add_argument("--output", default="output_202511/v2/interaction_sessions.json")
    parser.add_argument("--limit", type=int, default=120)
    args = parser.parse_args()
    generate_single_table_sessions(args.input, args.output, args.limit)


if __name__ == "__main__":
    main()
