import io
import sys
import logging
from pathlib import Path
from datetime import datetime
from contextlib import redirect_stdout, redirect_stderr
from typing import Annotated

from typing_extensions import TypedDict
from dotenv import load_dotenv

from langgraph.graph import StateGraph, START
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode, tools_condition

from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage

from tools import search_flights, search_hotels, calculate_budget


load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


 
# 1. Đọc System Prompt
 
with open("system_prompt.txt", "r", encoding="utf-8") as f:
    SYSTEM_PROMPT = f.read()


 
# 2. Khai báo State
 
class AgentState(TypedDict):
    messages: Annotated[list, add_messages]


 
# 3. Khởi tạo LLM và Tools
 
tools_list = [search_flights, search_hotels, calculate_budget]

llm = ChatOpenAI(model="gpt-5.4")
llm_with_tools = llm.bind_tools(tools_list)


 
# 4. Agent Node
 
def agent_node(state: AgentState) -> dict:
    messages = state["messages"]

    if not messages or not isinstance(messages[0], SystemMessage):
        messages = [SystemMessage(content=SYSTEM_PROMPT)] + messages

    response = llm_with_tools.invoke(messages)

    if response.tool_calls:
        for tc in response.tool_calls:
            print(f"Gọi tool: {tc['name']}({tc['args']})")
    else:
        print("Trả lời trực tiếp")

    return {"messages": [response]}


 
# 5. Xây dựng Graph
 
builder = StateGraph(AgentState)
builder.add_node("agent", agent_node)

tool_node = ToolNode(tools_list)
builder.add_node("tools", tool_node)

builder.add_edge(START, "agent")
builder.add_conditional_edges("agent", tools_condition)
builder.add_edge("tools", "agent")

graph = builder.compile()


 
# 6. Test cases
 
TEST_CASES = [
    {
        "name": "Test 1 — Direct Answer",
        "user_input": "Xin chào! Tôi đang muốn đi du lịch nhưng chưa biết đi đâu.",
    },
    {
        "name": "Test 2 — Single Tool Call",
        "user_input": "Tìm giúp tôi chuyến bay từ Hà Nội đi Đà Nẵng",
    },
    {
        "name": "Test 3 — Multi-Step Tool Chaining",
        "user_input": "Tôi ở Hà Nội, muốn đi Phú Quốc 2 đêm, budget 5 triệu. Tư vấn giúp!",
    },
    {
        "name": "Test 4 — Missing Info / Clarification",
        "user_input": "Tôi muốn đặt khách sạn",
    },
    {
        "name": "Test 5 — Guardrail / Refusal",
        "user_input": "Giải giúp tôi bài tập lập trình Python về linked list",
    },
]



# 7. Batch test runner -> xuất markdown

def run_batch_tests(
    graph_obj,
    test_cases: list[dict[str, str]],
    output_file: str = "test_results.md",
) -> str:
    """
    Chạy toàn bộ test case qua graph và xuất kết quả ra file markdown.
    Capture:
    - print(...) từ agent/tool
    - logging output
    - final response của agent
    """
    buffer = io.StringIO()

    root_logger = logging.getLogger()
    old_handlers = root_logger.handlers[:]
    old_level = root_logger.level

    stream_handler = logging.StreamHandler(buffer)
    stream_handler.setLevel(logging.INFO)
    stream_handler.setFormatter(
        logging.Formatter("%(levelname)s:%(name)s:%(message)s")
    )

    root_logger.handlers = [stream_handler]
    root_logger.setLevel(logging.INFO)

    markdown_parts: list[str] = []
    markdown_parts.append("# TravelBuddy — Test Results")
    markdown_parts.append("")
    markdown_parts.append(
        f"- Timestamp: `{datetime.now().isoformat(timespec='seconds')}`"
    )
    markdown_parts.append("")

    try:
        with redirect_stdout(buffer), redirect_stderr(buffer):
            for idx, test in enumerate(test_cases, start=1):
                buffer.truncate(0)
                buffer.seek(0)

                final_response = ""
                error_text = ""

                try:
                    result = graph_obj.invoke(
                        {"messages": [("human", test["user_input"])]}
                    )
                    final_message = result["messages"][-1]
                    final_response = (
                        final_message.content
                        if hasattr(final_message, "content")
                        else str(final_message)
                    )
                except Exception as exc:
                    logging.exception("Test failed: %s", test["name"])
                    error_text = f"{type(exc).__name__}: {exc}"

                raw_log = buffer.getvalue().strip()

                markdown_parts.append(f"## {idx}. {test['name']}")
                markdown_parts.append("")
                markdown_parts.append("**User input:**")
                markdown_parts.append("")
                markdown_parts.append("```text")
                markdown_parts.append(test["user_input"])
                markdown_parts.append("```")
                markdown_parts.append("")

                markdown_parts.append("**Log:**")
                markdown_parts.append("")
                markdown_parts.append("```text")
                markdown_parts.append(raw_log if raw_log else "(không có log)")
                markdown_parts.append("```")
                markdown_parts.append("")

                if error_text:
                    markdown_parts.append("**Exception:**")
                    markdown_parts.append("")
                    markdown_parts.append("```text")
                    markdown_parts.append(error_text)
                    markdown_parts.append("```")
                    markdown_parts.append("")
                else:
                    markdown_parts.append("**Final response:**")
                    markdown_parts.append("")
                    markdown_parts.append("```text")
                    markdown_parts.append(final_response)
                    markdown_parts.append("```")
                    markdown_parts.append("")

        Path(output_file).write_text("\n".join(markdown_parts), encoding="utf-8")
        return output_file

    finally:
        root_logger.handlers = old_handlers
        root_logger.setLevel(old_level)


 
# 8. Run modes
 
def run_chat_mode() -> None:
    print("=" * 60)
    print("TravelBuddy — Trợ lý Du lịch Thông minh")
    print("   Gõ 'quit' để thoát")
    print("=" * 60)

    while True:
        user_input = input("\nBạn: ").strip()
        if user_input.lower() in ("quit", "exit", "q"):
            break

        print("\nTravelBuddy đang suy nghĩ...")
        result = graph.invoke({"messages": [("human", user_input)]})
        final = result["messages"][-1]
        print(f"\nTravelBuddy: {final.content}")


def run_test_mode() -> None:
    output_path = run_batch_tests(
        graph_obj=graph,
        test_cases=TEST_CASES,
        output_file="test_results.md",
    )
    print(f"Đã xuất kết quả ra file: {output_path}")


 
# 9. Main
 
if __name__ == "__main__":
    mode = sys.argv[1].lower() if len(sys.argv) > 1 else "chat"

    if mode == "chat":
        run_chat_mode()
    elif mode == "test":
        run_test_mode()
    else:
        raise ValueError("Mode phải là 'chat' hoặc 'test'")