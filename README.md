# Auto File Backup Tool

A simple but production-quality file backup utility built with Python and Flask.

## Features

- **Dashboard:** Overview of your total backups, storage used, and active schedules.
- **Manual Backups:** Instantly backup any file or folder by providing its absolute path.
- **Scheduled Backups:** Set up automatic backups at regular intervals (minutes, hours, days).
- **Restore:** Extract backups to a specified directory.
- **History & Logs:** View a detailed history of all backup activities and statuses.
- **Download:** Download backup ZIP files directly from the web interface.
- **Modern UI:** A beautiful, responsive glassmorphism dark theme.

## Requirements

- Python 3.8+
- Requirements listed in `requirements.txt`

## Installation & Setup

1. **Clone the repository or download the source code.**
2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```
3. **Run the application:**
   - On Windows, you can double click the `run_app.bat` script.
   - Alternatively, run via command line:
     ```bash
     python app.py
     ```
4. **Access the Web UI:**
   Open your browser and navigate to `http://127.0.0.1:5000`

## Project Structure

- `app.py`: Main Flask application and API backend. Contains APScheduler logic.
- `requirements.txt`: Python dependencies.
- `data/`: Auto-generated folder containing `backups/`, `logs.json`, and `jobs.json`.
- `templates/index.html`: The frontend UI.
- `static/`: Contains the CSS and JS for the frontend.

## Usage

- **Source Path:** Provide the absolute path of the folder/file you want to backup (e.g., `C:\Users\USER\Documents\MyProject`).
- **Schedules:** When scheduling, note that the server must be running for automatic backups to trigger.
