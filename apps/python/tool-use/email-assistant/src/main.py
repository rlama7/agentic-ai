"""CLI entry point for the Agentic AI Email Assistant."""

import os

from dotenv import load_dotenv

from .agent import run_agent
from .privacy import mask_email


def main() -> None:
    """Execute a natural-language Gmail request."""

    load_dotenv()

    recipient = os.getenv("GMAIL_TEST_RECIPIENT", "").strip()

    if not recipient:
        print("Error: GMAIL_TEST_RECIPIENT is not configured.")
        return

    if not os.getenv("OPENAI_API_KEY"):
        print("Error: OPENAI_API_KEY is not configured.")
        return

    request = (
        "Find the original email with the exact subject "
        "'Agentic AI - Body Retrieval Test', sent from my "
        "configured test Gmail account on November 9, 2026. "
        "Move only that original message to Trash. "
        "Do not delete any replies or other messages."
    )

    # request = (
    #     "Find the remaining unsent reply draft in my "
    #     "'Agentic AI - Body Retrieval Test' conversation. "
    #     "Request to send that existing draft to my configured "
    #     "test account. Do not create another draft or message. "
    #     "Respect the final human approval decision."
    # )

    # request = (
    #     "Find any remaining unsent reply drafts in my "
    #     "'Agentic AI - Body Retrieval Test' conversation. "
    #     "Tell me how many you found and briefly describe them. "
    #     "Do not send anything."
    # )

    # request = (
    #     "Find my email with the exact subject "
    #     "'Agentic AI - Body Retrieval Test'. "
    #     "Read its plain-text body and write a short, friendly, "
    #     "professional reply confirming that the test message "
    #     "was successfully received and understood. "
    #     "Keep the reply under 80 words. "
    #     "Create a reply draft in the original Gmail conversation. "
    #     "Do not send the email."
    # )

    # request = (
    #     f"Create a Gmail draft addressed to {recipient}. "
    #     "Write a short, professional email introducing my "
    #     "Agentic AI Email Assistant project. "
    #     "Mention that it uses Python, AISuite, and the Gmail API "
    #     "to demonstrate LLM tool calling and human approval. "
    #     "Keep the message under 100 words. "
    #     "Save it as a draft only. Do not send it."
    #     "Find the email with the subject "
    #     "'Agentic AI - Body Retrieval Test'. "
    #     "Read its plain-text body and summarize what the message says "
    #     "in one sentence. Do not modify any messages."
    # )

    # request = (
    #     "Find emails from no-reply@zoom.us with "
    #     "'Missed the Webinar' in the subject. "
    #     "Retrieve the metadata and identify the email "
    #     "whose exact subject is "
    #     "'Missed the Webinar? Watch the Replay | "
    #     "Exclusive AI Webinar Deals Close Today at 4:00 PM ET' "
    #     "and whose Date header is November 2, 2026. "
    #     "Mark only that message as unread. "
    #     "Do not modify any other messages."
    # )

    # request = (
    #     "Find upto 3 emails with AI in the subject and tell me how many you found."
    # )

    print("Agentic AI Email Assistant")
    print(f"[USER] {request.replace(recipient, mask_email(recipient))}")

    try:
        result = run_agent(request)
        print(f"\n[AGENT RESPONSE] \n{result}")

    except Exception as error:
        print(f"Agent execution failed: {type(error).__name__}")
        raise


if __name__ == "__main__":
    main()
