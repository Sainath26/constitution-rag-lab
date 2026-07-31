import psycopg as pg

def get_connection():
    connection = pg.connect(
        host = 'localhost',
        dbname = 'chat_store',
        port = 5433,
        user = 'harish',
        password = 'harish@123',
    )
    return connection

