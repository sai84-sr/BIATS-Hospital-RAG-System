@echo off
echo Starting BIATS System V1 Stable...
python -u biats_hospital_server.py --model_path "clinicalbert_model" --db_path "./biats_chroma_db" --collection_name "patient_intents_1m"
pause
