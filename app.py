import os
import shutil
import json
import uuid
import zipfile
from datetime import datetime
from flask import Flask, request, jsonify, render_template, send_from_directory
from apscheduler.schedulers.background import BackgroundScheduler

app = Flask(__name__)
DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')
BACKUP_DIR = os.path.join(DATA_DIR, 'backups')
LOGS_FILE = os.path.join(DATA_DIR, 'logs.json')
JOBS_FILE = os.path.join(DATA_DIR, 'jobs.json')

# Ensure directories exist
os.makedirs(BACKUP_DIR, exist_ok=True)
if not os.path.exists(LOGS_FILE):
    with open(LOGS_FILE, 'w') as f:
        json.dump([], f)
if not os.path.exists(JOBS_FILE):
    with open(JOBS_FILE, 'w') as f:
        json.dump([], f)

scheduler = BackgroundScheduler()

def add_log(status, message, source=None, backup_file=None):
    with open(LOGS_FILE, 'r') as f:
        logs = json.load(f)
    
    log_entry = {
        'id': str(uuid.uuid4()),
        'timestamp': datetime.now().isoformat(),
        'status': status,
        'message': message,
        'source': source,
        'backup_file': backup_file
    }
    logs.insert(0, log_entry) # Add to beginning
    # Keep last 200 logs
    logs = logs[:200]
    
    with open(LOGS_FILE, 'w') as f:
        json.dump(logs, f, indent=4)

def perform_backup(source_path, job_id=None):
    if not os.path.exists(source_path):
        add_log('error', f"Source path does not exist: {source_path}", source_path)
        return False
        
    try:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        base_name = os.path.basename(os.path.normpath(source_path))
        if not base_name: # Handle root drives or similar cases
            base_name = "drive_backup"
            
        archive_name = f"{base_name}_{timestamp}"
        archive_path = os.path.join(BACKUP_DIR, archive_name)
        
        # Determine if it's a file or directory
        if os.path.isfile(source_path):
            # Zip single file
            zip_path = archive_path + '.zip'
            with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
                zipf.write(source_path, os.path.basename(source_path))
        else:
            # Zip directory
            shutil.make_archive(archive_path, 'zip', source_path)
            zip_path = archive_path + '.zip'
            
        file_size = os.path.getsize(zip_path)
        size_mb = round(file_size / (1024 * 1024), 2)
        
        message = f"Successfully backed up {base_name} ({size_mb} MB)"
        if job_id:
            message = f"[Scheduled] {message}"
            
        add_log('success', message, source_path, archive_name + '.zip')
        return True
    except Exception as e:
        add_log('error', f"Backup failed: {str(e)}", source_path)
        return False

# Initialize scheduler from saved jobs
def init_scheduler():
    with open(JOBS_FILE, 'r') as f:
        jobs = json.load(f)
        
    for job in jobs:
        try:
            schedule_job_internal(job['id'], job['source_path'], job['interval_type'], job['interval_value'])
        except Exception as e:
            print(f"Failed to load job {job['id']}: {e}")

def schedule_job_internal(job_id, source_path, interval_type, interval_value):
    trigger_args = {interval_type: interval_value}
    scheduler.add_job(
        id=job_id,
        func=perform_backup,
        args=[source_path, job_id],
        trigger='interval',
        **trigger_args,
        replace_existing=True
    )

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/stats')
def get_stats():
    total_size = 0
    backups = []
    if os.path.exists(BACKUP_DIR):
        for f in os.listdir(BACKUP_DIR):
            if f.endswith('.zip'):
                path = os.path.join(BACKUP_DIR, f)
                size = os.path.getsize(path)
                total_size += size
                backups.append({
                    'filename': f,
                    'size_mb': round(size / (1024 * 1024), 2),
                    'created_at': datetime.fromtimestamp(os.path.getctime(path)).isoformat()
                })
    
    with open(JOBS_FILE, 'r') as f:
        jobs = json.load(f)
        
    return jsonify({
        'total_backups': len(backups),
        'total_size_mb': round(total_size / (1024 * 1024), 2),
        'active_jobs': len(jobs)
    })

@app.route('/api/backups')
def list_backups():
    backups = []
    if os.path.exists(BACKUP_DIR):
        for f in os.listdir(BACKUP_DIR):
            if f.endswith('.zip'):
                path = os.path.join(BACKUP_DIR, f)
                size = os.path.getsize(path)
                backups.append({
                    'filename': f,
                    'size_mb': round(size / (1024 * 1024), 2),
                    'created_at': datetime.fromtimestamp(os.path.getctime(path)).isoformat()
                })
    backups.sort(key=lambda x: x['created_at'], reverse=True)
    return jsonify(backups)

