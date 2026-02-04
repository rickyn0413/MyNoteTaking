import sqlite3
import os

DB_PATH = os.path.join(os.getcwd(), 'database', 'app.db')

def migrate():
    if not os.path.exists(DB_PATH):
        print(f"Database not found at {DB_PATH}")
        return

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # check existing columns
    cursor.execute("PRAGMA table_info(note)")
    columns = [row[1] for row in cursor.fetchall()]

    new_columns = {
        "tags": "TEXT",
        "event_start_date": "DATETIME",
        "event_end_date": "DATETIME"
    }

    for col_name, col_type in new_columns.items():
        if col_name not in columns:
            print(f"Adding column {col_name}...")
            try:
                cursor.execute(f"ALTER TABLE note ADD COLUMN {col_name} {col_type}")
                # Backfill tags if needed as per plan (optional but recommended '[]')
                if col_name == 'tags':
                     cursor.execute(f"UPDATE note SET tags = '[]' WHERE tags IS NULL")
                print(f"Added {col_name} successfully.")
            except sqlite3.OperationalError as e:
                print(f"Error adding {col_name}: {e}")
        else:
            print(f"Column {col_name} already exists.")
            
    conn.commit()
    conn.close()
    print("Migration completed.")

if __name__ == '__main__':
    migrate()
