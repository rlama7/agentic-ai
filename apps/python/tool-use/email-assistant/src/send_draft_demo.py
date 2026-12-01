"""Send one verified test Gmail draft with explicit approval."""

import base64
import os
from email import policy
from email.parser import BytesParser
from email.utils import getaddresses, parseaddr

from dotenv import load_dotenv
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from .gmail_auth import get_credentials
from .gmail_tools import get_email_content, search_emails
from .privacy import mask_email

SUBJECT = "Re: Agentic AI - Body Retrieval Test"


def get_draft_snapshot(service, draft_id: str) -> dict:
    """Retrieve the exact current MIME content of a draft."""

    draft = (
        service.users().drafts().get(userId="me", id=draft_id, format="raw").execute()
    )

    raw = draft["message"]["raw"]

    # Decode Gmail's Base64url-encoded MIME representation
    decoded = base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4))
    mime = BytesParser(policy=policy.default).parsebytes(decoded)

    # Restrict the demo to plain-text emssages without attachments
    if mime.get_content_type() != "text/plain" or mime.is_multipart():
        raise ValueError("Only simple plain-text drafts are allowed.")

    return {
        "draft_id": draft["id"],
        "thread_id": draft["message"]["threadId"],
        "raw": decoded,
        "recipient": parseaddr(mime.get("To", ""))[1],
        "subject": str(mime.get("Subject", "")),
        "body": mime.get_content(),
        "cc": getaddresses(mime.get_all("Cc", [])),
        "bcc": getaddresses(mime.get_all("Bcc", [])),
    }


def main() -> None:
    """Verify and optionally send one controlled test draft."""

    load_dotenv()
    allowed = os.getenv("GMAIL_TEST_RECIPIENT", "").strip()

    if not allowed:
        print("GMAIL_TEST_RECIPIENT is not configured.")
        return

    service = build("gmail", "v1", credentials=get_credentials())

    try:
        # Find the original message to establish the expected thread.
        candidates = search_emails(
            'subject: "Agentic AI - Body Retrieval Test"',
            max_results=20,
        )

        originals = [
            email
            for item in candidates
            if (
                (email := get_email_content(item["id"]))["subject"]
                == "Agentic AI - Body Retrieval Test"
                and parseaddr(email["sender"])[1].casefold() == allowed.casefold()
            )
        ]

        if len(originals) != 1:
            print("Cannot uniquely identify the original test message.")
            return

        # Choose one draft ID from the previous inspection.
        draft_id = input("Enter the selected Gmail draft ID: ").strip()

        if not draft_id:
            print("Cancelled.")
            return

        before = get_draft_snapshot(service, draft_id)

        if (
            before["recipient"].casefold() != allowed.casefold()
            or before["subject"] != SUBJECT
            or before["thread_id"] != originals[0]["thread_id"]
            or before["cc"]
            or before["bcc"]
            or not before["body"].strip()
        ):
            print("Draft failed verification. Nothing sent.")
            return

        print("\n[FINAL SEND REVIEW]")
        print(f"To: {mask_email(before['recipient'])}")
        print(f"Subject: {before['subject']}")
        print(f"Body:\n{before['body']}")

        # Stronger confirmation than our draft-creation workflow.
        approval = input("\nTypes YES SEND to deliver. ").strip()

        if approval != "YES SEND":
            print("Cancelled. Nothing sent.")
            return

        # Re-fetch the draft to detect edits after the preview.
        after = get_draft_snapshot(service, draft_id)

        if after["raw"] != before["raw"] or after["thread_id"] != before["thread_id"]:
            print("Draft changed after approval. Sending cancelled.")
            return

        # Send the existing draft. Do not create a second message.
        response = (
            service.users().drafts().send(userId="me", body={"id": draft_id}).execute()
        )

        print("\n[SEND RESULT] Gmail accepted the send request.")
        print("Message retured:", bool(response.get("id")))
        print("Do not retry this draft.")

    except (HttpError, ValueError, KeyError) as error:
        print(f"Operation stopped: {type(error).__name__}")
        print("Check Gmail before retrying: delivery status may be uncertain.")


if __name__ == "__main__":
    main()