@app.route('/api/logs')
def get_logs():
    with open(LOGS_FILE, 'r') as f:
        logs = json.load(f)
    return jsonify(logs)

@app.route('/api/jobs', methods=['GET'])
def get_jobs():
    with open(JOBS_FILE, 'r') as f:
        jobs = json.load(f)
    return jsonify(jobs)

@app.route('/api/backup', methods=['POST'])
def manual_backup():
    data = request.json
    source_path = data.get('source_path')
    if not source_path:
        return jsonify({'error': 'source_path is required'}), 400
        
    success = perform_backup(source_path)
    if success:
        return jsonify({'message': 'Backup created successfully'})
    else:
        return jsonify({'error': 'Backup failed. Check logs for details.'}), 500

@app.route('/api/schedule', methods=['POST'])
def schedule_backup():
    data = request.json
    source_path = data.get('source_path')
    interval_type = data.get('interval_type')
    interval_value = data.get('interval_value')
    
    if not all([source_path, interval_type, interval_value]):
        return jsonify({'error': 'Missing required fields'}), 400
        
    if not os.path.exists(source_path):
        return jsonify({'error': 'Source path does not exist on the server'}), 400
        
    try:
        interval_value = int(interval_value)
    except ValueError:
        return jsonify({'error': 'interval_value must be an integer'}), 400
        
    valid_intervals = ['minutes', 'hours', 'days']
    if interval_type not in valid_intervals:
        return jsonify({'error': f'interval_type must be one of {valid_intervals}'}), 400
        
    job_id = str(uuid.uuid4())
    
    with open(JOBS_FILE, 'r') as f:
        jobs = json.load(f)
        
    new_job = {
        'id': job_id,
        'source_path': source_path,
        'interval_type': interval_type,
        'interval_value': interval_value,
        'created_at': datetime.now().isoformat()
    }
    jobs.append(new_job)
    
    with open(JOBS_FILE, 'w') as f:
        json.dump(jobs, f, indent=4)
        
    schedule_job_internal(job_id, source_path, interval_type, interval_value)
    
    return jsonify({'message': 'Backup scheduled successfully', 'job': new_job})

@app.route('/api/schedule/<job_id>', methods=['DELETE'])
def delete_schedule(job_id):
    with open(JOBS_FILE, 'r') as f:
        jobs = json.load(f)
        
    jobs = [j for j in jobs if j['id'] != job_id]
    
    with open(JOBS_FILE, 'w') as f:
        json.dump(jobs, f, indent=4)
        
    try:
        scheduler.remove_job(job_id)
    except Exception:
        pass
        
    return jsonify({'message': 'Schedule removed successfully'})

@app.route('/api/restore', methods=['POST'])
def restore_backup():
    data = request.json
    backup_filename = data.get('filename')
    restore_path = data.get('restore_path')
    
    if not all([backup_filename, restore_path]):
        return jsonify({'error': 'filename and restore_path are required'}), 400
        
    backup_file_path = os.path.join(BACKUP_DIR, backup_filename)
    if not os.path.exists(backup_file_path):
        return jsonify({'error': 'Backup file not found'}), 404
        
    try:
        os.makedirs(restore_path, exist_ok=True)
        with zipfile.ZipFile(backup_file_path, 'r') as zip_ref:
            zip_ref.extractall(restore_path)
            
        add_log('success', f"Restored {backup_filename} to {restore_path}")
        return jsonify({'message': 'Backup restored successfully'})
    except Exception as e:
        add_log('error', f"Restore failed: {str(e)}")
        return jsonify({'error': f'Restore failed: {str(e)}'}), 500

@app.route('/api/download/<filename>')
def download_backup(filename):
    return send_from_directory(BACKUP_DIR, filename, as_attachment=True)

@app.route('/api/backups/<filename>', methods=['DELETE'])
def delete_backup(filename):
    file_path = os.path.join(BACKUP_DIR, filename)
    if os.path.exists(file_path):
        try:
            os.remove(file_path)
            add_log('success', f"Deleted backup file: {filename}")
            return jsonify({'message': 'Backup deleted'})
        except Exception as e:
            return jsonify({'error': str(e)}), 500
    return jsonify({'error': 'File not found'}), 404

if __name__ == '__main__':
    init_scheduler()
    scheduler.start()
    app.run(debug=True, use_reloader=False, port=5000)
