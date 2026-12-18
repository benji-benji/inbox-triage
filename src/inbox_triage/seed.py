"""Load the synthetic emails into the demo inbox with messages.insert. Nothing is sent."""
from .emails import demo_message_id, load_dataset, to_raw
from .gmail import get_service, whoami


def main():
    service = get_service()
    me = whoami(service)
    added = skipped = 0
    for item in load_dataset():
        mid = demo_message_id(item["id"])
        found = service.users().messages().list(userId="me", q=f"rfc822msgid:{mid}").execute()
        if found.get("messages"):
            skipped += 1
            continue
        service.users().messages().insert(
            userId="me",
            body={"raw": to_raw(item, me), "labelIds": ["INBOX", "UNREAD"]},
            internalDateSource="dateHeader",
        ).execute()
        added += 1
    print(f"{me}: added {added}, already there {skipped}")


if __name__ == "__main__":
    main()
