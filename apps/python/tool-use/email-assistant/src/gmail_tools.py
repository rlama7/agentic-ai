"""Gmail tools for the Email Assistant."""

import base64
from email.message import EmailMessage
from email.utils import parseaddr

from googleapiclient.discovery import build

from .gmail_auth import get_credentials


def list_emails(max_results: int = 5) -> list[dict]:
    """List recent Gmail inbox message IDs."""

    # Obtain authorized Gmail credentials.
    credentials = get_credentials()

    # Create the Gmail API client.
    service = build("gmail", "v1", credentials=credentials)

    # Fetch up to max_results messages from the inbox.
    response = (
        service.users()
        .messages()
        .list(
            userId="me",
            labelIds=["INBOX"],
            maxResults=max_results,
        )
        .execute()
    )

    # Gmail may omit "messages" when the inbox is empty.
    return response.get("messages", [])


def get_email(message_id: str) -> dict:
    """Retrieve Gmail message metadata by message ID."""

    # Reuse our existing OAuth credentials.
    credentials = get_credentials()

    # Build the authenticated Gmail API client.
    service = build("gmail", "v1", credentials=credentials)

    # Retrieve only the headers we need.
    message = (
        service.users()
        .messages()
        .get(
            userId="me",
            id=message_id,
            format="metadata",
            metadataHeaders=["From", "To", "Subject", "Date"],
        )
        .execute()
    )

    # Convert the header list into a dictionary.
    headers = {
        header["name"].lower(): header["value"]
        for header in message.get("payload", {}).get("headers", [])
    }

    # Return a compact structure for our future agent.
    return {
        "id": message["id"],
        "thread_id": message.get("threadId"),
        "sender": headers.get("from", ""),
        "recipient": headers.get("to", ""),
        "subject": headers.get("subject", ""),
        "date": headers.get("date", ""),
    }


def search_emails(query: str, max_results: int = 5) -> list[dict]:
    """Search Gmail message using Gmail search operators."""

    # Validate the search query before making an API request.
    if not query.strip():
        raise ValueError("Search query cannot be empty.")

    # Reuse our existing OAuth authentication.
    credentials = get_credentials()

    # Build the Gmail API client.
    service = build("gmail", "v1", credentials=credentials)

    # Ask Gmail to search messages matching the query.
    response = (
        service.users()
        .messages()
        .list(
            userId="me",
            q=query,
            maxResults=max_results,
        )
        .execute()
    )

    return response.get("messages", [])


def search_unread_from_sender(
    sender: str,
    max_results: int = 5,
) -> list[dict]:
    """Find unread Gmail messages from a specific sender."""

    # Reject empty sender values.
    sender = sender.strip()

    if not sender:
        raise ValueError("Sender cannot be empty.")

    # Prevent Gmail search operators from being injected
    # into what should be a single sender address.
    if (
        any(char.isspace() for char in sender)
        or "@" not in sender
        or any(char in sender for char in '<>"{}()')
    ):
        raise ValueError("Provide a valid sender email address.")

    # Reuse our general purpose Gmail search tool.
    query = f"from: {sender} is:unread"

    return search_emails(query, max_results=max_results)


def mark_email_as_read(message_id: str) -> dict:
    """Mark one Gmail message as ready by removing its UNREAD label."""

    if not message_id.strip():
        raise ValueError("Message ID cannot be empty.")

    credentials = get_credentials()
    service = build("gmail", "V1", credentials=credentials)

    # Remove only the UNREAD label
    response = (
        service.users()
        .messages()
        .modify(
            userId="me",
            id=message_id,
            body={"removeLabelIds": ["UNREAD"]},
        )
        .execute()
    )

    return {
        "id": response["id"],
        "read": "UNREAD" not in response.get("labelIds", []),
    }


def mark_email_as_unread(message_id: str) -> dict:
    """Mark a Gmail message as unread by adding its UNREAD label."""

    if not message_id.strip():
        raise ValueError("Message ID cannot be empty.")

    credentials = get_credentials()
    service = build("gmail", "V1", credentials=credentials)

    # Add UNREAD without removing existing labels
    response = (
        service.users()
        .messages()
        .modify(
            userId="me",
            id=message_id,
            body={"addLabelIds": ["UNREAD"]},
        )
        .execute()
    )

    return {
        "id": response["id"],
        "unread": "UNREAD" in response.get("labelIds", []),
    }


def get_email_status(message_id: str) -> dict:
    """Retrieve the current read/unread status of a Gmail message."""

    if not message_id.strip():
        raise ValueError("Message ID cannot be empty.")

    credentials = get_credentials()
    service = build("gmail", "V1", credentials=credentials)

    # Read the messages' current labels from Gmail.
    message = (
        service.users()
        .messages()
        .get(
            userId="me",
            id=message_id,
            format="minimal",
        )
        .execute()
    )

    labels = message.get("labelIds", [])

    return {
        "id": message["id"],
        "read": "UNREAD" not in labels,
        "labels": labels,
    }


