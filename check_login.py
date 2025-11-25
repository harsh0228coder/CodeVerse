import sqlite3
import bcrypt

def check_database():
    try:
        # Connect to the database
        conn = sqlite3.connect('users.db')
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        # Check if users table exists
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='users'")
        if not cursor.fetchone():
            print("Error: 'users' table does not exist in the database.")
            return False
        
        # Get all users
        cursor.execute('SELECT id, username, email, password_hash FROM users')
        users = cursor.fetchall()
        
        if not users:
            print("No users found in the database.")
            return False
            
        print(f"Found {len(users)} users in the database:")
        for user in users:
            print(f"- ID: {user['id']}, Username: {user['username']}, Email: {user['email']}")
        
        # Test login with the first user
        if users:
            test_user = users[0]
            print(f"\nTesting login for user: {test_user['username']}")
            
            # Try to verify the password (this is just a test, we don't know the actual password)
            try:
                password_hash = test_user['password_hash']
                if isinstance(password_hash, str):
                    password_hash = password_hash.encode('utf-8')
                
                # This will always fail since we don't know the password, but we can check if bcrypt works
                test_password = "test_password_that_wont_work"
                try:
                    bcrypt.checkpw(test_password.encode('utf-8'), password_hash)
                    print("BCrypt password verification works (but password is incorrect)")
                except Exception as e:
                    print(f"BCrypt password verification failed: {str(e)}")
            except Exception as e:
                print(f"Error testing password verification: {str(e)}")
        
        conn.close()
        return True
        
    except Exception as e:
        print(f"Error accessing database: {str(e)}")
        return False

if __name__ == "__main__":
    check_database()
