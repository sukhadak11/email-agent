"""Node functions for the email agent graph.

Each node: takes state, does one job, returns either a plain dict of state
updates or a Command that also says which node to go to next. Routing lives
inside the nodes, not in the graph wiring (see graph.py).
"""

import os
import uuid
from typing import Literal

from langchain_ollama import ChatOllama
from langgraph.types import Command, interrupt

from knowledge_base import search_docs
from state import EmailAgentState, EmailClassification

OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.1")
llm = ChatOllama(model=OLLAMA_MODEL, temperature=0)


def read_email(state: EmailAgentState) -> dict:
    """Parse/normalize the raw email. Fetching already happened in main.py;
    this node is the place to strip signatures, quoted replies, etc."""
    content = state["email_content"].strip()
    return {"email_content": content}


def classify_intent(
    state: EmailAgentState,
) -> Command[Literal["search_documentation", "human_review", "draft_response", "bug_tracking"]]:
    """Classify urgency/topic with the local model, then route."""
    structured_llm = llm.with_structured_output(EmailClassification)

    prompt = f"""Classify this customer support email.

From: {state['sender_email']}
Subject: {state['subject']}
Body: {state['email_content']}

Return intent (question|bug|billing|feature|complex), urgency
(low|medium|high|critical), topic, and a one-sentence summary."""

    classification = structured_llm.invoke(prompt)

    if classification["intent"] == "billing" or classification["urgency"] == "critical":
        goto = "human_review"
    elif classification["intent"] in ("question", "feature"):
        goto = "search_documentation"
    elif classification["intent"] == "bug":
        goto = "bug_tracking"
    else:
        goto = "draft_response"

    return Command(update={"classification": classification}, goto=goto)


def search_documentation(state: EmailAgentState) -> Command[Literal["draft_response"]]:
    """Look up relevant docs based on the classified topic."""
    classification = state.get("classification") or {}
    query = f"{classification.get('intent', '')} {classification.get('topic', '')}"
    results = search_docs(query)
    return Command(update={"search_results": results}, goto="draft_response")


def bug_tracking(state: EmailAgentState) -> Command[Literal["draft_response"]]:
    """Create a bug ticket (stubbed — swap for a Jira/Linear API call)."""
    ticket_id = f"BUG-{uuid.uuid4().hex[:6].upper()}"
    return Command(
        update={
            "ticket_id": ticket_id,
            "search_results": [f"Bug ticket {ticket_id} has been created and assigned to engineering."],
        },
        goto="draft_response",
    )


def draft_response(state: EmailAgentState) -> Command[Literal["human_review", "send_reply"]]:
    """Draft a reply from raw state, then decide if a human needs to see it first."""
    classification = state.get("classification") or {}

    context_sections = []
    if state.get("search_results"):
        context_sections.append("Relevant info:\n" + "\n".join(f"- {r}" for r in state["search_results"]))

    prompt = f"""Draft a professional, friendly reply to this customer email.

Original email from {state['sender_email']}:
{state['email_content']}

Intent: {classification.get('intent', 'unknown')}
Urgency: {classification.get('urgency', 'medium')}

{chr(10).join(context_sections)}

Guidelines: be concise, address their specific concern, sign off as "Support Team".
Return only the email body, no subject line."""

    response = llm.invoke(prompt)

    needs_review = classification.get("urgency") in ("high", "critical") or classification.get("intent") == "complex"
    goto = "human_review" if needs_review else "send_reply"

    return Command(update={"draft_response": response.content}, goto=goto)


def human_review(state: EmailAgentState) -> Command[Literal["send_reply", "__end__"]]:
    """Pause and wait for a human to approve/edit the draft before sending."""
    classification = state.get("classification") or {}

    decision = interrupt({
        "gmail_message_id": state["gmail_message_id"],
        "sender": state["sender_email"],
        "subject": state["subject"],
        "original_email": state["email_content"],
        "draft_response": state["draft_response"],
        "urgency": classification.get("urgency"),
        "intent": classification.get("intent"),
    })

    if decision.get("approved"):
        return Command(
            update={"draft_response": decision.get("edited_response", state["draft_response"])},
            goto="send_reply",
        )
    return Command(update={}, goto="__end__")


def make_send_reply(gmail_service):
    """Factory so the node can call the Gmail API without hardcoding a
    global service object — graph.py binds this at build time, which also
    keeps nodes.py importable/testable without live Gmail credentials."""
    from gmail_tools import send_reply as gmail_send

    def send_reply(state: EmailAgentState) -> dict:
        gmail_send(
            gmail_service,
            to=state["sender_email"],
            subject=state["subject"],
            body=state["draft_response"],
            thread_id=state["gmail_thread_id"],
        )
        print(f"Sent reply to {state['sender_email']} (thread {state['gmail_thread_id']})")
        return {}

    return send_reply

