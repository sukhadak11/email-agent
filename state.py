"""Shared state for the customer support email agent.

Following LangGraph's "keep state raw, format prompts on-demand" principle:
we store raw data (email text, classification dict, search hits) and build
prompt strings inside each node, not in state.
"""

from typing import TypedDict, Literal, Optional


class EmailClassification(TypedDict):
    intent: Literal["question", "bug", "billing", "feature", "complex"]
    urgency: Literal["low", "medium", "high", "critical"]
    topic: str
    summary: str


class EmailAgentState(TypedDict):
    # Raw Gmail data
    gmail_message_id: str
    gmail_thread_id: str
    email_content: str
    sender_email: str
    subject: str

    # Classification result
    classification: Optional[EmailClassification]

    # Raw search / lookup results
    search_results: Optional[list[str]]
    ticket_id: Optional[str]

    # Generated content
    draft_response: Optional[str]
