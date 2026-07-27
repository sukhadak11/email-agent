"""Wire the nodes into a graph. Routing decisions live inside the nodes
(via Command(goto=...)), so the edges here are just the essential,
always-true connections."""

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import StateGraph, START, END
from langgraph.types import RetryPolicy

from nodes import (
    read_email,
    classify_intent,
    search_documentation,
    bug_tracking,
    draft_response,
    human_review,
    make_send_reply,
)
from state import EmailAgentState


def build_graph(gmail_service):
    workflow = StateGraph(EmailAgentState)

    workflow.add_node("read_email", read_email)
    workflow.add_node("classify_intent", classify_intent)
    workflow.add_node(
        "search_documentation", search_documentation,
        retry_policy=RetryPolicy(max_attempts=3, initial_interval=1.0),
    )
    workflow.add_node("bug_tracking", bug_tracking)
    workflow.add_node("draft_response", draft_response)
    workflow.add_node("human_review", human_review)
    workflow.add_node("send_reply", make_send_reply(gmail_service))

    workflow.add_edge(START, "read_email")
    workflow.add_edge("read_email", "classify_intent")
    workflow.add_edge("send_reply", END)

    # Checkpointer is required for interrupt()/human_review to pause and
    # resume correctly. Swap MemorySaver for SqliteSaver/PostgresSaver to
    # survive a process restart.
    checkpointer = MemorySaver()
    return workflow.compile(checkpointer=checkpointer)
