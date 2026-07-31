from .connection import get_connection
from psycopg.rows import dict_row


def list_sessions():
    with get_connection() as connection:
        with connection.cursor(row_factory=dict_row) as cursor:
            cursor.execute("SELECT ID as session_id, title, created_at FROM chat_sessions ORDER BY created_at DESC")
            output = cursor.fetchall()
            print(output)
            return output

def get_session(session_id):
    with get_connection() as connection:
        with connection.cursor(row_factory=dict_row) as cursor:
            cursor.execute("SELECT ID as session_id, title, created_at FROM chat_sessions WHERE ID= %s",(session_id,))
            output =  cursor.fetchone()
            print(output)
            return output

def create_session(session_id,title):
    with get_connection() as connection:
        with connection.cursor(row_factory = dict_row) as cursor:
            cursor.execute("INSERT INTO chat_sessions (ID, title) values (%s,%s)",(session_id,title))
            return True

def add_message(session_id, role, content):
    with get_connection() as connection:
        with connection.cursor(row_factory = dict_row) as cursor:
            cursor.execute("INSERT INTO messages (SESSION_ID, ROLE, MESSAGE_TEXT) values(%s,%s,%s)",(session_id,role,content))
            return True

def get_messages(session_id):
    with get_connection() as connection:
        with connection.cursor(row_factory = dict_row) as cursor:
            cursor.execute("SELECT ROLE, MESSAGE_TEXT FROM messages WHERE SESSION_ID = %s ORDER BY ID ASC",(session_id,))
            output = cursor.fetchall()
            return output



