"""
Splunk SOAR Connector for Telegram Bot API.

Provides actions for sending messages, managing groups, running polls,
banning users, sending security alerts, and interactive Q&A via Telegram.
"""

import json
import os

import phantom.app as phantom
from phantom.base_connector import BaseConnector
from phantom.action_result import ActionResult

try:
    from telegram_bot_utils import (
        TelegramAPIError,
        get_me,
        send_message,
        send_document,
        send_photo,
        get_updates,
        get_chat,
        get_chat_member_count,
        get_chat_member,
        send_poll,
        delete_message,
        edit_message_text,
        forward_message,
        pin_chat_message,
        unpin_chat_message,
        set_chat_title,
        set_chat_description,
        ban_chat_member,
        unban_chat_member,
        get_webhook_info,
        set_webhook,
        leave_chat,
        create_chat_invite_link,
        create_new_group,
        format_alert_message,
        wait_for_callback,
    )
except ImportError:
    # Fallback for local testing
    from .telegram_bot_utils import (  # noqa: F401
        TelegramAPIError,
        get_me,
        send_message,
        send_document,
        send_photo,
        get_updates,
        get_chat,
        get_chat_member_count,
        get_chat_member,
        send_poll,
        delete_message,
        edit_message_text,
        forward_message,
        pin_chat_message,
        unpin_chat_message,
        set_chat_title,
        set_chat_description,
        ban_chat_member,
        unban_chat_member,
        get_webhook_info,
        set_webhook,
        leave_chat,
        create_chat_invite_link,
        create_new_group,
        format_alert_message,
        wait_for_callback,
    )


