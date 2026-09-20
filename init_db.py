import sqlite3
import random

def init_db():
    conn = sqlite3.connect('biats.db')
    c = conn.cursor()

    # Drop existing tables
    c.execute('DROP TABLE IF EXISTS patients')
    c.execute('DROP TABLE IF EXISTS conversations')

    # Create new patients table with ward_id and doctor_rank
    c.execute('''
        CREATE TABLE patients (
            patient_id INTEGER PRIMARY KEY,
            name TEXT,
            room_number TEXT,
            ward_id INTEGER,
            doctor_rank INTEGER
        )
    ''')

    # Create new conversations table with ward_id
    c.execute('''
        CREATE TABLE conversations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_id INTEGER,
            ward_id INTEGER,
            raw_input TEXT,
            rag_output TEXT,
            triage TEXT,
            probability REAL,
            secondary_rag_output TEXT,
            secondary_probability REAL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            responded_nurse_id INTEGER,
            nurse_responded_at TIMESTAMP,
            response_time_sec INTEGER,
            nurse_feedback TEXT
        )
    ''')
    
    first_names = ["James", "Mary", "Robert", "Patricia", "John", "Jennifer", "Michael", "Linda", "David", "Elizabeth",
                   "William", "Barbara", "Richard", "Susan", "Joseph", "Jessica", "Thomas", "Sarah", "Charles", "Karen"]
    last_names = ["Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller", "Davis", "Rodriguez", "Martinez"]

    # Generate 40 patients (20 in Ward 1, 20 in Ward 2)
    # Ranks between 1 (Stable) to 10 (Critical)
    for i in range(1, 41):
        name = f"{random.choice(first_names)} {random.choice(last_names)}"
        ward = 1 if i <= 20 else 2
        room = f"{ward}0{i if i <= 20 else i-20}" if i % 20 < 10 else f"{ward}{i if i <= 20 else i-20}"
        rank = random.randint(1, 10)
        c.execute('INSERT INTO patients (patient_id, name, room_number, ward_id, doctor_rank) VALUES (?, ?, ?, ?, ?)',
                  (i, name, room, ward, rank))

    conn.commit()
    conn.close()
    print("Hospital Enterprise Ward Database Initialized: 40 Patients across 2 Wards.")

if __name__ == '__main__':
    init_db()
