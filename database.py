import os
import psycopg2
from psycopg2.extras import RealDictCursor
import sqlite3

def get_db_connection():
    """Create database connection - PostgreSQL for production, SQLite for local"""
    database_url = os.getenv('DATABASE_URL')
    
    if database_url:
        # PostgreSQL (Production)
        conn = psycopg2.connect(database_url)
        conn.row_factory = RealDictCursor
        return conn
    else:
        # SQLite (Local Development)
        conn = sqlite3.connect('users.db')
        conn.row_factory = sqlite3.Row
        return conn

def execute_query(query, params=None):
    """Execute query with proper parameter binding for both databases"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Convert ? to %s for PostgreSQL
    if os.getenv('DATABASE_URL'):
        query = query.replace('?', '%s')
    
    if params:
        cursor.execute(query, params)
    else:
        cursor.execute(query)
    
    return conn, cursor
