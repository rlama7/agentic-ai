"""Read-only inspection of Gmail reply drafts."""

import os
from email.utils import parseaddr

from dotenv import load_dotenv
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from .gmail_auth import get_credentials
from .gmail_tools import (
    extract_plain_text,
    get_email_content,
    search_emails,
)
from .privacy import mask_email

SUBJECT = "Agentic AI - Body Retrieval Test"


def main() -> None:
    """Inspect reply drafts in our controlled test conversation."""

    load_dotenv()
    allowed = os.getenv("GMAIL_TEST_RECIPIENT", "").strip()

    if not allowed:
        print("GMAIL_TEST_RECIPIENT is not configured.")
        return

    try:
        service = build("gmail", "v1", credentials=get_credentials())

        # Identify the original, self-sent test message.
        candidates = search_emails(
            'subject:"Agentic AI - Body Retrieval Test"',
            max_results=20,
        )

        originals = []

        for item in candidates:
            email = get_email_content(item["id"])

            if (
                email["subject"] == SUBJECT
                and parseaddr(email["sender"])[1].casefold() == allowed.casefold()
            ):
                originals.append(email)

        if len(originals) != 1:
            print(f"Expected one original; found {len(originals)}.")
            return

        thread_id = originals[0]["thread_id"]

        # Discover saved drafts without modifying Gmail.
        response = service.users().drafts().list(userId="me", maxResults=100).execute()

        matches = 0

        for item in response.get("drafts", []):
            if item.get("message", {}).get("threadId") != thread_id:
                continue

            draft = (
                service.users()
                .drafts()
                .get(
                    userId="me",
                    id=item["id"],
                    format="full",
                )
                .execute()
            )

            message = draft.get("message", {})
            payload = message.get("payload", {})

            headers = {
                h["name"].lower(): h["value"] for h in payload.get("headers", [])
            }

            recipient = parseaddr(headers.get("to", ""))[1]
            subject = headers.get("subject", "")

            # Only display drafts with the expected recipient
            # and exact reply subject.
            if (
                recipient.casefold() != allowed.casefold()
                or subject != f"Re: {SUBJECT}"
            ):
                continue

            matches += 1

            print(f"\n--- Matching draft {matches} ---")
            print(f"Draft ID: {draft['id']}")
            print(f"To: {mask_email(recipient)}")
            print(f"Subject: {subject}")
            print(f"Body:\n{extract_plain_text(payload)}")

        print(f"\nMatching reply drafts found: {matches}")
        print("Read-only inspection complete. Nothing sent.")

    except (HttpError, ValueError, FileNotFoundError) as error:
        print(f"Draft inspection failed: {type(error).__name__}: {error}")


if __name__ == "__main__":
    main()
