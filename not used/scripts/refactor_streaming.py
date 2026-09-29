from pathlib import Path

p = Path('app/api/v1/endpoints/widget.py')
t = p.read_text()
t = t.replace('from fastapi import APIRouter,', 'from fastapi import BackgroundTasks, APIRouter,')
t = t.replace('async def send_widget_message(', 'def send_widget_message(')
t = t.replace('    payload: MessageSendRequest,\n', '    payload: MessageSendRequest,\n    background_tasks: BackgroundTasks,\n')
start = t.index('    # mark conversation as incomplete')
end = t.index('    return APIResponse(success=True, data=MessageSendResponse', start)
t = t[:start] + '''    # Starlette tracks this task and awaits it during graceful shutdown.
    background_tasks.add_task(
        stream_widget_reply, conversation.id, payload.chatbot_id, message.id, payload.message
    )

''' + t[end:]
t = 'from app.services.widget_chat import stream_widget_reply\n' + t
p.write_text(t)
p = Path('app/services/chatbot_services.py')
t = p.read_text()
start = t.index('def get_or_create_conversation(')
end = t.index('def add_message(', start)
# This helper only supported the disabled legacy router and referred to missing columns.
t = t[:start] + t[end:]
t = t.replace('    session.add(message)\n', '''    conversation = session.get(ChatbotConversation, conversation_id)
    if conversation is not None:
        conversation.last_message_at = _utc_now()
    session.add(message)
''')
t = t.replace('    offset: int = 0,\n', '    offset: int = 0,\n    newest: bool = False,\n')
t = t.replace('.order_by(ChatbotMessage.created_at.asc())', '.order_by(ChatbotMessage.created_at.desc() if newest else ChatbotMessage.created_at.asc(), ChatbotMessage.id.desc() if newest else ChatbotMessage.id.asc())')
t = t.replace('    return list(session.scalars(statement))\n', '    return list(session.scalars(statement))\n', 1)
pos = t.rindex('    return list(session.scalars(statement))')
t = t[:pos] + '    messages = list(session.scalars(statement))\n    return list(reversed(messages)) if newest else messages\n' + t[pos+len('    return list(session.scalars(statement))\n'):]
p.write_text(t)
