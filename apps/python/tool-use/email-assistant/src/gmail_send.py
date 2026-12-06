"""Approval-controlled delivery of an existing Gmail test draft."""

import os
from email import policy
from email.parser import BytesParser
from email.utils import getaddresses

from googleapiclient.discovery import build

from .approval import request_approval
from .gmail_auth import get_credentials
from .privacy import mask_email
from .send_draft_demo import get_draft_snapshot


def send_approved_test_draft(
    draft_id: str,
    expected_thread_id: str,
) -> dict:
    """Send one verified test draft after explicit approval."""

    allowed = os.getenv("GMAIL_TEST_RECIPIENT", "").strip()

    if not allowed or not draft_id.strip():
        return {"status": "denied", "reason": "Missing configuration."}

    service = build("gmail", "v1", credentials=get_credentials())

    # Retrieve the current draft, not a cached preview.
    before = get_draft_snapshot(service, draft_id)

    # Validate every recipient, not just the first address.
    mime = BytesParser(policy=policy.default).parsebytes(before["raw"])
    recipients = getaddresses(mime.get_all("To", []))

    valid_recipients = (
        len(recipients) == 1 and recipients[0][1].casefold() == allowed.casefold()
    )

    valid_draft = (
        valid_recipients
        and before["subject"] == "Re: Agentic AI - Body Retrieval Test"
        and before["thread_id"] == expected_thread_id
        and not before["cc"]
        and not before["bcc"]
        and bool(before["body"].strip())
        and mime.get_content_type() == "text/plain"
        and not mime.is_multipart()
    )

    if not valid_draft:
        return {"status": "denied", "reason": "Draft verification failed."}

    approved = request_approval(
        action="SEND EXISTING GMAIL DRAFT",
        details={
            "To": mask_email(before["recipient"]),
            "Subject": before["subject"],
            "Body": before["body"],
        },
        confirmation_text="YES SEND",
    )

    if not approved:
        return {"status": "cancelled", "message": "Nothing sent."}

    # Check again immediately before the send request.
    after = get_draft_snapshot(service, draft_id)

    if after["raw"] != before["raw"] or after["thread_id"] != before["thread_id"]:
        return {"status": "denied", "reason": "Draft changed."}

    # This is the only operation that delivers the email.
    response = (
        service.users().drafts().send(userId="me", body={"id": draft_id}).execute()
    )

    return {
        "status": "success",
        "sent_message_id": response["id"],
        "message": "Gmail accepted the send request.",
    }
