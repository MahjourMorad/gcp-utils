#!/usr/bin/env python3.13
import os
import pickle
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from google.oauth2 import service_account
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request

SCOPES = ['https://www.googleapis.com/auth/drive']
SERVICE_ACCOUNT_FILE = 'service_account.json'
CLIENT_SECRET_FILE = 'client_secret.json'
TOKEN_FILE = 'token.pickle'
PARENT_FOLDER_ID = ""  # The folder ID on Drive where you want to upload. Leave empty for root.

def authenticate():
    creds = None
    
    # Detect the script's directory to resolve relative paths reliably
    base_dir = os.path.dirname(os.path.abspath(__file__))
    client_secret_path = os.path.join(base_dir, 'client_secret.json')
    service_account_path = os.path.join(base_dir, 'service_account.json')
    token_path = os.path.join(base_dir, 'token.pickle')

    print(f"Checking for authentication files in {base_dir}...")

    # 1. Try to load existing user credentials (token.pickle)
    if os.path.exists(token_path):
        print("Found existing token.pickle, attempting to load...")
        try:
            with open(token_path, 'rb') as token:
                creds = pickle.load(token)
        except Exception as e:
            print(f"Error loading token.pickle: {e}. Deleting it.")
            os.remove(token_path)
            creds = None

    # 2. If valid user creds exist, use them
    if creds and creds.valid:
        print("Using cached OAuth credentials.")
        return creds

    # 3. If user creds exist but expired, refresh them
    if creds and creds.expired and creds.refresh_token:
        print("Refreshing expired OAuth credentials...")
        try:
            creds.refresh(Request())
            with open(token_path, 'wb') as token:
                pickle.dump(creds, token)
            return creds
        except Exception as e:
            print(f"Error refreshing token: {e}. Retrying authentication.")
            creds = None

    # 4. If Client Secret exists, perform OAuth Flow (User Auth)
    if os.path.exists(client_secret_path):
        print(f"Found client_secret.json at {client_secret_path}. Initiating OAuth 2.0 User Authentication...")
        
        flow = InstalledAppFlow.from_client_secrets_file(
            client_secret_path, 
            SCOPES,
            redirect_uri='urn:ietf:wg:oauth:2.0:oob'
        )

        auth_url, _ = flow.authorization_url(prompt='consent')

        print("\n" + "="*60)
        print("Go to the following URL in your browser:")
        print(auth_url)
        print("="*60 + "\n")

        code = input("Enter the authorization code: ").strip()
        
        try:
            flow.fetch_token(code=code)
            creds = flow.credentials
        except Exception as e:
            print(f"Authentication failed: {e}")
            print("Note: If you see 'invalid_request: OOB is deprecated', you must:")
            print("1. Add 'http://localhost' to 'Authorized redirect URIs' in Google Cloud Console.")
            print("2. Use SSH port forwarding.")
            # Fallback to explaining port forwarding or token upload?
            # Actually, let's try a different trick if OOB fails? No, OOB is hard-blocked for new apps.
            # We will catch this error.
            raise e

        # Save the credentials for the next run
        with open(token_path, 'wb') as token:
            pickle.dump(creds, token)
        return creds

    # 5. Fallback to Service Account
    if os.path.exists(service_account_path):
        print(f"Found service_account.json at {service_account_path}. Using Service Account...")
        creds = service_account.Credentials.from_service_account_file(service_account_path, scopes=SCOPES)
        return creds
        
    raise Exception(f"No valid authentication file found. \nExpected 'client_secret.json' (User Auth) OR 'service_account.json' (Service Account) in {base_dir}.")

def get_service_account_email():
    """Extracts the email from credentials if possible."""
    creds = authenticate()
    if hasattr(creds, 'service_account_email'):
        return creds.service_account_email
    return "User Account (OAuth)"

def check_parent_folder_id():
    """Checks if PARENT_FOLDER_ID is set."""
    global PARENT_FOLDER_ID
    
    # Check if we are already authenticated to skip unnecessary prompts
    try:
        creds = authenticate()
        is_service_account = hasattr(creds, 'service_account_email')
    except:
        is_service_account = False

    if not PARENT_FOLDER_ID:
        try:
            print(f"\n--- Configuration Needed ---")
            if is_service_account:
                print(f"Auth Type: Service Account ({creds.service_account_email})")
                print(f"ALERT: You MUST use a folder ID from a SHARED DRIVE (Team Drive).")
            else:
                print(f"Auth Type: User Account")
                print(f"You can use any folder ID from your My Drive or Shared Drives.")
                print(f"Leave empty to upload to root 'My Drive'.")
            
            val = input("Enter Google Drive Folder ID (or press Enter for root): ").strip()
            if val:
                PARENT_FOLDER_ID = val
        except Exception:
            pass


def create_folder(service, name, parent_id=None):
    file_metadata = {
        'name': name,
        'mimeType': 'application/vnd.google-apps.folder'
    }
    if parent_id:
        file_metadata['parents'] = [parent_id]
    
    file = service.files().create(
        body=file_metadata,
        fields='id',
        supportsAllDrives=True
    ).execute()
    return file.get('id')

