import os
import json
import requests
from flask import Flask, render_template, request, jsonify, flash, redirect, url_for
from werkzeug.utils import secure_filename
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('FLASK_SECRET_KEY', 'your-secret-key-change-in-production')
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size
app.config['ALLOWED_EXTENSIONS'] = {'json'}

# Ensure upload folder exists
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# Supermemory configuration
SUPERMEMORY_API_KEY = os.getenv('SUPERMEMORY_API_KEY')
SUPERMEMORY_BASE_URL = 'https://api.supermemory.ai/v3'
CONTAINER_TAG = os.getenv('CONTAINER_TAG', 'org_performance_memory')

HEADERS = {
    "Authorization": f"Bearer {SUPERMEMORY_API_KEY}",
    "Content-Type": "application/json"
}


def allowed_file(filename):
    """Check if file extension is allowed."""
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS']


def validate_json_file(filepath):
    """Validate that the file contains valid JSON."""
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            json.load(f)
        return True, None
    except json.JSONDecodeError as e:
        return False, f"Invalid JSON format: {str(e)}"
    except Exception as e:
        return False, f"Error reading file: {str(e)}"


def ingest_to_supermemory(files_data):
    """Send files to Supermemory."""
    documents = []
    
    for file_data in files_data:
        documents.append({
            "containerTag": CONTAINER_TAG,
            "containerTags": [CONTAINER_TAG, file_data.get('week', 'unknown')],
            "content": file_data['content'],
            "customId": file_data.get('custom_id', file_data['filename']),
            "metadata": {
                "source_file": file_data['filename'],
                "week": file_data.get('week', 'unknown'),
                "type": "performance_data",
                "upload_timestamp": file_data.get('timestamp')
            }
        })
    
    payload = {"documents": documents}
    url = f"{SUPERMEMORY_BASE_URL}/documents/batch"
    
    try:
        resp = requests.post(url, headers=HEADERS, json=payload, timeout=30)
        if resp.status_code == 200:
            return True, f"Successfully uploaded {len(documents)} files to Supermemory"
        else:
            return False, f"Upload failed ({resp.status_code}): {resp.text}"
    except requests.exceptions.RequestException as e:
        return False, f"Connection error: {str(e)}"


@app.route('/')
def index():
    """Main upload page."""
    return render_template('upload.html')


@app.route('/upload', methods=['POST'])
def upload_files():
    """Handle file uploads."""
    if 'files[]' not in request.files:
        return jsonify({'success': False, 'message': 'No files provided'}), 400
    
    files = request.files.getlist('files[]')
    
    if not files or files[0].filename == '':
        return jsonify({'success': False, 'message': 'No files selected'}), 400
    
    uploaded_files = []
    errors = []
    
    for file in files:
        if file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            
            try:
                file.save(filepath)
                
                # Validate JSON
                is_valid, error_msg = validate_json_file(filepath)
                if not is_valid:
                    errors.append(f"{filename}: {error_msg}")
                    os.remove(filepath)
                    continue
                
                # Read file content
                with open(filepath, 'r', encoding='utf-8') as f:
                    content = f.read()
                
                # Extract week number from filename if present
                week = None
                if 'week' in filename.lower():
                    import re
                    match = re.search(r'week(\d+)', filename.lower())
                    if match:
                        week = f"week{match.group(1)}"
                
                uploaded_files.append({
                    'filename': filename,
                    'content': content,
                    'week': week,
                    'custom_id': filename.replace('.json', ''),
                    'timestamp': str(os.path.getmtime(filepath))
                })
                
            except Exception as e:
                errors.append(f"{filename}: {str(e)}")
                if os.path.exists(filepath):
                    os.remove(filepath)
        else:
            errors.append(f"{file.filename}: Invalid file type (only .json allowed)")
    
    if not uploaded_files:
        return jsonify({
            'success': False, 
            'message': 'No valid files uploaded',
            'errors': errors
        }), 400
    
    # Ingest to Supermemory
    success, message = ingest_to_supermemory(uploaded_files)
    
    # Clean up uploaded files
    for file_data in uploaded_files:
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], file_data['filename'])
        if os.path.exists(filepath):
            os.remove(filepath)
    
    response_data = {
        'success': success,
        'message': message,
        'files_processed': len(uploaded_files),
        'filenames': [f['filename'] for f in uploaded_files]
    }
    
    if errors:
        response_data['warnings'] = errors
    
    return jsonify(response_data), 200 if success else 500


@app.route('/health')
def health_check():
    """Health check endpoint."""
    return jsonify({
        'status': 'healthy',
        'supermemory_configured': bool(SUPERMEMORY_API_KEY),
        'container_tag': CONTAINER_TAG
    })


if __name__ == '__main__':
    if not SUPERMEMORY_API_KEY:
        print("⚠️  WARNING: SUPERMEMORY_API_KEY not set in environment variables!")
    
    print("Starting File Ingestion Web App...")
    print(f"Upload folder: {app.config['UPLOAD_FOLDER']}")
    print(f"Supermemory URL: {SUPERMEMORY_BASE_URL}")
    print(f"Container tag: {CONTAINER_TAG}")
    
    app.run(debug=True, host='0.0.0.0', port=5000)