class TelegramBotConnector(BaseConnector):

    def __init__(self):
        super().__init__()
        self._state = None
        self._token = None
        self._default_chat_id = None
        self._timeout = 30

    # ── Lifecycle ──────────────────────────────────────────────

    def initialize(self):
        config = self.get_config()
        self._token = config["bot_token"]
        self._default_chat_id = config.get("default_chat_id", "")
        self._timeout = int(config.get("timeout", 30) or 30)
        self._state = self.load_state()
        return phantom.APP_SUCCESS

    def finalize(self):
        self.save_state(self._state)
        return phantom.APP_SUCCESS

    def _resolve_chat_id(self, param):
        """Return chat_id from param or fall back to asset default."""
        cid = param.get("chat_id", "").strip()
        if not cid:
            cid = self._default_chat_id
        if not cid:
            return None
        return cid

    # ── Test Connectivity ──────────────────────────────────────

    def _handle_test_connectivity(self, param):
        action_result = self.add_action_result(ActionResult(dict(param)))
        self.save_progress("Validating Bot Token via getMe...")

        try:
            bot_info = get_me(self._token, timeout=self._timeout)
        except TelegramAPIError as e:
            self.save_progress(f"Test Connectivity Failed: {e}")
            return action_result.set_status(phantom.APP_ERROR, str(e))

        bot_name = bot_info.get("username", "unknown")
        self.save_progress(f"Connected as @{bot_name} (ID: {bot_info.get('id')})")
        return action_result.set_status(
            phantom.APP_SUCCESS,
            f"Test Connectivity Passed — Bot: @{bot_name}",
        )

    # ── Send Message ───────────────────────────────────────────

    def _handle_send_message(self, param):
        action_result = self.add_action_result(ActionResult(dict(param)))
        chat_id = self._resolve_chat_id(param)
        if not chat_id:
            return action_result.set_status(phantom.APP_ERROR, "chat_id is required")

        try:
            result = send_message(
                self._token,
                chat_id,
                param["message"],
                parse_mode=param.get("parse_mode") or None,
                disable_notification=param.get("disable_notification", False),
                reply_to_message_id=param.get("reply_to_message_id"),
                timeout=self._timeout,
            )
        except TelegramAPIError as e:
            return action_result.set_status(phantom.APP_ERROR, str(e))

        action_result.add_data({
            "message_id": result.get("message_id"),
            "chat_id": str(result.get("chat", {}).get("id", chat_id)),
            "date": str(result.get("date", "")),
        })
        return action_result.set_status(phantom.APP_SUCCESS, "Message sent")

    # ── Send Document ──────────────────────────────────────────

    def _handle_send_document(self, param):
        action_result = self.add_action_result(ActionResult(dict(param)))
        chat_id = self._resolve_chat_id(param)
        if not chat_id:
            return action_result.set_status(phantom.APP_ERROR, "chat_id is required")

        vault_id = param.get("vault_id", "").strip()
        if not vault_id:
            return action_result.set_status(phantom.APP_ERROR, "vault_id is required")

        try:
            import phantom.rules as ph_rules
            _, _, vault_info = ph_rules.vault_info(vault_id=vault_id)
            if not vault_info:
                return action_result.set_status(phantom.APP_ERROR, f"Vault ID {vault_id} not found")
            vault_info = list(vault_info)
            file_path = vault_info[0]["path"]
            file_name = vault_info[0].get("name", os.path.basename(file_path))
        except Exception as e:
            return action_result.set_status(phantom.APP_ERROR, f"Vault error: {e}")

        try:
            result = send_document(
                self._token, chat_id, file_path, file_name,
                caption=param.get("caption"),
                parse_mode=param.get("parse_mode") or None,
                timeout=self._timeout + 30,
            )
        except TelegramAPIError as e:
            return action_result.set_status(phantom.APP_ERROR, str(e))

        doc = result.get("document", {})
        action_result.add_data({
            "message_id": result.get("message_id"),
            "file_id": doc.get("file_id", ""),
        })
        return action_result.set_status(phantom.APP_SUCCESS, "Document sent")

    # ── Send Photo ─────────────────────────────────────────────

    def _handle_send_photo(self, param):
        action_result = self.add_action_result(ActionResult(dict(param)))
        chat_id = self._resolve_chat_id(param)
        if not chat_id:
            return action_result.set_status(phantom.APP_ERROR, "chat_id is required")

        vault_id = param.get("vault_id", "").strip()
        if not vault_id:
            return action_result.set_status(phantom.APP_ERROR, "vault_id is required")

        try:
            import phantom.rules as ph_rules
            _, _, vault_info = ph_rules.vault_info(vault_id=vault_id)
            if not vault_info:
                return action_result.set_status(phantom.APP_ERROR, f"Vault ID {vault_id} not found")
            vault_info = list(vault_info)
            file_path = vault_info[0]["path"]
            file_name = vault_info[0].get("name", os.path.basename(file_path))
        except Exception as e:
            return action_result.set_status(phantom.APP_ERROR, f"Vault error: {e}")

        try:
            result = send_photo(
                self._token, chat_id, file_path, file_name,
                caption=param.get("caption"),
                timeout=self._timeout + 30,
            )
        except TelegramAPIError as e:
            return action_result.set_status(phantom.APP_ERROR, str(e))

        photos = result.get("photo", [])
        photo_file_id = photos[-1]["file_id"] if photos else ""
        action_result.add_data({
            "message_id": result.get("message_id"),
            "photo_file_id": photo_file_id,
        })
        return action_result.set_status(phantom.APP_SUCCESS, "Photo sent")

    # ── Get Messages ───────────────────────────────────────────

    def _handle_get_messages(self, param):
        action_result = self.add_action_result(ActionResult(dict(param)))
        limit = int(param.get("limit", 10) or 10)
        offset = param.get("offset")
        chat_filter = param.get("chat_id", "").strip()

        try:
            updates = get_updates(
                self._token,
                offset=offset,
                limit=limit,
                timeout=self._timeout,
            )
        except TelegramAPIError as e:
            return action_result.set_status(phantom.APP_ERROR, str(e))

        count = 0
        for update in (updates or []):
            msg = update.get("message") or update.get("channel_post") or {}
            if not msg:
                continue

            msg_chat_id = str(msg.get("chat", {}).get("id", ""))
            if chat_filter and msg_chat_id != chat_filter:
                continue

            from_user = msg.get("from", {})
            from_name = (
                f"{from_user.get('first_name', '')} "
                f"{from_user.get('last_name', '')}"
            ).strip() or from_user.get("username", "unknown")

            action_result.add_data({
                "update_id": update.get("update_id"),
                "message_id": msg.get("message_id"),
                "from_user": from_name,
                "text": msg.get("text", "[non-text message]"),
                "date": str(msg.get("date", "")),
                "chat_id": msg_chat_id,
            })
            count += 1

        summary = {"total_messages": count}
        action_result.update_summary(summary)
        return action_result.set_status(phantom.APP_SUCCESS, f"Retrieved {count} message(s)")

    # ── Create Group ───────────────────────────────────────────

    def _handle_create_group(self, param):
        action_result = self.add_action_result(ActionResult(dict(param)))
        title = param.get("title", "").strip()
        user_ids_str = param.get("user_ids", "").strip()

        if not title:
            return action_result.set_status(phantom.APP_ERROR, "title is required")
        if not user_ids_str:
            return action_result.set_status(phantom.APP_ERROR, "user_ids is required")

        user_ids = [uid.strip() for uid in user_ids_str.split(",") if uid.strip()]

        try:
            result = create_new_group(
                self._token, title, user_ids, timeout=self._timeout
            )
        except TelegramAPIError as e:
            return action_result.set_status(phantom.APP_ERROR, str(e))

        action_result.add_data({
            "chat_id": str(result.get("id", "")),
            "title": result.get("title", title),
        })
        return action_result.set_status(phantom.APP_SUCCESS, f"Group '{title}' created")

    # ── Get Chat Info ──────────────────────────────────────────

    def _handle_get_chat_info(self, param):
        action_result = self.add_action_result(ActionResult(dict(param)))
        chat_id = param.get("chat_id", "").strip()
        if not chat_id:
            return action_result.set_status(phantom.APP_ERROR, "chat_id is required")

        try:
            result = get_chat(self._token, chat_id, timeout=self._timeout)
        except TelegramAPIError as e:
            return action_result.set_status(phantom.APP_ERROR, str(e))

        # Try to get member count
        member_count = None
        try:
            member_count = get_chat_member_count(self._token, chat_id, timeout=self._timeout)
        except TelegramAPIError:
            pass

        action_result.add_data({
            "id": result.get("id"),
            "type": result.get("type"),
            "title": result.get("title", result.get("first_name", "")),
            "member_count": member_count,
            "description": result.get("description", ""),
            "username": result.get("username", ""),
            "invite_link": result.get("invite_link", ""),
        })
        return action_result.set_status(phantom.APP_SUCCESS, "Chat info retrieved")

    # ── Get Chat Members ───────────────────────────────────────

    def _handle_get_chat_members(self, param):
        action_result = self.add_action_result(ActionResult(dict(param)))
        chat_id = param.get("chat_id", "").strip()
        if not chat_id:
            return action_result.set_status(phantom.APP_ERROR, "chat_id is required")

        try:
            count = get_chat_member_count(self._token, chat_id, timeout=self._timeout)
        except TelegramAPIError as e:
            return action_result.set_status(phantom.APP_ERROR, str(e))

        action_result.add_data({
            "member_count": count,
            "chat_id": chat_id,
        })
        return action_result.set_status(phantom.APP_SUCCESS, f"Member count: {count}")

    # ── Send Poll ──────────────────────────────────────────────

    def _handle_send_poll(self, param):
        action_result = self.add_action_result(ActionResult(dict(param)))
        chat_id = self._resolve_chat_id(param)
        if not chat_id:
            return action_result.set_status(phantom.APP_ERROR, "chat_id is required")

        question = param.get("question", "").strip()
        options_str = param.get("options", "").strip()
        if not question or not options_str:
            return action_result.set_status(phantom.APP_ERROR, "question and options are required")

        options = [o.strip() for o in options_str.split(",") if o.strip()]
        if len(options) < 2:
            return action_result.set_status(phantom.APP_ERROR, "At least 2 options are required")
        if len(options) > 10:
            return action_result.set_status(phantom.APP_ERROR, "Maximum 10 options allowed")

        try:
            result = send_poll(
                self._token, chat_id, question, options,
                is_anonymous=param.get("is_anonymous", True),
                poll_type=param.get("poll_type", "regular"),
                correct_option_id=param.get("correct_option_id"),
                allows_multiple_answers=param.get("allows_multiple_answers", False),
                timeout=self._timeout,
            )
        except TelegramAPIError as e:
            return action_result.set_status(phantom.APP_ERROR, str(e))

        action_result.add_data({
            "message_id": result.get("message_id"),
            "poll_id": result.get("poll", {}).get("id", ""),
        })
        return action_result.set_status(phantom.APP_SUCCESS, "Poll sent")

    # ── Delete Message ─────────────────────────────────────────

    def _handle_delete_message(self, param):
        action_result = self.add_action_result(ActionResult(dict(param)))
        chat_id = param.get("chat_id", "").strip()
        message_id = param.get("message_id")

        if not chat_id or not message_id:
            return action_result.set_status(phantom.APP_ERROR, "chat_id and message_id are required")

        try:
            delete_message(self._token, chat_id, message_id, timeout=self._timeout)
        except TelegramAPIError as e:
            return action_result.set_status(phantom.APP_ERROR, str(e))

        action_result.add_data({"deleted": True})
        return action_result.set_status(phantom.APP_SUCCESS, "Message deleted")

    # ── Edit Message ───────────────────────────────────────────

    def _handle_edit_message(self, param):
        action_result = self.add_action_result(ActionResult(dict(param)))
        chat_id = param.get("chat_id", "").strip()
        message_id = param.get("message_id")
        new_text = param.get("new_text", "").strip()

        if not chat_id or not message_id or not new_text:
            return action_result.set_status(
                phantom.APP_ERROR, "chat_id, message_id, and new_text are required"
            )

        try:
            result = edit_message_text(
                self._token, chat_id, message_id, new_text,
                parse_mode=param.get("parse_mode") or None,
                timeout=self._timeout,
            )
        except TelegramAPIError as e:
            return action_result.set_status(phantom.APP_ERROR, str(e))

        action_result.add_data({
            "message_id": result.get("message_id", message_id),
            "edited": True,
        })
        return action_result.set_status(phantom.APP_SUCCESS, "Message edited")

    # ── Forward Message ────────────────────────────────────────

    def _handle_forward_message(self, param):
        action_result = self.add_action_result(ActionResult(dict(param)))
        from_chat_id = param.get("from_chat_id", "").strip()
        to_chat_id = param.get("to_chat_id", "").strip()
        message_id = param.get("message_id")

        if not from_chat_id or not to_chat_id or not message_id:
            return action_result.set_status(
                phantom.APP_ERROR, "from_chat_id, to_chat_id, and message_id are required"
            )

        try:
            result = forward_message(
                self._token, from_chat_id, to_chat_id, message_id,
                timeout=self._timeout,
            )
        except TelegramAPIError as e:
            return action_result.set_status(phantom.APP_ERROR, str(e))

        fwd_from = result.get("forward_from", {})
        action_result.add_data({
            "message_id": result.get("message_id"),
            "forwarded_from": fwd_from.get("username", str(fwd_from.get("id", ""))),
        })
        return action_result.set_status(phantom.APP_SUCCESS, "Message forwarded")

    # ── Pin Message ────────────────────────────────────────────

    def _handle_pin_message(self, param):
        action_result = self.add_action_result(ActionResult(dict(param)))
        chat_id = param.get("chat_id", "").strip()
        message_id = param.get("message_id")

        if not chat_id or not message_id:
            return action_result.set_status(phantom.APP_ERROR, "chat_id and message_id are required")

        try:
            pin_chat_message(
                self._token, chat_id, message_id,
                disable_notification=param.get("disable_notification", False),
                timeout=self._timeout,
            )
        except TelegramAPIError as e:
            return action_result.set_status(phantom.APP_ERROR, str(e))

        action_result.add_data({"pinned": True})
        return action_result.set_status(phantom.APP_SUCCESS, "Message pinned")

    # ── Unpin Message ──────────────────────────────────────────

    def _handle_unpin_message(self, param):
        action_result = self.add_action_result(ActionResult(dict(param)))
        chat_id = param.get("chat_id", "").strip()
        message_id = param.get("message_id")

        if not chat_id:
            return action_result.set_status(phantom.APP_ERROR, "chat_id is required")

        try:
            unpin_chat_message(
                self._token, chat_id,
                message_id=message_id,
                timeout=self._timeout,
            )
        except TelegramAPIError as e:
            return action_result.set_status(phantom.APP_ERROR, str(e))

        action_result.add_data({"unpinned": True})
        msg = "All messages unpinned" if not message_id else "Message unpinned"
        return action_result.set_status(phantom.APP_SUCCESS, msg)

    # ── Set Chat Title ─────────────────────────────────────────

    def _handle_set_chat_title(self, param):
        action_result = self.add_action_result(ActionResult(dict(param)))
        chat_id = param.get("chat_id", "").strip()
        title = param.get("title", "").strip()

        if not chat_id or not title:
            return action_result.set_status(phantom.APP_ERROR, "chat_id and title are required")

        try:
            set_chat_title(self._token, chat_id, title, timeout=self._timeout)
        except TelegramAPIError as e:
            return action_result.set_status(phantom.APP_ERROR, str(e))

        action_result.add_data({"success": True})
        return action_result.set_status(phantom.APP_SUCCESS, f"Chat title set to '{title}'")

    # ── Set Chat Description ───────────────────────────────────

    def _handle_set_chat_description(self, param):
        action_result = self.add_action_result(ActionResult(dict(param)))
        chat_id = param.get("chat_id", "").strip()

        if not chat_id:
            return action_result.set_status(phantom.APP_ERROR, "chat_id is required")

        try:
            set_chat_description(
                self._token, chat_id,
                description=param.get("description", ""),
                timeout=self._timeout,
            )
        except TelegramAPIError as e:
            return action_result.set_status(phantom.APP_ERROR, str(e))

        action_result.add_data({"success": True})
        return action_result.set_status(phantom.APP_SUCCESS, "Chat description updated")

    # ── Ban User ───────────────────────────────────────────────

    def _handle_ban_user(self, param):
        action_result = self.add_action_result(ActionResult(dict(param)))
        chat_id = param.get("chat_id", "").strip()
        user_id = param.get("user_id")

        if not chat_id or not user_id:
            return action_result.set_status(phantom.APP_ERROR, "chat_id and user_id are required")

        try:
            ban_chat_member(
                self._token, chat_id, user_id,
                until_date=param.get("until_date"),
                revoke_messages=param.get("revoke_messages", False),
                timeout=self._timeout,
            )
        except TelegramAPIError as e:
            return action_result.set_status(phantom.APP_ERROR, str(e))

        action_result.add_data({"banned": True})
        return action_result.set_status(phantom.APP_SUCCESS, f"User {user_id} banned")

    # ── Unban User ─────────────────────────────────────────────

    def _handle_unban_user(self, param):
        action_result = self.add_action_result(ActionResult(dict(param)))
        chat_id = param.get("chat_id", "").strip()
        user_id = param.get("user_id")

        if not chat_id or not user_id:
            return action_result.set_status(phantom.APP_ERROR, "chat_id and user_id are required")

        try:
            unban_chat_member(self._token, chat_id, user_id, timeout=self._timeout)
        except TelegramAPIError as e:
            return action_result.set_status(phantom.APP_ERROR, str(e))

        action_result.add_data({"unbanned": True})
        return action_result.set_status(phantom.APP_SUCCESS, f"User {user_id} unbanned")

    # ── Get Webhook Info ───────────────────────────────────────

    def _handle_get_webhook_info(self, param):
        action_result = self.add_action_result(ActionResult(dict(param)))

        try:
            result = get_webhook_info(self._token, timeout=self._timeout)
        except TelegramAPIError as e:
            return action_result.set_status(phantom.APP_ERROR, str(e))

        action_result.add_data({
            "url": result.get("url", ""),
            "has_custom_certificate": result.get("has_custom_certificate", False),
            "pending_update_count": result.get("pending_update_count", 0),
            "last_error_message": result.get("last_error_message", ""),
            "last_error_date": result.get("last_error_date", ""),
        })
        return action_result.set_status(phantom.APP_SUCCESS, "Webhook info retrieved")

    # ── Set Webhook ────────────────────────────────────────────

    def _handle_set_webhook(self, param):
        action_result = self.add_action_result(ActionResult(dict(param)))

        url = param.get("url", "").strip()
        allowed_str = param.get("allowed_updates", "").strip()
        allowed = [u.strip() for u in allowed_str.split(",") if u.strip()] if allowed_str else None

        try:
            set_webhook(
                self._token, url=url or None,
                allowed_updates=allowed,
                timeout=self._timeout,
            )
        except TelegramAPIError as e:
            return action_result.set_status(phantom.APP_ERROR, str(e))

        action_result.add_data({"success": True})
        msg = f"Webhook set to {url}" if url else "Webhook removed"
        return action_result.set_status(phantom.APP_SUCCESS, msg)

    # ── Send Alert ─────────────────────────────────────────────

    def _handle_send_alert(self, param):
        action_result = self.add_action_result(ActionResult(dict(param)))
        chat_id = self._resolve_chat_id(param)
        if not chat_id:
            return action_result.set_status(
                phantom.APP_ERROR,
                "chat_id is required (provide in action or set default_chat_id in asset)",
            )

        severity = param.get("severity", "medium")
        title = param.get("title", "Security Alert")
        description = param.get("description", "")

        alert_text = format_alert_message(
            severity, title, description,
            ioc_type=param.get("ioc_type"),
            ioc_value=param.get("ioc_value"),
            source=param.get("source"),
        )

        try:
            result = send_message(
                self._token, chat_id, alert_text,
                parse_mode="HTML",
                timeout=self._timeout,
            )
        except TelegramAPIError as e:
            return action_result.set_status(phantom.APP_ERROR, str(e))

        action_result.add_data({
            "message_id": result.get("message_id"),
            "chat_id": str(result.get("chat", {}).get("id", chat_id)),
        })
        return action_result.set_status(phantom.APP_SUCCESS, f"{severity.upper()} alert sent")

    # ── Ask Question ───────────────────────────────────────────

    def _handle_ask_question(self, param):
        action_result = self.add_action_result(ActionResult(dict(param)))
        chat_id = self._resolve_chat_id(param)
        if not chat_id:
            return action_result.set_status(phantom.APP_ERROR, "chat_id is required")

        question = param.get("question", "").strip()
        options_str = param.get("options", "").strip()
        timeout_seconds = int(param.get("timeout_seconds", 300) or 300)

        if not question or not options_str:
            return action_result.set_status(phantom.APP_ERROR, "question and options are required")

        options = [o.strip() for o in options_str.split(",") if o.strip()]
        if len(options) < 2:
            return action_result.set_status(phantom.APP_ERROR, "At least 2 options are required")

        # Build inline keyboard
        keyboard_buttons = []
        for opt in options:
            keyboard_buttons.append({"text": opt, "callback_data": opt})

        reply_markup = {
            "inline_keyboard": [keyboard_buttons],
        }

        self.save_progress(f"Sending question to {chat_id}...")
        try:
            result = send_message(
                self._token, chat_id, question,
                reply_markup=reply_markup,
                timeout=self._timeout,
            )
        except TelegramAPIError as e:
            return action_result.set_status(phantom.APP_ERROR, str(e))

        message_id = result.get("message_id")
        self.save_progress(f"Question sent (msg {message_id}). Waiting for response...")

        # Poll for callback
        cb_result = wait_for_callback(
            self._token, message_id, chat_id,
            timeout_seconds=timeout_seconds,
        )

        action_result.add_data({
            "message_id": message_id,
            "response": cb_result.get("response"),
            "responder_id": cb_result.get("responder_id"),
            "responder_name": cb_result.get("responder_name"),
            "timed_out": cb_result.get("timed_out", False),
        })

        if cb_result.get("timed_out"):
            return action_result.set_status(
                phantom.APP_SUCCESS,
                f"Question sent but no response within {timeout_seconds}s",
            )

        return action_result.set_status(
            phantom.APP_SUCCESS,
            f"Response: {cb_result.get('response')} from {cb_result.get('responder_name')}",
        )

    # ── Get User Info ──────────────────────────────────────────

    def _handle_get_user_info(self, param):
        action_result = self.add_action_result(ActionResult(dict(param)))
        chat_id = param.get("chat_id", "").strip()
        user_id = param.get("user_id")

        if not chat_id or not user_id:
            return action_result.set_status(phantom.APP_ERROR, "chat_id and user_id are required")

        try:
            result = get_chat_member(self._token, chat_id, user_id, timeout=self._timeout)
        except TelegramAPIError as e:
            return action_result.set_status(phantom.APP_ERROR, str(e))

        user = result.get("user", {})
        action_result.add_data({
            "user_id": user.get("id"),
            "username": user.get("username", ""),
            "first_name": user.get("first_name", ""),
            "last_name": user.get("last_name", ""),
            "status": result.get("status", ""),
            "is_bot": user.get("is_bot", False),
        })
        return action_result.set_status(phantom.APP_SUCCESS, "User info retrieved")

    # ── Leave Chat ─────────────────────────────────────────────

    def _handle_leave_chat(self, param):
        action_result = self.add_action_result(ActionResult(dict(param)))
        chat_id = param.get("chat_id", "").strip()
        if not chat_id:
            return action_result.set_status(phantom.APP_ERROR, "chat_id is required")

        try:
            leave_chat(self._token, chat_id, timeout=self._timeout)
        except TelegramAPIError as e:
            return action_result.set_status(phantom.APP_ERROR, str(e))

        action_result.add_data({"left": True})
        return action_result.set_status(phantom.APP_SUCCESS, "Bot left the chat")

    # ── Create Invite Link ─────────────────────────────────────

    def _handle_create_invite_link(self, param):
        action_result = self.add_action_result(ActionResult(dict(param)))
        chat_id = param.get("chat_id", "").strip()
        if not chat_id:
            return action_result.set_status(phantom.APP_ERROR, "chat_id is required")

        try:
            result = create_chat_invite_link(
                self._token, chat_id,
                name=param.get("name"),
                expire_date=param.get("expire_date"),
                member_limit=param.get("member_limit"),
                timeout=self._timeout,
            )
        except TelegramAPIError as e:
            return action_result.set_status(phantom.APP_ERROR, str(e))

        action_result.add_data({
            "invite_link": result.get("invite_link", ""),
            "name": result.get("name", ""),
        })
        return action_result.set_status(phantom.APP_SUCCESS, "Invite link created")

    # ── Action Router ──────────────────────────────────────────

    def handle_action(self, param):
        action_id = self.get_action_identifier()
        self.debug_print(f"Action: {action_id}")

        handlers = {
            "test_connectivity":    self._handle_test_connectivity,
            "send_message":         self._handle_send_message,
            "send_document":        self._handle_send_document,
            "send_photo":           self._handle_send_photo,
            "get_messages":         self._handle_get_messages,
            "create_group":         self._handle_create_group,
            "get_chat_info":        self._handle_get_chat_info,
            "get_chat_members":     self._handle_get_chat_members,
            "send_poll":            self._handle_send_poll,
            "delete_message":       self._handle_delete_message,
            "edit_message":         self._handle_edit_message,
            "forward_message":      self._handle_forward_message,
            "pin_message":          self._handle_pin_message,
            "unpin_message":        self._handle_unpin_message,
            "set_chat_title":       self._handle_set_chat_title,
            "set_chat_description": self._handle_set_chat_description,
            "ban_user":             self._handle_ban_user,
            "unban_user":           self._handle_unban_user,
            "get_webhook_info":     self._handle_get_webhook_info,
            "set_webhook":          self._handle_set_webhook,
            "send_alert":           self._handle_send_alert,
            "ask_question":         self._handle_ask_question,
            "get_user_info":        self._handle_get_user_info,
            "leave_chat":           self._handle_leave_chat,
            "create_invite_link":   self._handle_create_invite_link,
        }

        if action_id in handlers:
            return handlers[action_id](param)

        return phantom.APP_ERROR


if __name__ == "__main__":
    import sys

    with open(sys.argv[1]) as f:
        in_json = json.loads(f.read())

    connector = TelegramBotConnector()
    connector.print_progress_message = True
    ret_val = connector.handle_action(json.dumps(in_json), None)
    print(json.dumps(json.loads(connector.get_action_results()), indent=4))
    sys.exit(0 if phantom.APP_SUCCESS == ret_val else 1)
