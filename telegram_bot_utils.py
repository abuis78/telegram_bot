"""
Telegram Bot API utility functions for Splunk SOAR.

Handles all HTTP communication with the Telegram Bot API,
including error handling and response parsing.
"""

import requests
import json
import time
from datetime import datetime, timezone


TELEGRAM_API_BASE = "https://api.telegram.org/bot{token}/{method}"

SEVERITY_EMOJIS = {
    "critical": "\U0001F534",    # 🔴
    "high": "\U0001F7E0",        # 🟠
    "medium": "\U0001F7E1",      # 🟡
    "low": "\U0001F535",         # 🔵
    "informational": "\u2139\uFE0F",  # ℹ️
}

IOC_LABELS = {
    "ip": "IP Address",
    "domain": "Domain",
    "hash": "File Hash",
    "url": "URL",
    "email": "Email",
    "other": "Indicator",
}


class TelegramAPIError(Exception):
    """Custom exception for Telegram API errors."""

    def __init__(self, message, error_code=None, description=None):
        self.error_code = error_code
        self.description = description
        super().__init__(message)


def make_request(token, method, params=None, files=None, timeout=30):
    """
    Make a request to the Telegram Bot API.

    Args:
        token: Bot API token
        method: API method name (e.g. 'sendMessage')
        params: Dictionary of parameters
        files: Dictionary of files for multipart upload
        timeout: Request timeout in seconds

    Returns:
        dict: The 'result' field from the API response

    Raises:
        TelegramAPIError: If the API returns an error
    """
    url = TELEGRAM_API_BASE.format(token=token, method=method)

    try:
        if files:
            # Multipart form upload — params go as form fields
            resp = requests.post(url, data=params or {}, files=files, timeout=timeout)
        elif params:
            resp = requests.post(url, json=params, timeout=timeout)
        else:
            resp = requests.get(url, timeout=timeout)

        data = resp.json()

        if not data.get("ok"):
            error_code = data.get("error_code", resp.status_code)
            description = data.get("description", "Unknown error")
            raise TelegramAPIError(
                f"Telegram API error {error_code}: {description}",
                error_code=error_code,
                description=description,
            )

        return data.get("result")

    except requests.exceptions.Timeout:
        raise TelegramAPIError("Request timed out", error_code=408)
    except requests.exceptions.ConnectionError:
        raise TelegramAPIError(
            "Cannot connect to Telegram API. Check network/firewall.", error_code=0
        )
    except json.JSONDecodeError:
        raise TelegramAPIError(
            f"Invalid JSON response from Telegram API (HTTP {resp.status_code})",
            error_code=resp.status_code,
        )


def get_me(token, timeout=30):
    """Call getMe to validate the bot token and retrieve bot info."""
    return make_request(token, "getMe", timeout=timeout)


def send_message(token, chat_id, text, parse_mode=None,
                 disable_notification=False, reply_to_message_id=None, timeout=30,
                 reply_markup=None):
    """Send a text message."""
    params = {
        "chat_id": chat_id,
        "text": text,
    }
    if parse_mode:
        params["parse_mode"] = parse_mode
    if disable_notification:
        params["disable_notification"] = True
    if reply_to_message_id:
        params["reply_to_message_id"] = int(reply_to_message_id)
    if reply_markup:
        params["reply_markup"] = reply_markup
    return make_request(token, "sendMessage", params, timeout=timeout)


def send_document(token, chat_id, file_path, file_name, caption=None,
                  parse_mode=None, timeout=60):
    """Send a document file."""
    params = {"chat_id": chat_id}
    if caption:
        params["caption"] = caption
    if parse_mode:
        params["parse_mode"] = parse_mode

    with open(file_path, "rb") as f:
        files = {"document": (file_name, f)}
        return make_request(token, "sendDocument", params, files=files, timeout=timeout)


def send_photo(token, chat_id, file_path, file_name, caption=None, timeout=60):
    """Send a photo."""
    params = {"chat_id": chat_id}
    if caption:
        params["caption"] = caption

    with open(file_path, "rb") as f:
        files = {"photo": (file_name, f)}
        return make_request(token, "sendPhoto", params, files=files, timeout=timeout)


def get_updates(token, offset=None, limit=10, timeout=30):
    """Get incoming updates via long polling."""
    params = {"limit": min(int(limit), 100)}
    if offset is not None:
        params["offset"] = int(offset)
    return make_request(token, "getUpdates", params, timeout=timeout)


