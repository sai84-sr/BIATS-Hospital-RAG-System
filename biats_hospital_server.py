import os
import argparse
import sqlite3
import random
import time
from flask import Flask, render_template, request, jsonify
from flask_socketio import SocketIO, emit
from sentence_transformers import SentenceTransformer
import chromadb
import threading
import math

app = Flask(__name__)
socketio = SocketIO(app, cors_allowed_origins="*")

# Globals for the RAG engine
embedding_model = None
chroma_client = None
collection = None

def get_db():
    conn = sqlite3.connect('biats.db', check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn

def calculate_probability(distance):
    # L2 distance. Smaller is better. 
    # Example heuristic: dist=0 -> 100%, dist=1 -> ~80%, dist=2 -> ~60%
    prob = max(0.0, 100.0 - (distance * 20.0))
    return round(prob, 1)

def get_triage(intent):
    intent = intent.lower()
    if "pain" in intent or "suction" in intent or "code" in intent or "doctor" in intent:
        return "CRITICAL"
    elif "bathroom" in intent or "nurse" in intent:
        return "URGENT"
    return "ROUTINE"

@app.route('/')
def index():
    return "Welcome to BIATS-II Ward Hub. Navigate to /patient, /ward/1, or /admin"

@app.route('/patient')
def patient_lobby_view():
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT * FROM patients")
    patients = c.fetchall()
    conn.close()
    return render_template('patient_lobby.html', patients=patients)

@app.route('/patient/<int:patient_id>')
def patient_view(patient_id):
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT * FROM patients WHERE patient_id=?", (patient_id,))
    pt = c.fetchone()
    c.execute("SELECT * FROM patients ORDER BY patient_id ASC")
    all_patients = c.fetchall()
    conn.close()
    if not pt:
        return "Patient not found", 404
    return render_template('patient.html', patient_id=patient_id, ward=pt['ward_id'], all_patients=all_patients, current_patient_name=pt['name'], current_room=pt['room_number'])

@app.route('/ward/<int:ward_id>')
def ward_view(ward_id):
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT * FROM patients WHERE ward_id=? ORDER BY doctor_rank DESC", (ward_id,))
    patients = c.fetchall()
    conn.close()
    # 15 nurses per ward. We can just pass the list of nurses to the template.
    nurses = [f"Nurse {ward_id}.{i}" for i in range(1, 16)]
    return render_template('ward.html', ward_id=ward_id, patients=patients, nurses=nurses)

@app.route('/admin')
def admin_view():
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT * FROM patients ORDER BY ward_id ASC, doctor_rank DESC")
    patients = c.fetchall()
    conn.close()
    return render_template('admin.html', patients=patients)

@app.route('/api/conversations/<int:patient_id>')
def api_get_conversations(patient_id):
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT * FROM conversations WHERE patient_id=? ORDER BY created_at DESC", (patient_id,))
    data = [dict(r) for r in c.fetchall()]
    conn.close()
    return jsonify(data)

@socketio.on('join_patient')
def on_join_patient(data):
    # Patient joins their own room to receive targeted alerts
    room = f"patient_{data['patient_id']}"
    from flask_socketio import join_room
    join_room(room)

@socketio.on('patient_message')
def handle_patient_message(data):
    try:
        pid = int(data.get('patient_id'))
        raw_input = data.get('text', '').strip()
        room = data.get('room', f'10{pid}') # fallback to 10X
        
        conn = get_db()
        c = conn.cursor()
        c.execute("SELECT ward_id, name, room_number FROM patients WHERE patient_id=?", (pid,))
        row = c.fetchone()
        ward_id = row['ward_id'] if row else 1
        patient_name = row['name'] if row else f"Patient {pid}"
        room_number = row['room_number'] if row else f"10{pid}"

        # Search RAG with n_results=3 to handle low confidence fallback
        results = collection.query(query_texts=[raw_input], n_results=3)
        
        meta_list = results['metadatas'][0]
        dist_list = results['distances'][0]
        
        primary_intent = meta_list[0]['intent']
        prob1 = calculate_probability(dist_list[0])
        triage = get_triage(primary_intent)
        
        sec_intent = None
        prob2 = None
        ter_intent = None
        prob3 = None
        
        # If confidence is < 60%, provide the secondary option
        if prob1 < 60.0 and len(meta_list) > 1:
            sec_intent = meta_list[1]['intent']
            prob2 = calculate_probability(dist_list[1])
            
        # If confidence is < 50%, provide the tertiary option
        if prob1 < 50.0 and len(meta_list) > 2:
            ter_intent = meta_list[2]['intent']
            prob3 = calculate_probability(dist_list[2])

        # Insert conversation
        c.execute("""
            INSERT INTO conversations 
            (patient_id, ward_id, raw_input, rag_output, triage, probability, secondary_rag_output, secondary_probability) 
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (pid, ward_id, raw_input, primary_intent, triage, prob1, sec_intent, prob2))
        conv_id = c.lastrowid
        c.execute("SELECT created_at FROM conversations WHERE id=?", (conv_id,))
        created_at_row = c.fetchone()
        created_at = created_at_row['created_at'] if created_at_row else ''
        
        conn.commit()
        conn.close()
        
        # Broadcast to all hubs

        payload = {
            'conv_id': conv_id,
            'patient_id': pid,
            'patient_name': patient_name,
            'room_number': room_number,
            'ward_id': ward_id,
            'raw_input': raw_input,
            'rag_output': primary_intent,
            'probability': prob1,
            'secondary_rag_output': sec_intent,
            'secondary_probability': prob2,
            'tertiary_rag_output': ter_intent,
            'tertiary_probability': prob3,
            'triage': triage,
            'created_at': created_at
        }
        emit('new_request', payload, broadcast=True)
    except Exception as e:
        import traceback
        print("ERROR IN handle_patient_message:", e)
        traceback.print_exc()

@socketio.on('hub_dispatch')
def handle_hub_dispatch(data):
    # Ward Hub dispatched a nurse
    conv_id = data['conv_id']
    dispatched_nurse = data['nurse_id']
    
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT patient_id FROM conversations WHERE id=?", (conv_id,))
    row = c.fetchone()
    patient_id = row['patient_id'] if row else None
    conn.close()
    
    # Notify everyone the request is being handled
    emit('request_handled', {'conv_id': conv_id, 'responded_nurse_id': dispatched_nurse, 'patient_id': patient_id}, broadcast=True)

@socketio.on('hub_feedback')
def handle_hub_feedback(data):
    conv_id = data['conv_id']
    status = data['status']
    correct_intent = data['correct_intent']
    nurse_id = data['responded_nurse_id']
    
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT raw_input, patient_id FROM conversations WHERE id=?", (conv_id,))
    row = c.fetchone()
    
    if row:
        # Heal the database if it was incorrect
        if status == 'incorrect' and correct_intent:
            print(f"[HEALING RAG] Adding '{row['raw_input']}' -> {correct_intent}")
            doc_id = f"healed_{int(time.time())}_{random.randint(100,999)}"
            collection.add(
                documents=[row['raw_input']],
                metadatas=[{"intent": correct_intent}],
                ids=[doc_id]
            )
            
        c.execute("""
            UPDATE conversations 
            SET responded_nurse_id=?, nurse_responded_at=CURRENT_TIMESTAMP, 
                response_time_sec=CAST((julianday(CURRENT_TIMESTAMP) - julianday(created_at))*86400 AS INTEGER),
                nurse_feedback=? 
            WHERE id=?
        """, (nurse_id, status, conv_id))
        conn.commit()
    conn.close()

@socketio.on('admin_message')
def handle_admin_message(data):
    # Fallback/old method
    room = f"patient_{data['patient_id']}"
    emit('admin_alert', {'message': data['message']}, room=room)

@socketio.on('admin_ward_alert')
def handle_admin_ward_alert(data):
    # Admin pushing an alert to a specific ward
    ward_id = data.get('ward_id')
    patient_id = data.get('patient_id')
    message = data.get('message')
    targets = data.get('targets', ['ward', 'patient'])
    alert_id = f"alert_{int(time.time())}_{random.randint(1000, 9999)}"
    
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT name, room_number FROM patients WHERE patient_id=?", (patient_id,))
    row = c.fetchone()
    patient_name = row['name'] if row else f"Patient {patient_id}"
    room_number = row['room_number'] if row else f"10{patient_id}"
    conn.close()

    # Broadcast to everyone (Ward filters by ward_id, Admin filters by alert_id, Patient filters by targets)
    emit('incoming_admin_alert', {
        'alert_id': alert_id,
        'ward_id': ward_id,
        'patient_id': patient_id,
        'patient_name': patient_name,
        'room_number': room_number,
        'message': message,
        'targets': targets,
        'timestamp': time.strftime("%H:%M:%S")
    }, broadcast=True)

@socketio.on('ward_alert_ack')
def handle_ward_alert_ack(data):
    # Ward responds to an admin alert
    emit('admin_alert_update', {
        'alert_id': data.get('alert_id'),
        'status': data.get('status'), # 'accepted', 'ignored', 'waitlisted'
        'ward_id': data.get('ward_id'),
        'nurse_id': data.get('nurse_id')
    }, broadcast=True)


# --- BACKGROUND VITALS THREAD ---
def vitals_background_thread():
    # 40 patients with realistic physiological profiles
    profiles = ['stable', 'tachycardia', 'bradycardia', 'respiratory_distress']
    vitals_mem = {}
    
    for i in range(1, 41):
        prof = random.choices(profiles, weights=[70, 10, 10, 10])[0]
        
        if prof == 'stable':
            base_hr, base_spo2 = random.randint(65, 80), random.randint(97, 100)
        elif prof == 'tachycardia':
            base_hr, base_spo2 = random.randint(100, 130), random.randint(95, 98)
        elif prof == 'bradycardia':
            base_hr, base_spo2 = random.randint(45, 55), random.randint(96, 99)
        else: # respiratory_distress
            base_hr, base_spo2 = random.randint(85, 110), random.randint(85, 92)
            
        vitals_mem[i] = {
            'profile': prof,
            'base_hr': base_hr,
            'base_spo2': base_spo2,
            'phase': random.uniform(0, 2 * math.pi),
            'hr': base_hr,
            'spo2': base_spo2
        }
        
    while True:
        payload = {}
        for i in range(1, 41):
            v = vitals_mem[i]
            
            # Respiratory sinus arrhythmia: HR varies with breathing
            v['phase'] += 0.2
            hr_variation = math.sin(v['phase']) * 2.5
            
            # Random micro-jitter
            hr_noise = random.uniform(-1.5, 1.5)
            spo2_noise = random.uniform(-0.5, 0.5)
            
            # Occasional anomalies
            if v['profile'] == 'respiratory_distress' and random.random() < 0.1:
                spo2_noise -= random.uniform(1.0, 3.0)
            if v['profile'] == 'tachycardia' and random.random() < 0.1:
                hr_noise += random.uniform(3.0, 8.0)
                
            # Smoothing (EMA) towards dynamic target
            target_hr = v['base_hr'] + hr_variation + hr_noise
            target_spo2 = v['base_spo2'] + spo2_noise
            
            v['hr'] = v['hr'] * 0.6 + target_hr * 0.4
            v['spo2'] = v['spo2'] * 0.8 + target_spo2 * 0.2
            
            # Clamp limits
            final_hr = max(30, min(220, round(v['hr'])))
            final_spo2 = max(50, min(100, round(v['spo2'])))
            
            payload[str(i)] = {'hr': final_hr, 'spo2': final_spo2}
            
        socketio.emit('vitals_update', payload)
        socketio.sleep(2)

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument("--model_path", required=True)
    parser.add_argument("--db_path", required=True)
    parser.add_argument("--collection_name", required=True)
    args = parser.parse_args()

    print(f"Loading embedding model from {args.model_path}...")
    embedding_model = SentenceTransformer(args.model_path)
    
    print(f"Connecting to ChromaDB at {args.db_path}...")
    
    from chromadb.utils import embedding_functions
    sentence_transformer_ef = embedding_functions.SentenceTransformerEmbeddingFunction(model_name=args.model_path)
    
    chroma_client = chromadb.PersistentClient(path=args.db_path)
    collection = chroma_client.get_collection(args.collection_name, embedding_function=sentence_transformer_ef)
    print("AI Database Loaded!")

    socketio.start_background_task(vitals_background_thread)
    print("Background Vitals Engine Started (40 Patients)")

    socketio.run(app, host='0.0.0.0', port=5050, debug=False, use_reloader=False)