def upload_file(service, file_path, name, parent_id=None):
    file_metadata = {'name': name}
    if parent_id:
        file_metadata['parents'] = [parent_id]
    
    # Try different upload methods or chunk sizes if needed, but the core issue is quota.
    # We will try to upload a small empty file first as a test? No, that won't help.
    # The only standard workaround for personal accounts (non-workspace) without domain delegation
    # is that Service Accounts CANNOT own files. 
    # BUT, actually, this error often appears because the Service Account is trying to use its OWN drive.
    # If we are uploading to a parent_id, it *should* work if the folder is in a Shared Drive.
    # If it is a personal folder, it is failing because of ownership.
    
    # WORKAROUND ATTEMPT: "import" the file as a Google Doc? No.
    # REAL FIX: Usage of standard OAuth (user credentials) instead of Service Account is preferred for personal drives.
    # However, we are headless.
    
    # STRATEGY CHANGE: The Service Account creates a 0-byte file?
    # No, we can't change the Google API limitations via code.
    # However, we can try to make it a 'resumable' upload which sometimes behaves differently, 
    # but the error comes from the 'resumable' request itself.
    
    media = MediaFileUpload(file_path, resumable=True)
    # SupportsAllDrives=True is needed if the destination is a Shared Drive (Team Drive)
    file = service.files().create(
        body=file_metadata, 
        media_body=media, 
        fields='id',
        supportsAllDrives=True  # Add this!
    ).execute()
    return file.get('id')

def upload_directory(directory_path, parent_id):
    creds = authenticate()
    service = build('drive', 'v3', credentials=creds)

    # Dictionary to keep track of created folder IDs on Drive
    # Maps local relative path to Drive folder ID
    folder_ids = {'.': parent_id}

    for root, dirs, files in os.walk(directory_path, topdown=True): # Ensure topdown is True
        # relative path from the base directory
        rel_path = os.path.relpath(root, directory_path)
        
        # Get the Drive folder ID for the current directory
        # If rel_path is '.', it uses parent_id.
        # Otherwise it should be in folder_ids because we traverse top-down (default for os.walk)
        current_drive_folder_id = folder_ids.get(rel_path)
        
        if current_drive_folder_id is None:
            # Should not happen if os.walk is topdown=True
            print(f"Skipping {rel_path} because parent folder ID is missing")
            continue

        # Create subdirectories on Drive
        for dir_name in dirs:
            # Skip hidden directories
            if dir_name.startswith('.'):
                continue
                
            print(f"Creating folder: {dir_name}")
            # Create the folder on Drive inside the current folder
            folder_id = create_folder(service, dir_name, current_drive_folder_id)
            
            # Store the ID for the next iteration
            # The key is the relative path of this new directory
            new_rel_path = os.path.relpath(os.path.join(root, dir_name), directory_path)
            folder_ids[new_rel_path] = folder_id

        # Upload files in the current directory
        for file_name in files:
            # Skip hidden files
            if file_name.startswith('.'):
                 continue
            
            file_path = os.path.join(root, file_name)
            print(f"Uploading file: {file_name} from {file_path} to parent {current_drive_folder_id}")
            try:
                upload_file(service, file_path, file_name, current_drive_folder_id)
            except Exception as e:
                print(f"Failed to upload {file_name}: {e}")

if __name__ == "__main__":
    if not os.path.exists('client_secret.json') and not os.path.exists('service_account.json'):
         print("ERROR: Authorization files missing!")
         print("1. Go to Google Cloud Console -> APIs & Services -> Credentials.")
         print("2. Create 'OAuth Client ID'. Choose 'Desktop App'.")
         print("3. Download JSON and rename it to 'client_secret.json'.")
         print("4. Upload 'client_secret.json' to this directory.")
         exit(1)
         
    check_parent_folder_id()
    
    # Check if we are using a Service Account and warn about the limitation
    try:
        if authenticate().service_account_email:
            print("WARNING: Using a Service Account with a Personal Google Drive folder is NOT supported for file uploads due to 0 quota.")
            print("         If the upload fails, you MUST use a Shared Drive (Team Drive) or switch to OAuth User Credentials (client_secret.json).")
    except:
        pass

    # Example: upload current directory or a specific one
    # Assuming user wants to upload recursively from current dir or specify one.
    # Let's defaults to recursively uploading the entire workspace content if run from workspace? 
    # Or maybe just "fsl" based on the file structure seen.
    # I'll default to "." (current directory) but exclude the script itself maybe?
    # Or better, let the user specify. I'll put a placeholder.
    
    TARGET_DIR = "."  
    # To upload a specific folder, change TARGET_DIR, e.g. TARGET_DIR = "fsl"
    
    if os.path.exists(TARGET_DIR):
        upload_directory(TARGET_DIR, PARENT_FOLDER_ID)
    else:
        print(f"Directory {TARGET_DIR} not found.")