def get_chat(token, chat_id, timeout=30):
    """Get chat information."""
    return make_request(token, "getChat", {"chat_id": chat_id}, timeout=timeout)


def get_chat_member_count(token, chat_id, timeout=30):
    """Get the number of members in a chat."""
    return make_request(token, "getChatMemberCount", {"chat_id": chat_id}, timeout=timeout)


def get_chat_member(token, chat_id, user_id, timeout=30):
    """Get info about a specific chat member."""
    return make_request(
        token, "getChatMember",
        {"chat_id": chat_id, "user_id": int(user_id)},
        timeout=timeout,
    )


def send_poll(token, chat_id, question, options, is_anonymous=True,
              poll_type="regular", correct_option_id=None,
              allows_multiple_answers=False, timeout=30):
    """Send a poll or quiz."""
    params = {
        "chat_id": chat_id,
        "question": question,
        "options": json.dumps(options),
        "is_anonymous": is_anonymous,
        "type": poll_type,
    }
    if poll_type == "quiz" and correct_option_id is not None:
        params["correct_option_id"] = int(correct_option_id)
    if allows_multiple_answers and poll_type == "regular":
        params["allows_multiple_answers"] = True
    return make_request(token, "sendPoll", params, timeout=timeout)


def delete_message(token, chat_id, message_id, timeout=30):
    """Delete a message."""
    return make_request(
        token, "deleteMessage",
        {"chat_id": chat_id, "message_id": int(message_id)},
        timeout=timeout,
    )


def edit_message_text(token, chat_id, message_id, text, parse_mode=None, timeout=30):
    """Edit a text message."""
    params = {
        "chat_id": chat_id,
        "message_id": int(message_id),
        "text": text,
    }
    if parse_mode:
        params["parse_mode"] = parse_mode
    return make_request(token, "editMessageText", params, timeout=timeout)


def forward_message(token, from_chat_id, to_chat_id, message_id, timeout=30):
    """Forward a message."""
    return make_request(
        token, "forwardMessage",
        {
            "chat_id": to_chat_id,
            "from_chat_id": from_chat_id,
            "message_id": int(message_id),
        },
        timeout=timeout,
    )


def pin_chat_message(token, chat_id, message_id, disable_notification=False, timeout=30):
    """Pin a message in a chat."""
    params = {
        "chat_id": chat_id,
        "message_id": int(message_id),
    }
    if disable_notification:
        params["disable_notification"] = True
    return make_request(token, "pinChatMessage", params, timeout=timeout)


def unpin_chat_message(token, chat_id, message_id=None, timeout=30):
    """Unpin a message. If message_id is None, unpins all."""
    if message_id:
        return make_request(
            token, "unpinChatMessage",
            {"chat_id": chat_id, "message_id": int(message_id)},
            timeout=timeout,
        )
    else:
        return make_request(
            token, "unpinAllChatMessages",
            {"chat_id": chat_id},
            timeout=timeout,
        )


def set_chat_title(token, chat_id, title, timeout=30):
    """Set chat title."""
    return make_request(
        token, "setChatTitle",
        {"chat_id": chat_id, "title": title},
        timeout=timeout,
    )


def set_chat_description(token, chat_id, description="", timeout=30):
    """Set chat description."""
    return make_request(
        token, "setChatDescription",
        {"chat_id": chat_id, "description": description},
        timeout=timeout,
    )


def ban_chat_member(token, chat_id, user_id, until_date=None,
                    revoke_messages=False, timeout=30):
    """Ban a user from a chat."""
    params = {"chat_id": chat_id, "user_id": int(user_id)}
    if until_date:
        params["until_date"] = int(until_date)
    if revoke_messages:
        params["revoke_messages"] = True
    return make_request(token, "banChatMember", params, timeout=timeout)


def unban_chat_member(token, chat_id, user_id, timeout=30):
    """Unban a user."""
    return make_request(
        token, "unbanChatMember",
        {"chat_id": chat_id, "user_id": int(user_id), "only_if_banned": True},
        timeout=timeout,
    )


def get_webhook_info(token, timeout=30):
    """Get current webhook configuration."""
    return make_request(token, "getWebhookInfo", timeout=timeout)


def set_webhook(token, url=None, allowed_updates=None, timeout=30):
    """Set or remove webhook."""
    if not url:
        return make_request(token, "deleteWebhook", timeout=timeout)
    params = {"url": url}
    if allowed_updates:
        params["allowed_updates"] = json.dumps(allowed_updates)
    return make_request(token, "setWebhook", params, timeout=timeout)