def create_draft(recipient: str, subject: str, body: str) -> dict:
    """Create an unsent Gmail draft."""

    if not recipient.strip() or not subject.strip() or not body.strip():
        raise ValueError("Recipient, subject, and body are required.")

    # Construct a standard MIME email message.
    message = EmailMessage()
    message["To"] = recipient
    message["Subject"] = subject
    message.set_content(body)

    # Gmail expects a base64url-encoded MIME message.
    encoded_message = base64.urlsafe_b64encode(message.as_bytes()).decode("utf-8")

    credentials = get_credentials()
    service = build("gmail", "v1", credentials=credentials)

    # Save to Drafts. This does NOT send the email.
    response = (
        service.users()
        .drafts()
        .create(
            userId="me",
            body={"message": {"raw": encoded_message}},
        )
        .execute()
    )

    return {
        "draft_id": response["id"],
        "message_id": response["message"]["id"],
        "status": "draft_created",
    }


def create_reply_draft(
    original_message_id: str,
    reply_body: str,
    allowed_sender: str,
) -> dict:
    """Create an unsent reply draft in an existing Gmail thread."""

    if not original_message_id.strip() or not reply_body.strip():
        raise ValueError("Message ID and reply body are required.")

    # Retrieve the original email and its conversation identifiers.
    original = get_email_content(original_message_id)

    sender = parseaddr(original["sender"])[1]
    subject = original["subject"]
    thread_id = original["thread_id"]
    parent_message_id = original["message_id_header"]

    # Restrict this exercise to our controlled test message.
    if (
        not allowed_sender
        or sender.casefold() != allowed_sender.casefold()
        or subject != "Agentic AI - Body Retrieval Test"
    ):
        raise ValueError("Original message is outside the test scope.")

    if not thread_id or not parent_message_id:
        raise ValueError("Missing required threading information.")

    # Construct the reply using the original message headers.
    message = EmailMessage()
    message["To"] = sender
    message["Subject"] = f"Re: {subject}"
    message["In-Reply-To"] = parent_message_id
    message["References"] = parent_message_id
    message.set_content(reply_body)

    encoded = base64.urlsafe_b64encode(message.as_bytes()).decode("utf-8")

    credentials = get_credentials()
    service = build("gmail", "v1", credentials=credentials)

    # Associate the new draft with the original conversation.
    response = (
        service.users()
        .drafts()
        .create(
            userId="me",
            body={
                "message": {
                    "raw": encoded,
                    "threadId": thread_id,
                }
            },
        )
        .execute()
    )

    return {
        "draft_id": response["id"],
        "thread_id": response["message"].get("threadId"),
        "status": "reply_draft_created",
    }


def extract_plain_text(payload: dict) -> str:
    """Extract plain-text content from a Gmail MIME payload."""

    # Case 1: The current part contains plain text.
    if payload.get("mimeType") == "text/plain":
        encoded = payload.get("body", {}).get("data")

        if encoded:
            # Gmail uses Base64url encoding for message bodies.
            decoded = base64.urlsafe_b64decode(encoded)
            return decoded.decode("utf-8", errors="replace")

    # Case 2: Search nested MIME parts recursively.
    for part in payload.get("parts", []):
        text = extract_plain_text(part)

        if text:
            return text

    # No inline plain-text body was found.
    return ""


def get_email_content(message_id: str) -> dict:
    """Retrieve email metadata and its plain-text body."""

    if not message_id.strip():
        raise ValueError("Message ID cannot be empty.")

    credentials = get_credentials()
    service = build("gmail", "v1", credentials=credentials)

    # Request the complete parsed MIME payload.
    message = (
        service.users()
        .messages()
        .get(
            userId="me",
            id=message_id,
            format="full",
        )
        .execute()
    )

    payload = message.get("payload", {})

    # Normalize header names for consistent lookups.
    headers = {
        header["name"].lower(): header["value"] for header in payload.get("headers", [])
    }

    return {
        "id": message["id"],
        "thread_id": message.get("threadId"),
        "sender": headers.get("from", ""),
        "recipient": headers.get("to", ""),
        "subject": headers.get("subject", ""),
        "date": headers.get("date", ""),
        "message_id_header": headers.get("message-id", ""),
        "body": extract_plain_text(payload),
    }


def trash_email(message_id: str) -> dict:
    """Move one Gmail message to Trash without permanent deletion."""

    if not message_id.strip():
        raise ValueError("Message ID cannot be empty.")

    credentials = get_credentials()
    service = build("gmail", "v1", credentials=credentials)

    response = service.users().messages().trash(userId="me", id=message_id).execute()

    return {
        "id": response["id"],
        "trashed": "TRASH" in response.get("labelIds", []),
    }
