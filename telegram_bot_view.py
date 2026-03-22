"""
Custom widget view functions for Telegram Bot SOAR app.
"""


def display_get_messages(provides, all_app_runs, context):
    """Build context for the get_messages custom widget."""
    context["results"] = []
    for summary, action_results in all_app_runs:
        for result in action_results:
            if result.get_status() == "success":
                data_list = result.get_data()
                context["results"].append({
                    "data": data_list,
                    "summary": result.get_summary(),
                    "param": result.get_param(),
                })
    return "/widgets/telegram_bot_view.html"