def create_chat_invite_link(token, chat_id, name=None, expire_date=None,
                            member_limit=None, timeout=30):
    """Create an invite link for a chat."""
    params = {"chat_id": chat_id}
    if name:
        params["name"] = name
    if expire_date:
        params["expire_date"] = int(expire_date)
    if member_limit:
        params["member_limit"] = int(member_limit)
    return make_request(token, "createChatInviteLink", params, timeout=timeout)


def leave_chat(token, chat_id, timeout=30):
    """Leave a chat."""
    return make_request(token, "leaveChat", {"chat_id": chat_id}, timeout=timeout)


def create_new_group(token, title, user_ids, timeout=30):
    """
    Create a supergroup via createNewSupergroup (Bot API 7.x+).
    Falls back to a helpful error if the method is not available.
    """
    try:
        result = make_request(
            token, "createNewSupergroup",
            {"title": title},
            timeout=timeout,
        )
        chat_id = result.get("id")
        # Invite members
        for uid in user_ids:
            try:
                make_request(
                    token, "inviteChatMember",
                    {"chat_id": chat_id, "user_id": int(uid.strip())},
                    timeout=timeout,
                )
            except TelegramAPIError:
                pass  # Best effort — user may have privacy settings blocking invites
        return result
    except TelegramAPIError as e:
        if e.error_code in (400, 404):
            raise TelegramAPIError(
                "createNewSupergroup is not available in this Bot API version. "
                "Groups must be created manually via Telegram client, then add the bot. "
                "Use 'create invite link' action to generate join links.",
                error_code=e.error_code,
                description=e.description,
            )
        raise


def format_alert_message(severity, title, description, ioc_type=None,
                         ioc_value=None, source=None):
    """
    Format a security alert as an HTML message for Telegram.
    """
    emoji = SEVERITY_EMOJIS.get(severity.lower(), "\u2753")
    sev_upper = severity.upper()
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    lines = [
        f"{emoji} <b>SECURITY ALERT — {sev_upper}</b>",
        "",
        f"<b>{title}</b>",
        "",
        description,
        "",
    ]

    if ioc_type and ioc_value:
        label = IOC_LABELS.get(ioc_type, "Indicator")
        lines.append(f"\U0001F50E <b>{label}:</b> <code>{ioc_value}</code>")
        lines.append("")

    if source:
        lines.append(f"\U0001F4E1 <b>Source:</b> {source}")

    lines.append(f"\U0001F552 {now}")

    return "\n".join(lines)


def wait_for_callback(token, message_id, chat_id, timeout_seconds=300, poll_interval=2):
    """
    Poll for a callback_query response to an inline keyboard message.

    Returns:
        dict with 'response', 'responder_id', 'responder_name', 'timed_out'
    """
    start = time.time()
    last_update_id = None

    while time.time() - start < timeout_seconds:
        try:
            params = {"timeout": min(poll_interval, 5), "allowed_updates": ["callback_query"]}
            if last_update_id is not None:
                params["offset"] = last_update_id + 1

            updates = make_request(token, "getUpdates", params, timeout=poll_interval + 10)

            for update in (updates or []):
                last_update_id = update.get("update_id", last_update_id)
                cb = update.get("callback_query")
                if not cb:
                    continue

                cb_msg = cb.get("message", {})
                if (cb_msg.get("message_id") == message_id and
                        str(cb_msg.get("chat", {}).get("id")) == str(chat_id)):
                    # Answer the callback to remove loading indicator
                    try:
                        make_request(
                            token, "answerCallbackQuery",
                            {"callback_query_id": cb["id"], "text": "Response recorded"},
                            timeout=10,
                        )
                    except TelegramAPIError:
                        pass

                    from_user = cb.get("from", {})
                    return {
                        "response": cb.get("data", ""),
                        "responder_id": from_user.get("id"),
                        "responder_name": (
                            f"{from_user.get('first_name', '')} "
                            f"{from_user.get('last_name', '')}"
                        ).strip() or str(from_user.get("id", "unknown")),
                        "timed_out": False,
                    }

        except TelegramAPIError:
            pass  # Transient error — keep polling

        time.sleep(poll_interval)

    return {
        "response": None,
        "responder_id": None,
        "responder_name": None,
        "timed_out": True,
    }
