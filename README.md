# gcp-utils
Scipts that help with GCP integration
# GCP Utils

A collection of Python scripts for integrating with Google Cloud Platform (GCP) and Google Drive.

## Scripts

### 1. `upload_to_drive.py`
Uploads files to Google Drive using either service account authentication or OAuth 2.0 user authentication.
- Supports both authenticated methods (falls back from user OAuth to service account)
- Caches OAuth credentials in `token.pickle` for future use
- Customizable upload destination via `PARENT_FOLDER_ID`

### 2. `upload_zip.py`
Automatically creates a zip archive of your project and uploads it to Google Drive.
- Creates timestamped backups with `project_backup.zip` filename
- Excludes unnecessary directories: `.git`, `.ipynb_checkpoints`, `__pycache__`, `wandb`
- Useful for automated project backups

## Installation

### Prerequisites
- Python 3.8+
- pip (Python package manager)

### Install Dependencies

```bash
pip install google-auth-oauthlib google-auth-httplib2 google-api-python-client
```

Or install from a requirements file (if you have one):
```bash
pip install -r requirements.txt
```

## Authentication Setup

### Getting `service_account.json` from GCP

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Select your project (or create a new one)
3. Navigate to **IAM & Admin** → **Service Accounts**
4. Click **Create Service Account**
5. Enter a name and description, then click **Create and Continue**
6. Grant necessary roles (e.g., **Editor** or custom role with Drive access)
7. Click **Continue** and then **Done**
8. Click on the created service account
9. Go to **Keys** tab
10. Click **Add Key** → **Create New Key**
11. Choose **JSON** format
12. The file will download automatically as `service_account.json`
13. Place this file in the script directory (same folder as the Python scripts)

### Getting `client_secret.json` (Optional - for OAuth)

If you want to use OAuth 2.0 user authentication instead of service account:

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Navigate to **APIs & Services** → **Credentials**
3. Click **Create Credentials** → **OAuth 2.0 Client ID**
4. Choose **Desktop application** as the application type
5. Click **Create**
6. Click the download icon to download the credentials
7. Rename the file to `client_secret.json` and place it in the script directory

### Enable Google Drive API

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Navigate to **APIs & Services** → **Library**
3. Search for "Google Drive API"
4. Click on it and press **Enable**

## Usage

### Running `upload_to_drive.py`

```bash
python upload_to_drive.py <file_path_to_upload>
```

Example:
```bash
python upload_to_drive.py myfile.pdf
```

**Configuration:**
- Open the script and set `PARENT_FOLDER_ID` to specify where files should be uploaded (leave empty for root)

### Running `upload_zip.py`

```bash
python upload_zip.py
```

This will:
1. Create a zip file of the current directory
2. Exclude specified directories (`.git`, `__pycache__`, etc.)
3. Upload to Google Drive at the location specified by `PARENT_FOLDER_ID`

**Configuration:**
- Set `PARENT_FOLDER_ID` in the script to specify upload destination
- Modify `EXCLUDE_DIRS` to change which directories are excluded from the zip

## Troubleshooting

- **Authentication fails**: Make sure `service_account.json` or `client_secret.json` is in the correct directory
- **Permission denied**: Ensure your service account has edit access to the Google Drive folder
- **API not enabled**: Verify that the Google Drive API is enabled in your GCP project

*** End Patch
