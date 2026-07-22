"""兼容入口；新版 Session 实现位于 src/chat_analysis/session_extractor.py。"""
import argparse

from src.chat_analysis.session_extractor import (
    ConversationGenerator,
    SingleTableSessionGenerator,
    generate_single_table_sessions,
)

__all__ = ["ConversationGenerator", "SingleTableSessionGenerator", "generate_single_table_sessions"]


def main() -> None:
    parser = argparse.ArgumentParser(description="从单张消息表生成高互动 Session")
    parser.add_argument("--single-table", action="store_true")
    parser.add_argument("--input", default="e_vdata_message_202511.csv")
    parser.add_argument("--output", default="output_202511/v2/interaction_sessions.json")
    parser.add_argument("--limit", type=int, default=120)
    args = parser.parse_args()
    if args.single_table:
        generate_single_table_sessions(args.input, args.output, args.limit)


if __name__ == "__main__":
    main()
