#!/usr/bin/env python3.13
import os
import pickle
import shutil
import datetime
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from google.oauth2 import service_account
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request

# Configuration
SCOPES = ['https://www.googleapis.com/auth/drive']
SERVICE_ACCOUNT_FILE = 'service_account.json'
CLIENT_SECRET_FILE = 'client_secret.json'
TOKEN_FILE = 'token.pickle'
PARENT_FOLDER_ID = ""  # Leave empty for root, or paste Folder ID here

# Project Configuration
ZIP_FILENAME = "project_backup.zip"
FOLDERS_TO_ZIP = ["."]  # "." means current directory
EXCLUDE_DIRS = {".git", ".ipynb_checkpoints", "__pycache__", "wandb"}

def authenticate():
    creds = None
    
    base_dir = os.path.dirname(os.path.abspath(__file__))
    client_secret_path = os.path.join(base_dir, 'client_secret.json')
    service_account_path = os.path.join(base_dir, 'service_account.json')
    token_path = os.path.join(base_dir, 'token.pickle')

    # 1. Load existing token
    if os.path.exists(token_path):
        try:
            with open(token_path, 'rb') as token:
                creds = pickle.load(token)
        except Exception:
            os.remove(token_path)
            creds = None

    # 2. Check validity
    if creds and creds.valid:
        return creds

    # 3. Refresh if expired
    if creds and creds.expired and creds.refresh_token:
        try:
            creds.refresh(Request())
            with open(token_path, 'wb') as token:
                pickle.dump(creds, token)
            return creds
        except Exception:
            creds = None

    # 4. OAuth Flow (User Auth)
    if os.path.exists(client_secret_path):
        print(f"Initiating OAuth 2.0 User Authentication...")
        flow = InstalledAppFlow.from_client_secrets_file(
            client_secret_path, 
            SCOPES,
            redirect_uri='urn:ietf:wg:oauth:2.0:oob'
        )
        auth_url, _ = flow.authorization_url(prompt='consent')

        print("\n" + "="*60)
        print("Go to this URL in your browser:\n" + auth_url)
        print("="*60 + "\n")

        code = input("Enter the authorization code: ").strip()
        flow.fetch_token(code=code)
        creds = flow.credentials
        
        with open(token_path, 'wb') as token:
            pickle.dump(creds, token)
        return creds

    # 5. Service Account Fallback
    if os.path.exists(service_account_path):
        return service_account.Credentials.from_service_account_file(service_account_path, scopes=SCOPES)
        
    raise Exception("Missing 'client_secret.json' or 'service_account.json'")

def create_zip_archive():
    print(f"Zipping project files into '{ZIP_FILENAME}'...")
    
    # Remove existing zip if it exists
    if os.path.exists(ZIP_FILENAME):
        os.remove(ZIP_FILENAME)
        
    # Walk and zip with exclusions
    import zipfile
    with zipfile.ZipFile(ZIP_FILENAME, 'w', zipfile.ZIP_DEFLATED) as zipf:
        for root, dirs, files in os.walk("."):
            # Exclude directories
            dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS]
            
            for file in files:
                if file == ZIP_FILENAME or file.endswith(".zip"):
                    continue
                    
                file_path = os.path.join(root, file)
                zipf.write(file_path, arcname=os.path.relpath(file_path, "."))
                
    print(f"Zip created: {ZIP_FILENAME} ({os.path.getsize(ZIP_FILENAME) / (1024*1024):.2f} MB)")
    return ZIP_FILENAME

def upload_zip(file_path, folder_id):
    creds = authenticate()
    service = build('drive', 'v3', credentials=creds)
    
    file_metadata = {'name': os.path.basename(file_path)}
    if folder_id:
        file_metadata['parents'] = [folder_id]

    print(f"Starting upload of {file_path}...")
    
    media = MediaFileUpload(
        file_path, 
        mimetype='application/zip',
        resumable=True
    )

    request = service.files().create(
        body=file_metadata,
        media_body=media,
        fields='id',
        supportsAllDrives=True
    )
    
    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            print(f"Uploaded {int(status.progress() * 100)}%")
            
    print(f"Upload Complete! File ID: {response.get('id')}")

if __name__ == "__main__":
    # 1. Ask for Folder ID if missing
    if not PARENT_FOLDER_ID:
        try:
            val = input("Enter Google Drive Folder ID (press Enter for root): ").strip()
            if val: PARENT_FOLDER_ID = val
        except: pass

    # 2. Create Zip
    # zip_file = create_zip_archive() # Skipped as per user request
    zip_file = ZIP_FILENAME
    
    if not os.path.exists(zip_file):
        print(f"Error: {zip_file} not found. Please ensure the file exists.")
        exit(1)
    
    # 3. Upload
    try:
        upload_zip(zip_file, PARENT_FOLDER_ID)
    except Exception as e:
        print(f"Upload failed: {e}")
