"""Poll unread Gmail messages and run each one through the email agent
graph. When the graph pauses at human_review, ask for approval right here
in the terminal, then resume the graph with the decision.
"""

import time

from dotenv import load_dotenv
from langgraph.types import Command

from gmail_tools import fetch_unread_emails, get_gmail_service, mark_as_read
from graph import build_graph

load_dotenv()

POLL_INTERVAL_SECONDS = 30


def ask_human_for_approval(interrupt_payload: dict) -> dict:
    print("\n" + "=" * 60)
    print("HUMAN REVIEW REQUIRED")
    print("=" * 60)
    print(f"From:     {interrupt_payload['sender']}")
    print(f"Subject:  {interrupt_payload['subject']}")
    print(f"Urgency:  {interrupt_payload['urgency']}   Intent: {interrupt_payload['intent']}")
    print(f"\nOriginal email:\n{interrupt_payload['original_email']}")
    print(f"\nDraft reply:\n{interrupt_payload['draft_response']}")
    print("=" * 60)

    choice = input("Approve as-is (a), edit (e), or reject (r)? ").strip().lower()

    if choice == "a":
        return {"approved": True}
    elif choice == "e":
        print("Enter the edited reply, then an empty line to finish:")
        lines = []
        while True:
            line = input()
            if not line:
                break
            lines.append(line)
        return {"approved": True, "edited_response": "\n".join(lines)}
    else:
        return {"approved": False}


def process_email(app, email: dict) -> None:
    initial_state = {
        "gmail_message_id": email["id"],
        "gmail_thread_id": email["thread_id"],
        "email_content": email["body"],
        "sender_email": email["sender"],
        "subject": email["subject"],
        "classification": None,
        "search_results": None,
        "ticket_id": None,
        "draft_response": None,
    }

    config = {"configurable": {"thread_id": email["id"]}}
    result = app.invoke(initial_state, config)

    # If the graph paused for human review, resolve it here.
    while "__interrupt__" in result:
        interrupt_payload = result["__interrupt__"][0].value
        decision = ask_human_for_approval(interrupt_payload)
        result = app.invoke(Command(resume=decision), config)


def main():
    gmail_service = get_gmail_service()
    app = build_graph(gmail_service)

    print(f"Email agent running. Polling every {POLL_INTERVAL_SECONDS}s. Ctrl+C to stop.")
    while True:
        emails = fetch_unread_emails(gmail_service)
        for email in emails:
            print(f"\nProcessing email from {email['sender']}: {email['subject']!r}")
            try:
                process_email(app, email)
            except Exception as exc:
                print(f"Failed to process email {email['id']}: {exc}")
                continue
            mark_as_read(gmail_service, email["id"])

        time.sleep(POLL_INTERVAL_SECONDS)


if __name__ == "__main__":
    main()
